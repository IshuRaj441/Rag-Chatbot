import React, { useState, useEffect } from 'react';
import VideoCard from './VideoCard';
import ChatPanel from './ChatPanel';

const App = () => {
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [instagramUrl, setInstagramUrl] = useState('');
  const [videoMetaA, setVideoMetaA] = useState(null);
  const [videoMetaB, setVideoMetaB] = useState(null);
  const [loading, setLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState('');
  const [error, setError] = useState('');

  // Check if ingestion is complete
  const ingestionComplete = videoMetaA && videoMetaB;

  const handleIngest = async () => {
    setError('');
    setLoading(true);
    setLoadingStep('Starting ingestion...');

    try {
      const response = await fetch('/api/ingest', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ youtube_url: youtubeUrl, instagram_url: instagramUrl }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Ingestion failed');
      }

      const result = await response.json();
      setVideoMetaA(result.video_a);
      setVideoMetaB(result.video_b);
      setLoading(false);
      setLoadingStep('');
    } catch (err) {
      setError(err.message);
      setLoading(false);
      setLoadingStep('');
    }
  };

  // Loading steps for display
  const loadingSteps = [
    "Downloading audio...",
    "Transcribing audio...",
    "Generating embeddings...",
    "Storing in vector database...",
    "Finishing up..."
  ];

  // Simulate loading steps (frontend only)
  useEffect(() => {
    if (loading) {
      let stepIndex = 0;
      const interval = setInterval(() => {
        setLoadingStep(loadingSteps[stepIndex]);
        stepIndex = (stepIndex + 1) % loadingSteps.length;
      }, 2000); // Change step every 2 seconds
      return () => clearInterval(interval);
    } else {
      setLoadingStep('');
    }
  }, [loading]);

  return (
    <div className="flex flex-col h-screen bg-gray-50">
      {/* Top Bar */}
      <header className="flex items-center justify-between p-4 bg-white shadow-sm border-b border-gray-200">
        <div className="flex items-center">
          <h1 className="text-3xl font-extrabold text-blue-600 mr-3">VideoRAG</h1>
          <p className="text-lg text-gray-700">Social Media Analytics Chatbot</p>
        </div>
        <a href="https://github.com/yourusername/videorag" target="_blank" rel="noopener noreferrer" className="text-blue-500 hover:text-blue-700">
          GitHub
        </a>
      </header>

      {error && (
        <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative m-4" role="alert">
          <strong className="font-bold">Error!</strong>
          <span className="block sm:inline"> {error}</span>
        </div>
      )}

      {/* Main Content Area */}
      <main className="flex-1 flex overflow-hidden p-4">
        {!ingestionComplete ? (
          /* URL Input Section (before ingest) */
          <div className="flex flex-col items-center justify-center w-full h-full p-6 bg-white rounded-xl shadow-lg border border-gray-200">
            <h2 className="text-3xl font-bold text-gray-800 mb-6">Analyze Social Media Videos</h2>
            <p className="text-lg text-gray-600 mb-8 max-w-xl text-center">
              Paste YouTube and Instagram Reel URLs to get started. Our AI will ingest transcripts and metadata,
              then you can chat to get insights.
            </p>
            <div className="w-full max-w-md space-y-4">
              <div>
                <label htmlFor="youtube-url" className="block text-sm font-medium text-gray-700 mb-1">YouTube URL</label>
                <input
                  type="text"
                  id="youtube-url"
                  className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-blue-500 focus:border-blue-500"
                  placeholder="e.g., https://www.youtube.com/watch?v=dQw4w9WgXcQ"
                  value={youtubeUrl}
                  onChange={(e) => setYoutubeUrl(e.target.value)}
                  disabled={loading}
                />
              </div>
              <div>
                <label htmlFor="instagram-url" className="block text-sm font-medium text-gray-700 mb-1">Instagram Reel URL</label>
                <input
                  type="text"
                  id="instagram-url"
                  className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-blue-500 focus:border-blue-500"
                  placeholder="e.g., https://www.instagram.com/reel/C1t2e3s4a5b/"
                  value={instagramUrl}
                  onChange={(e) => setInstagramUrl(e.target.value)}
                  disabled={loading}
                />
              </div>
              <button
                onClick={handleIngest}
                disabled={loading || !youtubeUrl.trim() || !instagramUrl.trim()}
                className={`w-full px-6 py-3 rounded-xl text-lg font-semibold transition-colors flex items-center justify-center ${
                  loading || !youtubeUrl.trim() || !instagramUrl.trim()
                    ? 'bg-gray-300 text-gray-600 cursor-not-allowed'
                    : 'bg-blue-600 text-white hover:bg-blue-700'
                }`}
              >
                {loading ? (
                  <>
                    <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin mr-3"></div>
                    {loadingStep}
                  </>
                ) : (
                  'Analyze Videos'
                )}
              </button>
            </div>
          </div>
        ) : (
          /* Main Layout (after ingest) */
          <div className="flex w-full h-full space-x-4">
            {/* Left Column: VideoCards */}
            <div className="w-[35%] flex flex-col overflow-y-auto pr-2">
              <VideoCard meta={videoMetaA} label="Video A" />
              <VideoCard meta={videoMetaB} label="Video B" />
            </div>

            {/* Right Column: ChatPanel */}
            <div className="w-[65%] flex-1">
              <ChatPanel videoMetaA={videoMetaA} videoMetaB={videoMetaB} />
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export default App;