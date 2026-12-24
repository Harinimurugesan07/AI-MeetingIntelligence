import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import { useMeetings } from "../context/useMeetings";

function SpeakerAnalyticsPage() {
  const { selectedMeeting } = useMeetings();
  const speakers = selectedMeeting?.speaker_analytics || [];
  return (
    <>
      <PageHeader eyebrow="Participation" title="Speaker Analytics" />
      {speakers.length ? <section className="content-card"><div className="speaker-list">{speakers.map((speaker) => <div className="speaker-row" key={speaker.speaker}><div className="speaker-meta"><strong>{speaker.speaker}</strong><span>{Math.round(speaker.duration_seconds)} sec · {speaker.participation_percentage}%</span></div><div className="speaker-bar"><span style={{ width: `${speaker.participation_percentage}%` }} /></div></div>)}</div></section> : <EmptyState title="Speaker timing unavailable" />}
    </>
  );
}

export default SpeakerAnalyticsPage;
