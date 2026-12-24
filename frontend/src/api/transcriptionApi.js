
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000";

const apiRequest = async (path, options = {}) => {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, options);
  } catch {
    throw new Error("Unable to connect to the meeting server.");
  }

  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an invalid response.");
  }

  if (!response.ok) {
    throw new Error(data?.error || "The request failed. Please try again.");
  }
  return data;
};

export const transcribeAudio = async (
  audioFile,
  title = "",
  meetingDate = "",
  onProgress
) => {
  if (!audioFile) {
    throw new Error("Please select an audio or video file.");
  }

  const formData = new FormData();
  formData.append("audio", audioFile);
  if (title.trim()) formData.append("title", title.trim());
  if (meetingDate) formData.append("meeting_date", meetingDate);

  const data = await new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();

    xhr.open("POST", `${API_BASE_URL}/transcribe`, true);
    xhr.timeout = 10 * 60 * 1000;

    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable) return;
      const percent = Math.round((event.loaded / event.total) * 100);
      onProgress?.({
        phase: percent >= 100 ? "Processing meeting" : "Uploading file",
        percent,
      });
    };

    xhr.onreadystatechange = () => {
      if (xhr.readyState === XMLHttpRequest.LOADING) {
        onProgress?.({ phase: "Processing meeting", percent: 100 });
      }
    };

    xhr.onload = () => {
      let response;
      try {
        response = JSON.parse(xhr.responseText);
      } catch {
        reject(new Error("The server returned an invalid response."));
        return;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.({ phase: "Complete", percent: 100 });
        resolve(response);
      } else {
        reject(new Error(response?.error || `Transcription failed (HTTP ${xhr.status}). Please try again.`));
      }
    };

    xhr.onerror = () => {
      reject(new Error("Unable to connect to the transcription server. Confirm Flask is running on http://127.0.0.1:5000 and CORS is configured for this frontend port."));
    };

    xhr.ontimeout = () => {
      reject(new Error("Meeting processing timed out. The file may still be processing; check meeting history and try again."));
    };

    onProgress?.({ phase: "Preparing upload", percent: 0 });
    xhr.send(formData);
  });

  if (
    !data ||
    typeof data !== "object" ||
    typeof data.transcript !== "string"
  ) {
    throw new Error("The server response is missing a valid transcript.");
  }

  const analysis = data.analysis || data.meeting_intelligence;

  if (!analysis || typeof analysis !== "object") {
    throw new Error("Meeting intelligence analysis is missing.");
  }

  return {
    ...data,
    analysis,
  };
};

export const checkApiHealth = async () => {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/health`);
  } catch {
    throw new Error("Unable to reach the Flask API at http://127.0.0.1:5000.");
  }

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.status === "degraded"
      ? "Flask is running, but FFmpeg, Ollama or Hugging Face configuration is not ready."
      : "The backend health check failed.");
  }
  return data;
};

export const listMeetings = (params = {}) => {
  const searchParams = new URLSearchParams(params);
  const query = searchParams.toString();
  return apiRequest(`/meetings${query ? `?${query}` : ""}`);
};

export const getMeeting = (meetingId) => apiRequest(`/meetings/${meetingId}`);

export const updateMeeting = (meetingId, payload) => apiRequest(`/meetings/${meetingId}`, {
  method: "PATCH",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
});

export const deleteMeeting = (meetingId) => apiRequest(`/meetings/${meetingId}`, {
  method: "DELETE",
});

export const updateActionItem = (meetingId, itemId, payload) => apiRequest(
  `/meetings/${meetingId}/action-items/${itemId}`,
  {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }
);

export const downloadMeetingReport = async (meetingId) => {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/meetings/${meetingId}/report.pdf`);
  } catch {
    throw new Error("Unable to download the meeting report.");
  }

  if (!response.ok) {
    throw new Error("Unable to download the meeting report.");
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "meeting-report.pdf";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
};
