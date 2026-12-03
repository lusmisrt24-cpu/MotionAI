
import os
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
import uuid
import json
import shutil

from datetime import datetime
from urllib.parse import urlencode

from flask import Flask, request, jsonify, send_from_directory, redirect, session
from flask_cors import CORS
from dotenv import load_dotenv
from gradio_client import Client

from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# Load environment variables
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)
app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "motionai-local-development-secret"
)
CORS(app)

OUTPUT_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "output"))
HISTORY_FILE = os.path.join(BASE_DIR, "history.json")
TOKEN_FILE = os.path.join(BASE_DIR, "token.json")

os.makedirs(OUTPUT_DIR, exist_ok=True)

SPACE_ID = "mediasynthesismuseum/modelscope-text-to-video"

# YouTube OAuth settings
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

REDIRECT_URI = "http://127.0.0.1:5000/oauth2callback"

CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")


def get_client_config():
    if not CLIENT_ID or not CLIENT_SECRET:
        raise ValueError(
            "Google OAuth credentials are missing from backend/.env"
        )

    return {
        "web": {
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [REDIRECT_URI]
        }
    }


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return []

    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return []


def save_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as file:
        json.dump(history, file, indent=4)


def get_youtube_credentials():
    if not os.path.exists(TOKEN_FILE):
        return None

    credentials = Credentials.from_authorized_user_file(
        TOKEN_FILE, SCOPES
    )

    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

        with open(TOKEN_FILE, "w", encoding="utf-8") as file:
            file.write(credentials.to_json())

    if not credentials.valid:
        return None

    return credentials


@app.route("/")
def home():
    return jsonify({
        "message": "MotionAI API is running"
    })


# ---------------- VIDEO GENERATION ----------------

@app.route("/api/generate", methods=["POST"])
def generate_video():
    data = request.get_json(silent=True) or {}
    prompt = (data.get("prompt") or "").strip()

    if not prompt:
        return jsonify({
            "error": "Please enter a video prompt."
        }), 400

    try:
        token = os.getenv("HF_TOKEN")
        client = Client(SPACE_ID, token=token)

        result = client.predict(
            prompt,
            42,
            24,
            25,
            api_name="/generate"
        )

        video_path = (
            result if isinstance(result, str)
            else result.get("path")
        )

        if not video_path or not os.path.isfile(video_path):
            return jsonify({
                "error": "The model did not return a usable video file."
            }), 500

        filename = f"{uuid.uuid4().hex}.mp4"
        destination = os.path.join(OUTPUT_DIR, filename)

        shutil.copy2(video_path, destination)

        history = load_history()

        video_record = {
            "id": uuid.uuid4().hex,
            "prompt": prompt,
            "filename": filename,
            "created_at": datetime.now().strftime(
                "%d %b %Y, %I:%M %p"
            )
        }

        history.insert(0, video_record)
        save_history(history)

        return jsonify({
            "message": "Video generated successfully",
            "video_url": f"/api/videos/{filename}"
        })

    except Exception as error:
        app.logger.exception("Video generation failed")
        return jsonify({"error": str(error)}), 500


# ---------------- VIDEO HISTORY ----------------

@app.route("/api/history", methods=["GET"])
def get_history():
    history = load_history()

    videos = [
        {
            **video,
            "video_url": f"/api/videos/{video['filename']}"
        }
        for video in history
        if os.path.isfile(
            os.path.join(OUTPUT_DIR, video.get("filename", ""))
        )
    ]

    return jsonify(videos)


@app.route("/api/videos/<filename>")
def get_video(filename):
    return send_from_directory(
        OUTPUT_DIR,
        filename,
        mimetype="video/mp4"
    )


# ---------------- YOUTUBE CONNECTION ----------------


# ---------------- YOUTUBE CONNECTION ----------------

@app.route("/api/youtube/connect")
def youtube_connect():
    try:
        flow = Flow.from_client_config(
            get_client_config(),
            scopes=SCOPES,
            autogenerate_code_verifier=True
        )

        flow.redirect_uri = REDIRECT_URI

        authorization_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent"
        )

        session["oauth_state"] = state
        session["oauth_code_verifier"] = flow.code_verifier

        return redirect(authorization_url)

    except Exception as error:
        app.logger.exception("YouTube connection error")
        return jsonify({"error": str(error)}), 500


@app.route("/oauth2callback")
def oauth2callback():
    try:
        state = session.get("oauth_state")
        code_verifier = session.get("oauth_code_verifier")

        if not state or not code_verifier:
            return "Authorization session expired. Please connect again.", 400

        flow = Flow.from_client_config(
            get_client_config(),
            scopes=SCOPES,
            state=state,
            autogenerate_code_verifier=True
        )

        flow.redirect_uri = REDIRECT_URI
        flow.code_verifier = code_verifier

        flow.fetch_token(
            authorization_response=request.url
        )

        credentials = flow.credentials

        with open(TOKEN_FILE, "w", encoding="utf-8") as file:
            file.write(credentials.to_json())

        session.pop("oauth_state", None)
        session.pop("oauth_code_verifier", None)

        return redirect(
            "http://localhost:5173/?youtube=connected"
        )

    except Exception:
        app.logger.exception("YouTube OAuth callback failed")
        return (
            "YouTube authorization failed. Please return to MotionAI "
            "and try connecting again.",
            400
        )


@app.route("/api/youtube/status")
def youtube_status():
    try:
        credentials = get_youtube_credentials()

        return jsonify({
            "connected": credentials is not None
        })

    except Exception:
        app.logger.exception("Could not check YouTube status")
        return jsonify({"connected": False}), 500





# ---------------- YOUTUBE VIDEO UPLOAD ----------------

@app.route("/api/youtube/upload", methods=["POST"])
def youtube_upload():
    data = request.get_json(silent=True) or {}

    filename = os.path.basename(data.get("filename", ""))
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    privacy = data.get("privacy_status", "private")

    if not filename or not filename.lower().endswith(".mp4"):
        return jsonify({"error": "Please select a valid MP4 video."}), 400

    if not title:
        return jsonify({"error": "Please enter a video title."}), 400

    if privacy not in ["private", "unlisted", "public"]:
        return jsonify({"error": "Invalid privacy setting."}), 400

    video_path = os.path.join(OUTPUT_DIR, filename)

    if not os.path.isfile(video_path):
        return jsonify({"error": "Video file not found."}), 404

    try:
        credentials = get_youtube_credentials()

        if not credentials:
            return jsonify({
                "error": "Connect your YouTube account first."
            }), 401

        youtube = build(
            "youtube",
            "v3",
            credentials=credentials
        )

        body = {
            "snippet": {
                "title": title,
                "description": description,
                "categoryId": "22"
            },
            "status": {
                "privacyStatus": privacy
            }
        }

        media = MediaFileUpload(
            video_path,
            mimetype="video/mp4",
            resumable=True
        )

        upload_request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media
        )

        response = upload_request.execute()

        video_id = response.get("id")

        return jsonify({
            "message": "Video uploaded successfully!",
            "video_id": video_id,
            "youtube_url": f"https://www.youtube.com/watch?v={video_id}"
        })

    except Exception as error:
        app.logger.exception("YouTube upload failed")
        return jsonify({"error": str(error)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
