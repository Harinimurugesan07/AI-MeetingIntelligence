
import { useState } from "react";
import "./Home.css";

import AudioUploader from "../components/AudioUploader";
import ResultSection from "../components/ResultSection";
import ErrorMessage from "../components/ErrorMessage";
import LoadingMessage from "../components/LoadingMessage";
import { transcribeAudio } from "../api/transcriptionApi";

function Home() {
  const [audioFile, setAudioFile] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleFileChange = (file) => {
    setAudioFile(file);
    setResult(null);
    setError("");
  };

  const handleFileError = (message) => {
    setError(message);
  };

  const handleUpload = async () => {
    if (!audioFile) {
      setError("Please select an audio file first.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const data = await transcribeAudio(audioFile);
      setResult(data);
    } catch (err) {
      setError(
        err.message ||
          "Unable to connect to the transcription server."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="home">
      <header className="home-header">
        <h1>Speech Transcription AI</h1>

        <p>
          Convert speech into text with AI-powered analysis
        </p>
      </header>

      <main className="home-main">
        <AudioUploader
          audioFile={audioFile}
          onFileChange={handleFileChange}
          onFileError={handleFileError}
          onUpload={handleUpload}
          loading={loading}
        />

        {loading && <LoadingMessage />}

        {error && <ErrorMessage message={error} />}

        {result && <ResultSection result={result} />}
      </main>
    </div>
  );
}

export default Home;
