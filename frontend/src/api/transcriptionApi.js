
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000";

export const transcribeAudio = async (audioFile) => {
  if (!audioFile) {
    throw new Error("Please select an audio file.");
  }

  const formData = new FormData();
  formData.append("audio", audioFile);

  let response;

  try {
    response = await fetch(`${API_BASE_URL}/transcribe`, {
      method: "POST",
      body: formData,
    });
 } catch {
    throw new Error(
      "Unable to connect to the transcription server. Please check whether the backend is running."
    );
  }

  let data;

  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an invalid response.");
  }

  if (!response.ok) {
    throw new Error(
      data?.error || "Transcription failed. Please try again."
    );
  }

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
