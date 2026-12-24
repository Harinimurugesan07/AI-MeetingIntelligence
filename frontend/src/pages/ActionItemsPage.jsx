import { useState } from "react";
import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import { useMeetings } from "../context/useMeetings";
import { updateActionItem } from "../api/transcriptionApi";

function ActionItemsPage() {
  const { selectedMeeting } = useMeetings();
  const items = selectedMeeting?.meeting_intelligence?.action_items || [];
  const [drafts, setDrafts] = useState(() => items.map((item) => ({ ...item, person: item.person || "Team", deadline: item.deadline || "", status: item.status || "Pending" })));
  const [error, setError] = useState("");
  const { setSelectedMeeting, refreshMeetings } = useMeetings();

  const updateDraft = (index, field, value) => setDrafts((current) => current.map((item, itemIndex) => itemIndex === index ? { ...item, [field]: value } : item));

  const saveItem = async (item) => {
    setError("");
    try {
      const result = await updateActionItem(selectedMeeting.id, item.id, {
        task: item.task,
        person: item.person,
        deadline: item.deadline,
        status: item.status,
      });
      setSelectedMeeting((current) => current ? {
        ...current,
        meeting_intelligence: {
          ...current.meeting_intelligence,
          action_items: drafts.map((draft) => draft.id === item.id ? { ...draft, ...result.action_item } : draft),
        },
      } : current);
      await refreshMeetings();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <>
      <PageHeader eyebrow="Task management" title="Action Items" />
      {error && <ErrorMessage message={error} />}
      {drafts.length ? (
        <section className="content-card action-table-wrap">
          <table className="action-table"><thead><tr><th>Task</th><th>Assigned person</th><th>Deadline</th><th>Status</th><th /></tr></thead><tbody>{drafts.map((item, index) => <tr key={item.id || item.task}><td><input value={item.task} onChange={(event) => updateDraft(index, "task", event.target.value)} /></td><td><input value={item.person} onChange={(event) => updateDraft(index, "person", event.target.value)} /></td><td><input value={item.deadline} placeholder="No deadline" onChange={(event) => updateDraft(index, "deadline", event.target.value)} /></td><td><select value={item.status} onChange={(event) => updateDraft(index, "status", event.target.value)}><option>Pending</option><option>In Progress</option><option>Completed</option></select></td><td>{item.id && <button type="button" onClick={() => saveItem(item)}>Save</button>}</td></tr>)}</tbody></table>
        </section>
      ) : <EmptyState title="No action items found" />}
    </>
  );
}

export default ActionItemsPage;
