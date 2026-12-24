import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import { useMeetings } from "../context/useMeetings";

function SummaryPage() {
  const { selectedMeeting } = useMeetings();
  const intelligence = selectedMeeting?.meeting_intelligence || {};
  return (
    <>
      <PageHeader eyebrow="AI report" title="Meeting Summary" />
      {selectedMeeting ? (
        <section className="content-card">
          <h2>{selectedMeeting.title}</h2>
          <h3>AI Summary</h3>
          <p>{intelligence.summary || "No summary available."}</p>
          <h3>Cleaned Transcript</h3>
          <p className="transcript-card">{intelligence.cleaned_transcript || selectedMeeting.transcript || "No cleaned transcript available."}</p>
        </section>
      ) : <EmptyState title="No meeting selected" />}
    </>
  );
}

export default SummaryPage;
