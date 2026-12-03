#!/usr/bin/env python3
"""
verify_space.py  -  Step 1 of the AI Video Generator project.

PURPOSE
    Find out, honestly, whether a FREE hosted text-to-video Hugging Face Space
    works for you right now. The script:
      1. Looks up candidate Spaces and shows their status and hardware.
      2. Connects to one and reads its API (what inputs it accepts).
      3. Sends ONE test prompt and waits (showing queue status).
      4. Saves the resulting video into the "output" folder.
      5. Verifies the file is a real, playable video (using ffprobe if installed).
      6. Writes a report (output/verify_report.txt) you can paste back to me.

COST
    Nothing here needs a paid plan or a credit card. A free Hugging Face
    account + free "Read" token is enough. The script never upgrades anything.

USAGE (PowerShell)
    python verify_space.py --list-only        # just list candidates, no GPU used
    python verify_space.py                    # pick a Space and test it
    python verify_space.py --space owner/name # test one specific Space
    python verify_space.py --help             # all options

Your token is read from the HF_TOKEN environment variable, or you are asked
for it (hidden input). It is never written to the report.
"""

import argparse
import getpass
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Make Windows consoles print safely (avoids crashes on odd characters).
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

OUTPUT_DIR = Path("output")
REPORT_PATH = OUTPUT_DIR / "verify_report.txt"
LOG_LINES = []
SECRETS = []  # values that must never appear in logs

SEARCH_TERMS = ["text-to-video", "text to video", "video generation", "wan video", "ltx video"]
VIDEO_EXTS = (".mp4", ".webm", ".mov", ".mkv", ".avi")
DEFAULT_PROMPT = "A red balloon slowly floating up into a clear blue sky"
DURATION_HINTS = ("duration", "length", "second", "frame", "fps", "step", "width", "height", "resolution", "size")


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def say(text=""):
    """Print and also remember the line for the report (token is scrubbed)."""
    text = str(text)
    for secret in SECRETS:
        if secret:
            text = text.replace(secret, "[hidden]")
    print(text, flush=True)
    LOG_LINES.append(text)


def short(exc, limit=400):
    return f"{type(exc).__name__}: {str(exc)[:limit]}"


def val(x):
    """Turn enum-like values into plain strings (e.g. SpaceHardware.ZERO_A10G -> 'zero-a10g')."""
    return str(getattr(x, "value", x))


def save_report():
    try:
        OUTPUT_DIR.mkdir(exist_ok=True)
        REPORT_PATH.write_text("\n".join(LOG_LINES), encoding="utf-8")
    except Exception as exc:  # never crash while saving the report
        print(f"(could not save report: {exc})")


def classify_error(exc):
    """Translate raw errors into a plain-English category and advice."""
    raw = f"{type(exc).__name__} {exc}".lower()
    if "quota" in raw or "zerogpu" in raw or ("exceeded" in raw and "gpu" in raw):
        return "QUOTA", ("Your free GPU quota for this Space is used up (or you are not signed in). "
                         "Wait for it to reset (usually daily), or try a different Space. "
                         "Do NOT buy a plan; we are staying free.")
    if "no gpu" in raw or "gpu was available" in raw or ("queue" in raw and ("full" in raw or "too many" in raw)):
        return "BUSY", "The Space is overloaded right now. Try again later or test another Space."
    if "401" in raw or "403" in raw or "unauthorized" in raw or "invalid token" in raw or "forbidden" in raw:
        return "AUTH", "Hugging Face rejected the token or access. Re-create a free Read token and try again."
    if "sleeping" in raw or "paused" in raw or "building" in raw or "runtime error" in raw or "503" in raw or "not running" in raw:
        return "UNAVAILABLE", "The Space is asleep, paused, rebuilding or broken. Try another Space (or retry in a few minutes)."
    if "timeout" in raw or "timed out" in raw:
        return "TIMEOUT", "Took too long. The queue may be long; retry later or raise --timeout."
    if "getaddrinfo" in raw or "name or service" in raw or "connecterror" in raw or "connection" in raw:
        return "NETWORK", "Network problem. Check your internet / VPN / firewall and retry."
    return "UNKNOWN", "Unexpected error (details above). Paste the report back to me."


def find_video_path(obj):
    """Search a Gradio result (str / dict / list / tuple) for a video file path or URL."""
    if isinstance(obj, str):
        low = obj.lower().split("?")[0]
        return obj if low.endswith(VIDEO_EXTS) else None
    if isinstance(obj, dict):
        for key in ("video", "path", "value", "name", "url"):
            if key in obj:
                found = find_video_path(obj[key])
                if found:
                    return found
        for v in obj.values():
            found = find_video_path(v)
            if found:
                return found
    if isinstance(obj, (list, tuple)):
        for v in obj:
            found = find_video_path(v)
            if found:
                return found
    return None


