import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import { useMeetings } from "../context/useMeetings";
import { downloadMeetingReport } from "../api/transcriptionApi";

function DownloadReportPage() {
  const { selectedMeeting } = useMeetings();
  return (
    <>
      <PageHeader eyebrow="Export" title="Download Report" />
      {selectedMeeting ? (
        <section className="content-card">
          <h2>{selectedMeeting.title}</h2>
          <button type="button" className="secondary-button" onClick={() => downloadMeetingReport(selectedMeeting.id)}>Download PDF</button>
        </section>
      ) : <EmptyState title="No meeting selected" description="Reopen a meeting from Meeting History before exporting." />}
    </>
  );
}

export default DownloadReportPage;
