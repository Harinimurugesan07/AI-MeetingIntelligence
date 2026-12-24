import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import { useMeetings } from "../context/useMeetings";

function DecisionsPage() {
  const { selectedMeeting } = useMeetings();
  const decisions = selectedMeeting?.meeting_intelligence?.decisions || [];
  return (
    <>
      <PageHeader eyebrow="AI analysis" title="Meeting Decisions" />
      {decisions.length ? <section className="content-card"><ul>{decisions.map((item, index) => <li key={`${item.decision}-${index}`}><strong>{item.decision}</strong><span>Made by: {item.made_by || "Team"}</span></li>)}</ul></section> : <EmptyState title="No confirmed decisions found" />}
    </>
  );
}

export default DecisionsPage;
