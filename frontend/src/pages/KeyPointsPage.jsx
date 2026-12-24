import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import { useMeetings } from "../context/useMeetings";

function KeyPointsPage() {
  const { selectedMeeting } = useMeetings();
  const points = selectedMeeting?.meeting_intelligence?.key_points || [];
  return (
    <>
      <PageHeader eyebrow="AI analysis" title="Key Discussion Points" />
      {points.length ? <section className="content-card"><ul>{points.map((point, index) => <li key={`${point}-${index}`}>{point}</li>)}</ul></section> : <EmptyState title="No key points found" />}
    </>
  );
}

export default KeyPointsPage;
