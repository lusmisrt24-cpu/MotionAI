
import { useState, useEffect } from 'react'
import './App.css'

const API = 'http://127.0.0.1:5000'

function App() {
  const [prompt, setPrompt] = useState('')
  const [loading, setLoading] = useState(false)
  const [videoUrl, setVideoUrl] = useState('')
  const [error, setError] = useState('')
  const [history, setHistory] = useState([])
  const [historyLoading, setHistoryLoading] = useState(true)

  // YouTube states
  const [youtubeConnected, setYoutubeConnected] = useState(false)
  const [youtubeTitle, setYoutubeTitle] = useState('')
  const [youtubeDescription, setYoutubeDescription] = useState('')
  const [privacy, setPrivacy] = useState('private')
  const [uploadingId, setUploadingId] = useState('')
  const [youtubeError, setYoutubeError] = useState('')
  const [youtubeSuccess, setYoutubeSuccess] = useState(null)

  const fetchHistory = async () => {
    try {
      const response = await fetch(`${API}/api/history`)

      if (!response.ok) {
        throw new Error('Could not load video history.')
      }

      const data = await response.json()
      setHistory(data)
    } catch (err) {
      console.error('History error:', err)
    } finally {
      setHistoryLoading(false)
    }
  }

  const checkYoutubeStatus = async () => {
    try {
      const response = await fetch(`${API}/api/youtube/status`)
      const data = await response.json()
      setYoutubeConnected(data.connected === true)
    } catch (err) {
      console.error('YouTube status error:', err)
      setYoutubeConnected(false)
    }
  }

  useEffect(() => {
    fetchHistory()
    checkYoutubeStatus()
  }, [])

  const generateVideo = async () => {
    if (!prompt.trim()) {
      setError('Please describe the video you want to create.')
      return
    }

    setLoading(true)
    setError('')
    setVideoUrl('')
    setYoutubeSuccess(null)

    try {
      const response = await fetch(`${API}/api/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt })
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.error || 'Video generation failed.')
      }

      setVideoUrl(`${API}${data.video_url}`)
      await fetchHistory()
    } catch (err) {
      setError(err.message || 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }

  const uploadToYoutube = async (video) => {
    if (!youtubeConnected) {
      setYoutubeError('Please connect your YouTube account first.')
      return
    }

    const filename = video.filename

    if (!filename) {
      setYoutubeError('Could not find the video file.')
      return
    }

    const finalTitle =
      youtubeTitle.trim() || video.prompt.slice(0, 100)

    if (!finalTitle) {
      setYoutubeError('Please enter a video title.')
      return
    }

    setUploadingId(video.id)
    setYoutubeError('')
    setYoutubeSuccess(null)

    try {
      const response = await fetch(`${API}/api/youtube/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          filename,
          title: finalTitle,
          description: youtubeDescription,
          privacy_status: privacy
        })
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.error || 'YouTube upload failed.')
      }

      setYoutubeSuccess(data)
    } catch (err) {
      setYoutubeError(err.message || 'YouTube upload failed.')
    } finally {
      setUploadingId('')
    }
  }

  const latestVideo = videoUrl
    ? {
        id: 'latest',
        filename: videoUrl.split('/').pop(),
        prompt
      }
    : null

  return (
    <div className="app">
      <nav className="navbar">
        <div className="brand">
          <span className="brand-icon">✦</span>
          <span>MotionAI</span>
        </div>
        <span className="nav-tag">AI VIDEO STUDIO</span>
      </nav>

      <main className="main-content">
        <section className="hero">
          <div className="eyebrow">✦ YOUR IDEAS, IN MOTION</div>
          <h1>
            Turn your words into
            <span> moving stories.</span>
          </h1>
          <p className="subtitle">
            Describe your imagination. Let AI bring it to life.
          </p>
        </section>

        <section className="generator-card">
          <label htmlFor="prompt">Describe your video</label>

          <textarea
            id="prompt"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="A beautiful sunset over the ocean, gentle waves rolling onto a golden beach..."
            rows={5}
            disabled={loading}
          />

          <div className="prompt-footer">
            <span>{prompt.length} characters</span>
            <span>Text to Video</span>
          </div>

          <button
            className="generate-button"
            onClick={generateVideo}
            disabled={loading}
          >
            {loading ? 'Creating your video...' : '✦ Generate Video'}
          </button>

          {loading && (
            <div className="progress-container">
              <div className="progress-heading">
                <span>Creating your video</span>
                <span className="progress-dot">●</span>
              </div>

              <div className="progress-track">
                <div className="progress-bar"></div>
              </div>

              <p className="loading-message">
                AI is bringing your imagination to life. Please wait...
              </p>

              <p className="progress-note">
                Generation time depends on the availability of the AI model.
              </p>
            </div>
          )}

          {error && <p className="error-message">{error}</p>}
        </section>

        {/* YouTube connection and upload settings */}
        <section className="youtube-section">
          <h2>YouTube Upload</h2>

          <div className="youtube-status">
            <span>
              YouTube status: {youtubeConnected ? 'Connected' : 'Not connected'}
            </span>

            {youtubeConnected ? (
              <span className="youtube-connected">✓ Connected</span>
            ) : (
              <a
                className="youtube-connect-button"
                href={`${API}/api/youtube/connect`}
              >
                Connect YouTube
              </a>
            )}
          </div>

          <label htmlFor="youtube-title">Video title</label>
          <input
            id="youtube-title"
            type="text"
            value={youtubeTitle}
            onChange={(e) => setYoutubeTitle(e.target.value)}
            placeholder="Enter a YouTube video title"
            maxLength={100}
          />

          <label htmlFor="youtube-description">Description</label>
          <textarea
            id="youtube-description"
            value={youtubeDescription}
            onChange={(e) => setYoutubeDescription(e.target.value)}
            placeholder="Write a description for your YouTube video..."
            rows={3}
          />

          <label htmlFor="youtube-privacy">Video visibility</label>
          <select
            id="youtube-privacy"
            value={privacy}
            onChange={(e) => setPrivacy(e.target.value)}
          >
            <option value="private">Private</option>
            <option value="unlisted">Unlisted</option>
            <option value="public">Public</option>
          </select>

          <p className="youtube-note">
            Private is selected by default. You can change visibility before uploading.
          </p>

          {youtubeError && (
            <p className="error-message">{youtubeError}</p>
          )}

          {youtubeSuccess && (
            <div className="youtube-success">
              <p>{youtubeSuccess.message}</p>
              <a
                href={youtubeSuccess.youtube_url}
                target="_blank"
                rel="noreferrer"
              >
                Watch on YouTube
              </a>
            </div>
          )}
        </section>

        <section className="result-section">
          <h2>Your creation</h2>

          {videoUrl ? (
            <div className="video-container">
              <video src={videoUrl} controls />

              <a
                className="download-button"
                href={videoUrl}
                download="motionai-video.mp4"
              >
                Download video ↓
              </a>

              <button
                className="youtube-upload-button"
                onClick={() => uploadToYoutube(latestVideo)}
                disabled={!youtubeConnected || uploadingId === 'latest'}
              >
                {uploadingId === 'latest'
                  ? 'Uploading...'
                  : 'Upload this video to YouTube'}
              </button>
            </div>
          ) : (
            <div className="empty-result">
              <div className="empty-icon">▶</div>
              <p>Your generated video will appear here.</p>
            </div>
          )}
        </section>

        <section className="history-section">
          <div className="history-heading">
            <h2>Your Video History</h2>
            <span>{history.length} videos</span>
          </div>

          {historyLoading ? (
            <p className="history-empty">Loading your videos...</p>
          ) : history.length === 0 ? (
            <div className="history-empty">
              <p>No videos yet.</p>
              <span>Your generated videos will be saved here.</span>
            </div>
          ) : (
            <div className="history-grid">
              {history.map((video) => (
                <div className="history-card" key={video.id}>
                  <video
                    src={`${API}${video.video_url}`}
                    controls
                  />

                  <div className="history-card-info">
                    <p className="history-prompt">{video.prompt}</p>
                    <span>{video.created_at}</span>

                    <a
                      className="download-button"
                      href={`${API}${video.video_url}`}
                      download="motionai-video.mp4"
                    >
                      Download ↓
                    </a>

                    <button
                      className="youtube-upload-button"
                      onClick={() => uploadToYoutube(video)}
                      disabled={
                        !youtubeConnected ||
                        uploadingId === video.id
                      }
                    >
                      {uploadingId === video.id
                        ? 'Uploading...'
                        : 'Upload to YouTube'}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>

      <footer>
        Made with imagination and AI.
      </footer>
    </div>
  )
}

export default App
