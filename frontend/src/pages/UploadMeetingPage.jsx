import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import PageHeader from "../components/PageHeader";
import LoadingMessage from "../components/LoadingMessage";
import ErrorMessage from "../components/ErrorMessage";
import { useMeetings } from "../context/useMeetings";
import { checkApiHealth, transcribeAudio } from "../api/transcriptionApi";

const AUDIO_EXTENSIONS = new Set(["mp3", "wav", "m4a"]);
const MEDIA_EXTENSIONS = new Set(["mp3", "wav", "m4a", "mp4", "mov", "mkv", "webm"]);

function formatFileSize(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function UploadMeetingPage() {
  const navigate = useNavigate();
  const { selectProcessedMeeting, refreshMeetings } = useMeetings();
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [dragging, setDragging] = useState(false);
  const [title, setTitle] = useState("");
  const [meetingDate, setMeetingDate] = useState("");
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState({ phase: "", percent: 0 });

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const selectFile = (selectedFile) => {
    setError("");
    if (!selectedFile) return;

    const extension = selectedFile.name.split(".").pop()?.toLowerCase();
    if (!MEDIA_EXTENSIONS.has(extension)) {
      setFile(null);
      setPreviewUrl("");
      setError("Unsupported format. Select MP3, WAV, M4A, MP4, MOV, MKV or WEBM.");
      return;
    }

    const isAudio = AUDIO_EXTENSIONS.has(extension);
    const maxSize = (isAudio ? 25 : 100) * 1024 * 1024;
    if (selectedFile.size === 0) {
      setFile(null);
      setPreviewUrl("");
      setError("The selected file is empty.");
      return;
    }
    if (selectedFile.size > maxSize) {
      setFile(null);
      setPreviewUrl("");
      setError(`${isAudio ? "Audio" : "Video"} files must be ${isAudio ? 25 : 100} MB or smaller.`);
      return;
    }

    setFile(selectedFile);
    setPreviewUrl(URL.createObjectURL(selectedFile));
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setDragging(false);
    selectFile(event.dataTransfer.files?.[0]);
  };

  const handleUpload = async () => {
    if (!file) {
      setError("Please select an audio or video file first.");
      return;
    }

    setUploading(true);
    setError("");
    setProgress({ phase: "Preparing upload", percent: 0 });

    try {
      await checkApiHealth();
      const result = await transcribeAudio(file, title, meetingDate, setProgress);
      selectProcessedMeeting({ ...result, title: title.trim() || file.name.replace(/\.[^.]+$/, ""), meeting_date: meetingDate });
      await refreshMeetings();
      navigate("/summary");
    } catch (err) {
      setError(err.message || "Unable to process the meeting.");
    } finally {
      setUploading(false);
    }
  };

  const extension = file?.name.split(".").pop()?.toLowerCase();
  const isVideo = file && !AUDIO_EXTENSIONS.has(extension);

  return (
    <>
      <PageHeader eyebrow="Meeting intake" title="Upload Meeting" description="Upload an audio or video recording for AI analysis" />

      {error && <ErrorMessage message={error} />}

      <section className="content-card upload-workbench">
        <div className="upload-form-grid">
          <label><span>Meeting title</span><input type="text" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Quarterly planning" disabled={uploading} /></label>
          <label><span>Meeting date</span><input type="datetime-local" value={meetingDate} onChange={(event) => setMeetingDate(event.target.value)} disabled={uploading} /></label>
        </div>

        <div
          className={`drop-zone ${dragging ? "dragging" : ""}`}
          onDragEnter={(event) => { event.preventDefault(); setDragging(true); }}
          onDragOver={(event) => event.preventDefault()}
          onDragLeave={(event) => { event.preventDefault(); setDragging(false); }}
          onDrop={handleDrop}
          onClick={() => !uploading && inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") inputRef.current?.click(); }}
        >
          <strong>{dragging ? "Drop file to select" : "Drag and drop your audio or video"}</strong>
          <span>MP3, WAV, M4A, MP4, MOV, MKV or WEBM</span>
          <button type="button" disabled={uploading}>Choose file</button>
        </div>

        <input
          ref={inputRef}
          className="visually-hidden"
          type="file"
          accept=".mp3,.wav,.m4a,.mp4,.mov,.mkv,.webm"
          onChange={(event) => selectFile(event.target.files?.[0])}
          disabled={uploading}
        />

        {file && (
          <div className="selected-file">
            <div className="selected-file-meta">
              <strong>{file.name}</strong>
              <span>{formatFileSize(file.size)} · {isVideo ? "Video" : "Audio"}</span>
            </div>
            {previewUrl && (
              isVideo
                ? <video src={previewUrl} controls />
                : <audio src={previewUrl} controls />
            )}
          </div>
        )}

        {uploading && (
          <div className="processing-status">
            <LoadingMessage />
            <div className="progress-label"><strong>{progress.phase}</strong><span>{progress.percent}%</span></div>
            <div className="progress-track"><span style={{ width: `${progress.percent}%` }} /></div>
          </div>
        )}

        <button className="transcribe-button" type="button" onClick={handleUpload} disabled={uploading || !file}>
          {uploading ? "Processing meeting..." : "Process meeting"}
        </button>
      </section>
    </>
  );
}

export default UploadMeetingPage;
