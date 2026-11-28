export default function SourceList({ sources }) {
  if (!sources || sources.length === 0) return null;

  const getDisplayTitle = (doc) => {
    if (doc.title) return doc.title;
    if (doc.id) {
      // e.g. Academic/Minor_RAS_Policy_Document.md_2 -> Minor_RAS_Policy_Document
      const filename = doc.id.split('/').pop();
      return filename.replace(/\.md(_\d+)?$/, '');
    }
    return "Untitled document";
  };

  return (
    <div className="source-list" aria-label="Retrieved sources">
      <p className="source-list-title">Sources ({sources.length})</p>
      <ul>
        {sources.map((doc, idx) => (
          <li key={doc.id ?? idx} className="source-item">
            <span className="source-title">{getDisplayTitle(doc)}</span>
            {doc.id && <span className="source-id">ID: {doc.id}</span>}
            {typeof doc.distance === "number" && (
              <span className="source-distance">
                distance: {doc.distance.toFixed(3)}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}