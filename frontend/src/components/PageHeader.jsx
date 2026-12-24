function PageHeader({ eyebrow, title, description }) {
  return (
    <header className="page-header">
      {eyebrow && <p>{eyebrow}</p>}
      <h1>{title}</h1>
      {description && <span>{description}</span>}
    </header>
  );
}

export default PageHeader;
