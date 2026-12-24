import { useCallback, useEffect, useState } from "react";
import { getMeeting, listMeetings } from "../api/transcriptionApi";
import { MeetingContext } from "./MeetingContextStore";


export function MeetingProvider({ children }) {
  const [meetings, setMeetings] = useState([]);
  const [selectedMeeting, setSelectedMeeting] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refreshMeetings = useCallback(async (params = {}) => {
    setLoading(true);
    try {
      const data = await listMeetings(params);
      setMeetings(data.meetings || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    listMeetings()
      .then((data) => {
        if (active) setMeetings(data.meetings || []);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const reopenMeeting = async (meetingId) => {
    const data = await getMeeting(meetingId);
    setSelectedMeeting(data.meeting);
    setError("");
    return data.meeting;
  };

  const selectProcessedMeeting = (transcriptionResult) => {
    setSelectedMeeting({
      id: transcriptionResult.meeting_id,
      title: transcriptionResult.title || transcriptionResult.filename?.replace(/\.[^.]+$/, "") || "Meeting",
      meeting_date: transcriptionResult.meeting_date || new Date().toISOString(),
      filename: transcriptionResult.filename,
      transcript: transcriptionResult.transcript,
      formatted_speaker_transcript: transcriptionResult.formatted_speaker_transcript,
      meeting_intelligence: transcriptionResult.meeting_intelligence || transcriptionResult.analysis,
      speaker_analytics: transcriptionResult.speaker_analytics || [],
    });
  };

  return (
    <MeetingContext.Provider value={{
      meetings,
      selectedMeeting,
      setSelectedMeeting,
      reopenMeeting,
      selectProcessedMeeting,
      refreshMeetings,
      loading,
      error,
      setError,
    }}>
      {children}
    </MeetingContext.Provider>
  );
}