# --------------------------------------------------------------------------
# Step 1: discover candidate Spaces
# --------------------------------------------------------------------------
def describe_hardware(hw):
    h = hw.lower()
    if h in ("", "unknown", "none"):
        return "unknown"
    if "zero" in h:
        return "ZeroGPU (shared free GPU, uses YOUR small daily quota)"
    if h.startswith("cpu"):
        return "CPU only (too slow for video)"
    return "dedicated GPU (paid by the Space owner, free for you to call)"


def find_candidates(api, max_candidates):
    found = {}
    for term in SEARCH_TERMS:
        try:
            for sp in api.list_spaces(search=term, sort="likes", limit=25):
                if getattr(sp, "sdk", None) not in (None, "gradio"):
                    continue
                found.setdefault(sp.id, sp)
        except Exception as exc:
            say(f"  (search for '{term}' failed: {short(exc, 150)})")
    ordered = sorted(found.values(), key=lambda s: getattr(s, "likes", 0) or 0, reverse=True)[:max_candidates]

    rows = []
    for sp in ordered:
        stage, hw = "UNKNOWN", "unknown"
        try:
            rt = api.get_space_runtime(sp.id)
            stage = val(rt.stage).upper()
            hw = val(rt.hardware or rt.requested_hardware or "unknown")
        except Exception:
            pass
        rows.append({"id": sp.id, "likes": getattr(sp, "likes", 0) or 0, "stage": stage, "hardware": hw})
    return rows


def show_candidates(rows):
    say(f"\n{'#':>3}  {'Space':<48} {'Status':<14} Hardware")
    say("-" * 100)
    for i, r in enumerate(rows, 1):
        say(f"{i:>3}  {r['id']:<48} {r['stage']:<14} {r['hardware']}  -> {describe_hardware(r['hardware'])}")
    say("\nOnly Spaces with status RUNNING are likely to work right now.")


# --------------------------------------------------------------------------
# Step 2: connect + inspect the API
# --------------------------------------------------------------------------
def make_client(space_id, token):
    from gradio_client import Client
    try:
        return Client(space_id, token=token, verbose=False) if token else Client(space_id, verbose=False)
    except TypeError:  # older gradio_client versions call it hf_token
        return Client(space_id, hf_token=token, verbose=False) if token else Client(space_id, verbose=False)


def plan_endpoint(name, info):
    """Decide whether an endpoint is a usable text-to-video call and how to fill its inputs."""
    params = info.get("parameters", []) or []
    returns = info.get("returns", []) or []

    def label_of(p):
        return str(p.get("label") or p.get("parameter_name") or "?")

    returns_video = any(
        "video" in str(r.get("component", "")).lower() or "video" in str(r.get("label", "")).lower()
        for r in returns
    )

    prompt_idx = None
    for i, p in enumerate(params):  # pass 1: a textbox whose label says "prompt"
        if str(p.get("component", "")).lower() == "textbox" and "prompt" in label_of(p).lower() \
                and "negative" not in label_of(p).lower():
            prompt_idx = i
            break
    if prompt_idx is None:  # pass 2: first non-negative textbox
        for i, p in enumerate(params):
            if str(p.get("component", "")).lower() == "textbox" and "negative" not in label_of(p).lower():
                prompt_idx = i
                break

    missing = [label_of(p) for i, p in enumerate(params)
               if i != prompt_idx and not p.get("parameter_has_default", False)]

    score = (10 if returns_video else 0) + (5 if prompt_idx is not None else 0)
    low = name.lower()
    score += sum(1 for w in ("generate", "t2v", "text", "video") if w in low)
    score -= 3 * sum(1 for w in ("image", "i2v", "img", "upload", "example", "load") if w in low)

    duration_params = [
        {"label": label_of(p), "default": p.get("parameter_default")}
        for p in params if any(h in label_of(p).lower() for h in DURATION_HINTS)
    ]

    return {
        "name": name,
        "usable": bool(returns_video and prompt_idx is not None and not missing),
        "returns_video": returns_video,
        "prompt_idx": prompt_idx,
        "missing": missing,
        "score": score,
        "params": params,
        "duration_params": duration_params,
    }


