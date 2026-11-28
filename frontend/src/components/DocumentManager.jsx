import { useState, useEffect, useMemo } from "react";
import { listDocuments, deleteDocument } from "../api/client.js";
import MDFileInspectorModal from "./MDFileInspectorModal.jsx";
import NewDocumentModal from "./NewDocumentModal.jsx";

export default function DocumentManager({ onClose }) {
  const [documents, setDocuments] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Filters
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("all");

  // Modals state
  const [inspectPath, setInspectPath] = useState(null);
  const [isNewDocOpen, setIsNewDocOpen] = useState(false);

  useEffect(() => {
    loadDocs();
  }, [selectedCategory]);

  const loadDocs = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await listDocuments({
        search: "",
        category: selectedCategory === "all" ? "" : selectedCategory,
        limit: 1000, // Load all documents cleanly
      });
      setDocuments(data.documents || []);
      setTotalCount(data.total || (data.documents ? data.documents.length : 0));
    } catch (err) {
      setError(err.message || "Failed to load documents");
    } finally {
      setLoading(false);
    }
  };

  const categories = useMemo(() => {
    const cats = new Set(documents.map((d) => d.category).filter(Boolean));
    return ["all", ...Array.from(cats).sort()];
  }, [documents]);

  const filteredDocs = useMemo(() => {
    if (!search.trim()) return documents;
    const q = search.toLowerCase();
    return documents.filter((d) => {
      const title = (d.title || "").toLowerCase();
      const path = (d.source_path || "").toLowerCase();
      const summary = (d.summary || "").toLowerCase();
      const keywords = Array.isArray(d.keywords) ? d.keywords.join(" ").toLowerCase() : "";
      return title.includes(q) || path.includes(q) || summary.includes(q) || keywords.includes(q);
    });
  }, [documents, search]);

  const handleDelete = async (doc) => {
    if (
      !confirm(
        `Are you sure you want to remove all vectors for '${doc.filename}' from ChromaDB?\n\n(This will delete ${doc.chunk_count} chunk embeddings from the vector database).`
      )
    ) {
      return;
    }

    try {
      await deleteDocument(doc.source_path);
      setSuccessMsg(`Deleted vectors for '${doc.filename}' from ChromaDB.`);
      await loadDocs();
    } catch (err) {
      setError(err.message || "Failed to delete document vectors");
    }
  };

  return (
    <div className="doc-manager-container">
      {/* Clean Top Header */}
      <div className="doc-manager-header">
        <div className="doc-manager-title">
          <span className="doc-manager-icon">📚</span>
          <div>
            <div className="title-row">
              <h2>Knowledge Base & Vector Database</h2>
              <span className="kb-count-pill">{totalCount} Documents</span>
            </div>
            <p>Inspect, edit, and add documents with selective ChromaDB updates.</p>
          </div>
        </div>

        <div className="doc-manager-top-actions">
          <button className="btn-primary btn-add-doc" onClick={() => setIsNewDocOpen(true)}>
            <span aria-hidden="true">➕</span> Add Document
          </button>
          <button className="btn-secondary" onClick={loadDocs} title="Reload Documents">
            🔄 Refresh
          </button>
          <button className="btn-close-view" onClick={onClose} title="Back to Assistant">
            ← Back to Chat
          </button>
        </div>
      </div>

      {/* Clean Filter and Search Bar */}
      <div className="doc-filter-bar clean-filter-bar">
        <div className="doc-search-box">
          <span className="search-icon">🔍</span>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search documents by title, keyword, or path…"
          />
          {search && (
            <button className="clear-search-btn" onClick={() => setSearch("")}>
              ×
            </button>
          )}
        </div>

        {/* Category Dropdown */}
        <div className="category-select-wrap">
          <span className="filter-label">Folder:</span>
          <select value={selectedCategory} onChange={(e) => setSelectedCategory(e.target.value)}>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c === "all" ? "All Folders" : c}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && <div className="form-error-banner">{error}</div>}
      {successMsg && <div className="form-success-banner">{successMsg}</div>}

      {/* Documents Table */}
      {loading ? (
        <div className="loading-spinner-wrap">
          <div className="loading-spinner" />
          <p>Loading documents from ChromaDB…</p>
        </div>
      ) : (
        <div className="doc-table-container">
          <table className="doc-table">
            <thead>
              <tr>
                <th>Document Title & Path</th>
                <th>Category</th>
                <th>Chunks in ChromaDB</th>
                <th>Size</th>
                <th>Last Modified</th>
                <th className="actions-th">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredDocs.map((doc) => (
                <tr key={doc.source_path}>
                  <td className="doc-title-cell">
                    <div className="doc-title-text" title={doc.title}>
                      <span className="doc-md-badge">MD</span>
                      <strong>{doc.title || doc.filename}</strong>
                    </div>
                    <span className="doc-subpath">{doc.source_path}</span>
                    {doc.summary && <p className="doc-summary-snip">{doc.summary.slice(0, 110)}…</p>}
                  </td>
                  <td>
                    <span className="category-tag">{doc.category}</span>
                  </td>
                  <td>
                    <span className="chunks-tag">🧩 {doc.chunk_count} chunks</span>
                  </td>
                  <td>{Math.round((doc.size_bytes || 0) / 1024)} KB</td>
                  <td>{doc.updated_at ? doc.updated_at.slice(0, 10) : "—"}</td>
                  <td className="actions-cell">
                    <button
                      className="btn-inspect-edit"
                      onClick={() => setInspectPath(doc.source_path)}
                      title="Inspect full details, frontmatter, and chunks"
                    >
                      ✏️ Inspect & Edit
                    </button>
                    <button
                      className="btn-danger-small"
                      onClick={() => handleDelete(doc)}
                      title="Remove from ChromaDB"
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
              {filteredDocs.length === 0 && (
                <tr>
                  <td colSpan={6} className="no-docs-cell">
                    No documents found matching "{search}".
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Inspect & Edit Modal */}
      {inspectPath && (
        <MDFileInspectorModal
          isOpen={Boolean(inspectPath)}
          sourcePath={inspectPath}
          onClose={() => setInspectPath(null)}
          onUpdated={loadDocs}
        />
      )}

      {/* Add New Document Modal */}
      {isNewDocOpen && (
        <NewDocumentModal
          isOpen={isNewDocOpen}
          onClose={() => setIsNewDocOpen(false)}
          onCreated={loadDocs}
          availableCategories={categories}
        />
      )}
    </div>
  );
}
