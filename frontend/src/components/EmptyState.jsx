function EmptyState({ title = "Nothing selected", description = "Upload or reopen a meeting to continue." }) {
  return (
    <div className="empty-state">
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  );
}

export default EmptyState;
