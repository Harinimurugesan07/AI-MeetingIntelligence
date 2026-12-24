import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import { useMeetings } from "../context/useMeetings";

function DashboardPage() {
  const { meetings, loading } = useMeetings();
  const actionCount = meetings.reduce((count, meeting) => {
    const intelligence = meeting.meeting_intelligence || {};
    return count + (intelligence.action_items?.length || 0);
  }, 0);

  return (
    <>
      <PageHeader eyebrow="Meeting management" title="Dashboard" description="Overview of recent meeting intelligence" />
      <div className="stats-grid">
        <article className="stat-card"><span>Total meetings</span><strong>{loading ? "..." : meetings.length}</strong></article>
        <article className="stat-card"><span>Recent meetings</span><strong>{meetings.slice(0, 5).length}</strong></article>
        <article className="stat-card"><span>Extracted tasks</span><strong>{actionCount}</strong></article>
      </div>
      {meetings.length === 0 ? <EmptyState title="No meetings yet" description="Upload a meeting to start building your history." /> : (
        <section className="content-card">
          <h2>Recent meetings</h2>
          <div className="meeting-list">
            {meetings.slice(0, 5).map((meeting) => (
              <article key={meeting.id} className="meeting-row">
                <strong>{meeting.title}</strong>
                <span>{meeting.meeting_date ? new Date(meeting.meeting_date).toLocaleDateString() : "No date"}</span>
              </article>
            ))}
          </div>
        </section>
      )}
    </>
  );
}

export default DashboardPage;
