export default function SourceList({ sources }) {
  if (!sources || sources.length === 0) return null;

  const getDisplayTitle = (doc) => {
    if (doc.title) return doc.title;
    const raw = doc.full_path || doc.id || "";
    if (raw) {
      const filename = raw.split("/").pop();
      return filename.replace(/\.md(_\d+)?$/, "").replace(/_/g, " ");
    }
    return "Institute document";
  };

  const getEffectiveDate = (doc) => {
    if (doc.effective_year) return doc.effective_year;
    const meta = doc.metadata || {};
    return meta.effective_from || meta.academic_year || "";
  };

  return (
    <div className="source-list" aria-label="Retrieved sources">
      <p className="source-list-title">Sources ({sources.length})</p>
      <div className="source-chips">
        {sources.map((doc, idx) => {
          const eff = getEffectiveDate(doc);
          const title = getDisplayTitle(doc);
          const showEff = eff && !title.includes(eff);
          return (
            <span key={doc.id ?? idx} className="source-chip" title={doc.full_path || doc.id || ""}>
              <span className="source-chip-name">{title}</span>
              {showEff && <span className="source-chip-date">{eff}</span>}
            </span>
          );
        })}
      </div>
    </div>
  );
}