def choose_endpoint(api_dict, override=None):
    named = (api_dict or {}).get("named_endpoints", {}) or {}
    if not named:
        return None, "The Space exposes no named API endpoints."
    say("   Endpoints found:")
    for name, info in list(named.items())[:15]:
        ins = [str(p.get("label") or p.get("parameter_name") or "?") for p in info.get("parameters", [])]
        outs = [str(r.get("component") or r.get("label") or "?") for r in info.get("returns", [])]
        say(f"     {name}: inputs={ins} -> outputs={outs}")
    if override:
        if override not in named:
            return None, f"Endpoint {override} not found."
        return plan_endpoint(override, named[override]), None
    plans = sorted((plan_endpoint(n, i) for n, i in named.items()), key=lambda p: p["score"], reverse=True)
    usable = [p for p in plans if p["usable"]]
    if not usable:
        why = "; ".join(f"{p['name']} (video output: {p['returns_video']}, needs: {p['missing'] or 'no prompt box'})"
                        for p in plans[:5])
        return None, f"No endpoint looks like a usable text-to-video call. Checked: {why}"
    return usable[0], None


# --------------------------------------------------------------------------
# Step 3: run one generation
# --------------------------------------------------------------------------
def run_job(client, api_name, args_list, timeout):
    job = client.submit(*args_list, api_name=api_name)
    start = time.time()
    last_msg, last_print = "", 0.0
    while not job.done():
        elapsed = time.time() - start
        if elapsed > timeout:
            try:
                job.cancel()
            except Exception:
                pass
            raise TimeoutError(f"No result after {int(timeout)} seconds")
        try:
            st = job.status()
            code = getattr(getattr(st, "code", None), "name", str(getattr(st, "code", "")))
            rank, qsize, eta = getattr(st, "rank", None), getattr(st, "queue_size", None), getattr(st, "eta", None)
            msg = f"status={code}"
            if rank is not None and qsize:
                msg += f", queue position {rank + 1} of {qsize}"
            if eta:
                msg += f", estimated wait ~{int(eta)}s"
        except Exception:
            msg = "waiting..."
        if msg != last_msg or time.time() - last_print > 30:
            say(f"   [{int(elapsed) // 60:02d}:{int(elapsed) % 60:02d}] {msg}")
            last_msg, last_print = msg, time.time()
        time.sleep(3)
    return job.result()


# --------------------------------------------------------------------------
# Step 4: verify the video file
# --------------------------------------------------------------------------
def verify_video(path):
    report = {"ok": False, "details": [], "full_check": False}
    p = Path(path)
    if not p.exists():
        report["details"].append("File does not exist.")
        return report
    size = p.stat().st_size
    report["details"].append(f"File size: {size / 1024:.1f} KB")
    if size < 10 * 1024:
        report["details"].append("File is suspiciously small (< 10 KB). Probably not a real video.")
        return report

    head = p.read_bytes()[:12]
    if head[4:8] == b"ftyp":
        report["details"].append("Container header: valid MP4 ('ftyp').")
    elif head[:4] == b"\x1a\x45\xdf\xa3":
        report["details"].append("Container header: WebM/Matroska.")
    else:
        report["details"].append("Container header not recognised as MP4/WebM.")
        return report

    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        report["details"].append("ffprobe not installed: only a basic check was possible "
                                 "(install FFmpeg for a full check, see SETUP_GUIDE.md).")
        report["ok"] = True
        return report

    try:
        out = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,width,height,nb_frames,r_frame_rate,duration:format=duration",
             "-of", "json", str(p)],
            capture_output=True, text=True, errors="replace", timeout=60,
        )
        data = json.loads(out.stdout or "{}")
    except Exception as exc:
        report["details"].append(f"ffprobe failed to run: {short(exc, 150)}")
        return report

    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video:
        report["details"].append("ffprobe found NO video stream. Not a real video.")
        return report

    duration = None
    for candidate in (video.get("duration"), (data.get("format") or {}).get("duration")):
        try:
            duration = float(candidate)
            break
        except (TypeError, ValueError):
            continue

    report["full_check"] = True
    report["duration"] = duration
    report["details"].append(
        f"Video stream: codec={video.get('codec_name')}, {video.get('width')}x{video.get('height')}, "
        f"fps={video.get('r_frame_rate')}, frames={video.get('nb_frames', 'n/a')}, "
        f"duration={'%.2f s' % duration if duration else 'unknown'}"
    )
    if duration is None or duration < 0.5:
        report["details"].append("Duration is missing or under 0.5 s. Not a usable video.")
        return report
    report["ok"] = True
    return report


