import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import { useMeetings } from "../context/useMeetings";

function TranscriptPage() {
  const { selectedMeeting } = useMeetings();
  return (
    <>
      <PageHeader eyebrow="Source text" title="Transcript" />
      {selectedMeeting ? (
        <section className="content-card transcript-card">
          <p>{selectedMeeting.formatted_speaker_transcript || selectedMeeting.transcript || "No transcript available."}</p>
        </section>
      ) : <EmptyState title="No transcript selected" />}
    </>
  );
}

export default TranscriptPage;
