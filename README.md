\# MotionAI – AI-Powered Text-to-Video Generator



MotionAI is an AI-powered web application that transforms text prompts into short videos using a hosted text-to-video AI model. Users can generate videos, preview and download them, view their generation history, and upload videos directly to YouTube.



\## Features



\- \*\*Text-to-Video Generation:\*\* Generate videos from natural-language text prompts using an AI model.

\- \*\*Video Preview:\*\* Watch generated videos directly in the application.

\- \*\*Download Videos:\*\* Save generated videos locally.

\- \*\*Generation History:\*\* View previously generated videos and their prompts.

\- \*\*YouTube Integration:\*\* Connect a YouTube account using Google OAuth 2.0 and upload generated videos.

\- \*\*Privacy Controls:\*\* Choose the YouTube upload visibility setting.



\## Tech Stack



| Component | Technologies |

|---|---|

| Frontend | React.js, Vite, CSS |

| Backend | Python, Flask, Flask-CORS |

| AI Model | ModelScope Text-to-Video |

| AI Inference | Hugging Face Spaces, Gradio Client |

| Video Processing | FFmpeg |

| YouTube Integration | YouTube Data API v3, Google OAuth 2.0 |

| Version Control | Git, GitHub |



\## How It Works



1\. The user enters a text prompt in the React frontend.

2\. The frontend sends the prompt to the Flask backend.

3\. The backend communicates with the hosted AI model through Hugging Face Spaces.

4\. The AI model generates a video from the prompt.

5\. The generated video is saved and returned to the frontend.

6\. Users can preview, download, or upload the video to YouTube.



\## Project Structure



```text

MotionAI/

│

├── backend/

│   └── app.py

│

├── frontend/

│   ├── public/

│   ├── src/

│   │   ├── assets/

│   │   ├── App.jsx

│   │   ├── App.css

│   │   ├── index.css

│   │   └── main.jsx

│   ├── package.json

│   └── vite.config.js

│

├── output/

├── verify\_space.py

├── SETUP\_GUIDE.md

└── README.md

```



Generated videos, private credentials, and personal generation history are excluded from version control.



\## Installation and Setup



\### Prerequisites



\- Python 3.10 or later

\- Node.js and npm

\- FFmpeg

\- A Hugging Face account

\- Google Cloud project with YouTube Data API v3 enabled (for YouTube uploads)



\### 1. Clone the Repository



```bash

git clone https://github.com/lusmisrt24-cpu/MotionAI.git

cd MotionAI

```



\### 2. Set Up the Backend



Create and activate a virtual environment:



```bash

python -m venv .venv

```



Windows:



```bash

.venv\\Scripts\\activate

```



Install the backend dependencies:



```bash

pip install Flask flask-cors python-dotenv gradio\_client huggingface\_hub google-api-python-client google-auth-oauthlib google-auth-httplib2

```



Set your Hugging Face access token as the `HF\_TOKEN` environment variable. Do not publish or share your token.



For YouTube integration, create a `backend/.env` file containing your Google OAuth credentials:



```env

GOOGLE\_CLIENT\_ID=your\_google\_client\_id

GOOGLE\_CLIENT\_SECRET=your\_google\_client\_secret

```



Never commit this file or your generated OAuth token.



\### 3. Set Up the Frontend



Open another terminal:



```bash

cd frontend

npm install

npm run dev

```



\### 4. Run the Backend



From the project root, activate the virtual environment and run:



```bash

python backend/app.py

```



The backend runs at:



`http://127.0.0.1:5000`



The frontend runs at:



`http://localhost:5173`



Open the frontend URL in your browser.



\## YouTube Integration



MotionAI uses the YouTube Data API v3 and Google OAuth 2.0 to authorize video uploads.



To enable this feature:



1\. Create a project in Google Cloud Console.

2\. Enable YouTube Data API v3.

3\. Configure the OAuth consent screen.

4\. Create OAuth credentials for a web application.

5\. Configure the authorized redirect URI as:



&#x20;  `http://127.0.0.1:5000/oauth2callback`



6\. Add your Google OAuth credentials to `backend/.env`.

7\. Connect your YouTube account from the MotionAI interface.



\## Important Notes



\- Video generation uses a hosted Hugging Face Space. Availability, processing time, queueing, and free usage limits depend on the hosted service.

\- YouTube uploads require Google OAuth authorization.

\- Local development URLs are intended for testing, not production deployment.

\- Never upload API tokens, OAuth credentials, private account tokens, or generated personal data to GitHub.



\## Future Improvements



\- Add more text-to-video AI models.

\- Improve video quality and generation speed.

\- Add customizable video duration and resolution.

\- Improve generation progress tracking.

\- Deploy the application for public access.



\## Author



\*\*Lusi Mishra\*\*



Computer Engineering Student | AI \& Machine Learning Enthusiast



GitHub: \[@lusmisrt24-cpu](https://github.com/lusmisrt24-cpu)



\---



\*MotionAI – Turn your imagination into videos.\*



