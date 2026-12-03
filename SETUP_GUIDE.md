# Setup Guide: verifying a free Hugging Face text-to-video Space (Windows)

Goal: generate ONE real test video using a free hosted Space. Nothing here needs a paid plan or a credit card. Run each command in **PowerShell**, one at a time.

## Step 1: Check Python
```powershell
python --version
```
You need Python 3.10 or newer. If you get "not recognized", install it free from https://www.python.org/downloads/ and **tick "Add python.exe to PATH"** in the installer. Then close and reopen PowerShell.

## Step 2: Make a project folder and put the files in it
```powershell
cd $HOME\Documents
mkdir ai-video-demo
cd ai-video-demo
```
Copy `verify_space.py` into this folder (File Explorer: Documents > ai-video-demo).

## Step 3: Create an isolated Python environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
Your prompt should now start with `(.venv)`. If you get a "running scripts is disabled" error, run this, then repeat the activate line (it only affects this window):
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Step 4: Install the two libraries (both free)
```powershell
python -m pip install --upgrade pip
pip install gradio_client huggingface_hub
```

## Step 5: Install FFmpeg (free, used to check the video is real)
```powershell
winget install Gyan.FFmpeg
```
Close PowerShell, open a new one, go back to the folder and re-activate:
```powershell
cd $HOME\Documents\ai-video-demo
.\.venv\Scripts\Activate.ps1
ffprobe -version
```
If `ffprobe -version` prints version info, you're set. If `winget` isn't available you can skip this; the script then does a weaker check, and you must watch the video yourself.

## Step 6: Get a free Hugging Face token
1. Sign up (free, email only, no card): https://huggingface.co/join
2. Go to https://huggingface.co/settings/tokens, click **Create new token**, choose type **Read**, name it `video-demo`, create it.
3. Copy the token (starts with `hf_`). **Never paste it in chat or commit it to GitHub.**

## Step 7: Give the token to PowerShell (this window only)
```powershell
$env:HF_TOKEN = "hf_paste_your_token_here"
```
It disappears when you close the window. (If you skip this, the script asks for it with hidden input.)

## Step 8: List candidate Spaces (uses no GPU, no quota)
```powershell
python verify_space.py --list-only
```
This shows each Space's status and hardware. Only `RUNNING` ones are likely to work.

## Step 9: Run the real test
```powershell
python verify_space.py
```
Type a number to test one Space, or press Enter to auto-try up to 3 running GPU Spaces. You'll see queue status while it waits. A test can take **a few minutes to 15 minutes**, which is normal for free queues. Don't close the window.

## Step 10: Watch the result and send me the report
```powershell
Invoke-Item .\output\
```
Open the newest `test_...mp4` and confirm it's a real moving video. Then paste the contents of `output\verify_report.txt` to me. Your token is automatically removed from the report.

```powershell
Get-Content .\output\verify_report.txt
```

## Troubleshooting
| Message | Meaning / what to do |
|---|---|
| `QUOTA` | Free GPU time used up. Wait for the daily reset or test another Space. Don't buy anything. |
| `BUSY` / `TIMEOUT` | Queue is long. Retry later, or add `--timeout 1800`. |
| `UNAVAILABLE` | Space is asleep, paused or broken. Try another number from the list. |
| `AUTH` | Token invalid. Create a new Read token (Step 6) and set it again (Step 7). |
| `NO_USABLE_ENDPOINT` | The Space has no plain text-to-video API. Try another. |
| `NETWORK` | Check internet / VPN / firewall. |

To test one specific Space: `python verify_space.py --space owner/space-name`

If no free Space works, the report will say so. We'll then pick another free route rather than a paid one.
