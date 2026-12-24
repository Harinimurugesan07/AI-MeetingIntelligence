
import "./ResultSection.css";

function ResultSection({ result }) {
  const analysis = result.analysis || result.meeting_intelligence || {};

  const keywords = analysis.keywords || [];
  const actionItems = analysis.action_items || [];
  const decisions = analysis.decisions || [];
  const keyPoints = analysis.key_points || [];

  return (
    <section className="results">

      <div className="result-card">
        <h2>Transcript</h2>
        <p>{result.transcript || "No transcript available."}</p>
      </div>

      <div className="result-card">
        <h2>Cleaned Transcript</h2>
        <p>{analysis.cleaned_transcript || "No cleaned transcript available."}</p>
      </div>

      <div className="result-card">
        <h2>Meeting Summary</h2>
        <p>{analysis.summary || "No summary available."}</p>
      </div>

      <div className="result-card">
        <h2>Keywords</h2>

        <div className="keywords">
          {keywords.length === 0 ? (
            <p>No keywords found.</p>
          ) : (
            keywords.map((keyword, index) => (
              <span key={index}>{keyword}</span>
            ))
          )}
        </div>
      </div>

      <div className="result-card">
        <h2>Action Items</h2>

        {actionItems.length === 0 ? (
          <p>No action items found.</p>
        ) : (
          <ul>
            {actionItems.map((item, index) => (
              <li key={index}>
                <strong>{item.task}</strong>
                <br />
                Person: {item.person || "Unassigned"}
                <br />
                Deadline: {item.deadline || "Not specified"}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="result-card">
        <h2>Meeting Decisions</h2>

        {decisions.length === 0 ? (
          <p>No confirmed decisions found.</p>
        ) : (
          <ul>
            {decisions.map((item, index) => (
              <li key={index}>
                <strong>{item.decision}</strong>
                <br />
                Decided by: {item.made_by || "Team"}
                <br />
                Evidence: {item.evidence || "No evidence available."}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="result-card">
        <h2>Key Discussion Points</h2>

        {keyPoints.length === 0 ? (
          <p>No key discussion points found.</p>
        ) : (
          <ul>
            {keyPoints.map((point, index) => (
              <li key={index}>{point}</li>
            ))}
          </ul>
        )}
      </div>

    </section>
  );
}

export default ResultSection;
