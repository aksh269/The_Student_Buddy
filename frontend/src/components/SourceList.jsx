export default function SourceList({ sources }) {
  if (!sources || sources.length === 0) return null;

  const getDisplayTitle = (doc) => {
    if (doc.title) return doc.title;
    if (doc.id) {
      const filename = doc.id.split("/").pop();
      return filename.replace(/\.md(_\d+)?$/, "");
    }
    return "Untitled document";
  };

  const getEffectiveDate = (doc) => {
    const meta = doc.metadata || {};
    return meta.effective_from || meta.academic_year || "";
  };

  return (
    <div className="source-list" aria-label="Retrieved sources">
      <p className="source-list-title">Sources ({sources.length})</p>
      <div className="source-chips">
        {sources.map((doc, idx) => {
          const eff = getEffectiveDate(doc);
          return (
            <span key={doc.id ?? idx} className="source-chip" title={doc.id || ""}>
              <span className="source-chip-name">{getDisplayTitle(doc)}</span>
              {eff && <span className="source-chip-date">{eff}</span>}
            </span>
          );
        })}
      </div>
    </div>
  );
}
