import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import { useMeetings } from "../context/useMeetings";
import { deleteMeeting } from "../api/transcriptionApi";

function HistoryPage() {
  const navigate = useNavigate();
  const { meetings, loading, refreshMeetings, reopenMeeting, setError } = useMeetings();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [error, setLocalError] = useState("");

  useEffect(() => {
    refreshMeetings();
  }, [refreshMeetings]);

  const applyFilters = () => {
    const params = {};
    if (search) params.q = search;
    if (status) params.status = status;
    refreshMeetings(params);
  };

  const reopen = async (meetingId) => {
    setLocalError("");
    try {
      await reopenMeeting(meetingId);
      navigate("/summary");
    } catch (err) {
      setLocalError(err.message);
    }
  };

  const remove = async (meetingId) => {
    setLocalError("");
    try {
      await deleteMeeting(meetingId);
      await refreshMeetings(search || status ? { q: search || undefined, status: status || undefined } : {});
    } catch (err) {
      setLocalError(err.message);
      setError(err.message);
    }
  };

  return (
    <>
      <PageHeader eyebrow="Meeting records" title="Meeting History" description="Search, filter and reopen previous meetings" />
      {error && <ErrorMessage message={error} />}

      <section className="content-card">
        <div className="history-toolbar">
          <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => event.key === "Enter" && applyFilters()} placeholder="Search title or transcript" />
          <select value={status} onChange={(event) => { setStatus(event.target.value); const params = { status: event.target.value }; if (search) params.q = search; refreshMeetings(params); }}>
            <option value="">All statuses</option>
            <option value="Pending">Pending</option>
            <option value="In Progress">In Progress</option>
            <option value="Completed">Completed</option>
          </select>
          <button type="button" onClick={applyFilters}>Search</button>
        </div>

        {loading ? <p className="history-empty">Loading meetings...</p> : meetings.length === 0 ? (
          <EmptyState title="No meetings found" />
        ) : (
          <div className="history-table-wrap">
            <table className="action-table"><thead><tr><th>Meeting</th><th>Date</th><th>File</th><th>Actions</th></tr></thead>
              <tbody>{meetings.map((meeting) => (
                <tr key={meeting.id}><td><strong>{meeting.title}</strong></td><td>{meeting.meeting_date ? new Date(meeting.meeting_date).toLocaleDateString() : "No date"}</td><td>{meeting.filename || "Not specified"}</td><td><button type="button" onClick={() => reopen(meeting.id)}>Open</button><button type="button" className="danger-button" onClick={() => remove(meeting.id)}>Delete</button></td></tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

export default HistoryPage;