# --------------------------------------------------------------------------
# Test one Space end to end
# --------------------------------------------------------------------------
def try_space(space_id, prompt, token, timeout, endpoint_override=None, hardware="unknown"):
    result = {"space": space_id, "hardware": hardware, "success": False, "error": None,
              "endpoint": None, "file": None, "elapsed": None, "duration_params": [], "verify": None}
    say(f"\n=== Testing Space: {space_id} ===")

    try:
        say("1) Connecting (a sleeping Space can take a minute or two to wake)...")
        client = make_client(space_id, token)
        api_dict = client.view_api(print_info=False, return_format="dict")
    except Exception as exc:
        kind, advice = classify_error(exc)
        result["error"] = f"{kind}: {short(exc)}"
        say(f"   [FAIL] Could not connect/read API -> {kind}\n   {short(exc)}\n   {advice}")
        return result

    say("2) Reading the API...")
    plan, problem = choose_endpoint(api_dict, endpoint_override)
    if problem:
        result["error"] = f"NO_USABLE_ENDPOINT: {problem}"
        say(f"   [FAIL] {problem}")
        return result

    result["endpoint"] = plan["name"]
    result["duration_params"] = plan["duration_params"]
    say(f"   [OK] Using endpoint {plan['name']}")
    say("   Other settings will use the Space's defaults. Settings related to length/size/quality:")
    for dp in plan["duration_params"] or [{"label": "(none found)", "default": None}]:
        say(f"     - {dp['label']}: default = {dp['default']!r}")

        args_list = [
        prompt if i == plan["prompt_idx"] else p.get("parameter_default")
        for i, p in enumerate(plan["params"])
    ]

    for i, p in enumerate(plan["params"]):
        label = str(p.get("label") or p.get("parameter_name") or "").lower()

        if "task" in label or "mode" in label:
            choices = p.get("parameter_choices") or []
            text_choice = next(
                (c for c in choices
                 if isinstance(c, str)
                 and "text" in c.lower()
                 and "video" in c.lower()
                 and "image" not in c.lower()),
                None
            )

            if text_choice:
                args_list[i] = text_choice
                say(f"   [OK] Selected mode: {text_choice}")

    say(f"3) Sending test prompt: {prompt!r}")
    say(f"   Waiting up to {int(timeout // 60)} minutes. Queues on free Spaces can be long. Please be patient.")
    start = time.time()
    try:
        raw = run_job(client, plan["name"], args_list, timeout)
    except Exception as exc:
        kind, advice = classify_error(exc)
        result["error"] = f"{kind}: {short(exc)}"
        result["elapsed"] = round(time.time() - start)
        say(f"   [FAIL] Generation failed -> {kind}\n   {short(exc)}\n   {advice}")
        return result
    result["elapsed"] = round(time.time() - start)
    say(f"   Space replied after {result['elapsed']} s.")

    say("4) Saving the video...")
    video_ref = find_video_path(raw)
    if not video_ref:
        result["error"] = "NO_VIDEO_IN_RESULT"
        say(f"   [FAIL] The reply contained no video file. Raw reply (truncated): {str(raw)[:300]}")
        return result
    OUTPUT_DIR.mkdir(exist_ok=True)
    slug = space_id.replace("/", "_")
    ext = Path(video_ref.split("?")[0]).suffix or ".mp4"
    dest = OUTPUT_DIR / f"test_{slug}_{datetime.now():%Y%m%d_%H%M%S}{ext}"
    try:
        if video_ref.startswith(("http://", "https://")):
            import urllib.request
            urllib.request.urlretrieve(video_ref, dest)
        else:
            shutil.copy2(video_ref, dest)
    except Exception as exc:
        result["error"] = f"SAVE_FAILED: {short(exc)}"
        say(f"   [FAIL] Could not save the video: {short(exc)}")
        return result
    result["file"] = str(dest)
    say(f"   Saved to: {dest}")

    say("5) Verifying the file...")
    check = verify_video(dest)
    result["verify"] = check
    for line in check["details"]:
        say(f"   - {line}")
    result["success"] = check["ok"]
    say("   [OK] Looks like a real video." if check["ok"] else "   [FAIL] File did not pass verification.")
    return result


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Verify a free Hugging Face text-to-video Space.")
    parser.add_argument("--space", help="Test this Space directly, e.g. owner/space-name")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT, help="Test prompt")
    parser.add_argument("--endpoint", help="Force an API endpoint name, e.g. /generate_video")
    parser.add_argument("--list-only", action="store_true", help="Only list candidate Spaces (uses no GPU)")
    parser.add_argument("--max-candidates", type=int, default=25, help="How many Spaces to inspect")
    parser.add_argument("--max-tries", type=int, default=3, help="In auto mode, how many Spaces to try")
    parser.add_argument("--timeout", type=int, default=900, help="Seconds to wait for a generation (default 900)")
    args = parser.parse_args()

    say("=" * 70)
    say("AI Video Generator - Space verification")
    say(f"Date: {datetime.now():%Y-%m-%d %H:%M}   OS: {platform.platform()}   Python: {platform.python_version()}")

    try:
        import gradio_client
        import huggingface_hub
        from huggingface_hub import HfApi
    except ImportError:
        say("[FAIL] Missing packages. Run:  pip install gradio_client huggingface_hub")
        save_report()
        return 1
    say(f"gradio_client {gradio_client.__version__}, huggingface_hub {huggingface_hub.__version__}")
    say(f"ffprobe installed: {'yes' if shutil.which('ffprobe') else 'NO (basic video check only)'}")
    say("=" * 70)

    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACEHUB_API_TOKEN")
    if not token:
        print("\nNo HF_TOKEN found. Paste your free Hugging Face Read token (starts with hf_).")
        print("The characters will NOT show while you paste. That is normal. Press Enter when done.")
        print("(Press Enter with nothing to continue without a token. Quotas will be much smaller.)")
        token = getpass.getpass("Token: ").strip()
    token = token or None
    SECRETS.append(token)

    api = HfApi(token=token)
    if token:
        try:
            who = api.whoami()
            say(f"Signed in to Hugging Face as: {who.get('name', 'unknown')}")
        except Exception as exc:
            say(f"[FAIL] The token was rejected: {short(exc, 200)}")
            say("Create a new free Read token at https://huggingface.co/settings/tokens and try again.")
            save_report()
            return 1
    else:
        say("Running WITHOUT a token (expect tiny or no free GPU quota).")

    OUTPUT_DIR.mkdir(exist_ok=True)

    # ---- choose which Spaces to test ----
    if args.space:
        targets = [(args.space, "unknown")]
    else:
        say("\nSearching Hugging Face for text-to-video Spaces (this takes up to a minute)...")
        rows = find_candidates(api, args.max_candidates)
        if not rows:
            say("[FAIL] No candidate Spaces found (search failed or no network access).")
            save_report()
            return 1
        show_candidates(rows)
        if args.list_only:
            say("\n--list-only given: stopping here. No GPU quota was used.")
            save_report()
            return 0
        choice = input("\nType a number to test that Space, or press Enter to auto-try the top running GPU Spaces: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(rows):
            r = rows[int(choice) - 1]
            targets = [(r["id"], r["hardware"])]
        else:
            auto = [r for r in rows if r["stage"] == "RUNNING" and not r["hardware"].lower().startswith("cpu")]
            targets = [(r["id"], r["hardware"]) for r in auto[: args.max_tries]]
            if not targets:
                say("[FAIL] No RUNNING GPU Spaces in the list. Try again later or pick a number manually.")
                save_report()
                return 1
            say(f"\nAuto mode: will try up to {len(targets)} Space(s), stopping at the first success.")

    # ---- run the tests ----
    results = []
    for space_id, hw in targets:
        res = try_space(space_id, args.prompt, token, args.timeout, args.endpoint, hw)
        results.append(res)
        if res["success"]:
            break

    # ---- final summary ----
    say("\n" + "=" * 70)
    say("SUMMARY")
    say("=" * 70)
    winner = next((r for r in results if r["success"]), None)
    for r in results:
        status = "SUCCESS" if r["success"] else "FAILED"
        say(f"- {r['space']}: {status}" + (f"  ({r['error'][:160]})" if r["error"] else ""))
    if winner:
        say(f"\nRESULT: A real video was generated by {winner['space']} in {winner['elapsed']} s.")
        say(f"Endpoint: {winner['endpoint']}   Hardware: {winner['hardware']}")
        say(f"File: {winner['file']}")
        if not (winner["verify"] or {}).get("full_check"):
            say("NOTE: only a basic file check was done (ffprobe missing).")
        say("\nPLEASE WATCH THE FILE YOURSELF to confirm it is a real moving video:")
        say(f"    Invoke-Item .\\{winner['file']}")
        say("Then paste the contents of output\\verify_report.txt back to me. (Your token is not in it.)")
    else:
        say("\nRESULT: NO free Space produced a verified video in this run.")
        say("This is useful information, not a bug in your setup. Paste output\\verify_report.txt back to me")
        say("and we will decide the next free option. We will NOT switch to a paid service.")
    save_report()
    return 0 if winner else 2


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    except KeyboardInterrupt:
        say("\nStopped by user (Ctrl+C).")
    except Exception as exc:  # last-resort safety net with a readable message
        import traceback
        say("\n[UNEXPECTED ERROR] " + short(exc, 600))
        say(traceback.format_exc())
    finally:
        save_report()
    sys.exit(code)
