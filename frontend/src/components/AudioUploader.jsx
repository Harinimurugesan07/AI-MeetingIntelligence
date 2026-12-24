
import { useEffect, useRef } from "react";
import "./AudioUploader.css";

function AudioUploader({
  audioFile,
  onFileChange,
  onFileError,
  onUpload,
  loading,
}) {
  const audioRef = useRef(null);

  useEffect(() => {
    if (!audioFile || !audioRef.current) {
      return;
    }

    const url = URL.createObjectURL(audioFile);
    const audioElement = audioRef.current;

    audioElement.src = url;
    audioElement.load();

    return () => {
      audioElement.pause();
      audioElement.removeAttribute("src");
      audioElement.load();
      URL.revokeObjectURL(url);
    };
  }, [audioFile]);

  const handleFileChange = (event) => {
    const file = event.target.files[0];

    if (!file) return;

    const allowedExtensions = ["wav", "mp3", "m4a", "flac", "ogg"];
    const extension = file.name.split(".").pop().toLowerCase();
    const maxSize = 25 * 1024 * 1024;

    if (!allowedExtensions.includes(extension)) {
      onFileChange(null);
      onFileError(
        "Unsupported format. Please select WAV, MP3, M4A, FLAC or OGG."
      );
      event.target.value = "";
      return;
    }

    if (file.size === 0) {
      onFileChange(null);
      onFileError("The selected audio file is empty.");
      event.target.value = "";
      return;
    }

    if (file.size > maxSize) {
      onFileChange(null);
      onFileError("Audio file must be 25 MB or smaller.");
      event.target.value = "";
      return;
    }

    onFileError("");
    onFileChange(file);
  };

  return (
    <section className="upload-card">
      <h2>Upload Audio</h2>

      <input
        className="audio-input"
        type="file"
        accept=".wav,.mp3,.m4a,.flac,.ogg"
        onChange={handleFileChange}
        disabled={loading}
      />

      {audioFile && (
        <div className="audio-preview">
          <p className="file-name">
            Selected: {audioFile.name}
          </p>

          <audio ref={audioRef} controls>
            Your browser does not support audio playback.
          </audio>
        </div>
      )}

      <button
        className="transcribe-button"
        onClick={onUpload}
        disabled={loading || !audioFile}
      >
        {loading ? "Processing Audio..." : "Transcribe Audio"}
      </button>
    </section>
  );
}

export default AudioUploader;
