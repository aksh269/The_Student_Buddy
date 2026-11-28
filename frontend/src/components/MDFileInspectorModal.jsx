import { useState, useEffect } from "react";
import { getDocumentDetails, updateDocument, previewMetadata } from "../api/client.js";

export default function MDFileInspectorModal({ isOpen, sourcePath, onClose, onUpdated }) {
  const [doc, setDoc] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Tabs: 'editor' | 'preview' | 'chunks' | 'ai-metadata'
  const [activeTab, setActiveTab] = useState("editor");

  // Editable fields
  const [content, setContent] = useState("");
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState("");
  const [summary, setSummary] = useState("");
  const [keywords, setKeywords] = useState("");

  // States for actions
  const [saving, setSaving] = useState(false);
  const [generatingAI, setGeneratingAI] = useState(false);
  const [expandedChunkId, setExpandedChunkId] = useState(null);

  useEffect(() => {
    if (isOpen && sourcePath) {
      loadDoc();
    } else {
      setDoc(null);
      setError("");
      setSuccessMsg("");
    }
  }, [isOpen, sourcePath]);

  const loadDoc = async () => {
    setLoading(true);
    setError("");
    setSuccessMsg("");
    try {
      const data = await getDocumentDetails(sourcePath);
      setDoc(data);
      setContent(data.content || "");
      setTitle(data.metadata?.title || data.filename);
      setDocType(data.metadata?.document_type || "Document");
      setSummary(data.metadata?.summary || "");
      setKeywords(Array.isArray(data.metadata?.keywords) ? data.metadata.keywords.join(", ") : "");
      setActiveTab("editor");
    } catch (err) {
      setError(err.message || "Failed to load document details");
    } finally {
      setLoading(false);
    }
  };

  const handleRegenerateAIMetadata = async () => {
    if (!content.trim()) return;
    setGeneratingAI(true);
    setError("");
    try {
      const res = await previewMetadata(content, doc?.filename || "document.md");
      const meta = res.metadata;
      if (meta) {
        setTitle(meta.title || title);
        setDocType(meta.document_type || docType);
        setSummary(meta.summary || summary);
        if (Array.isArray(meta.keywords)) {
          setKeywords(meta.keywords.join(", "));
        }
        setSuccessMsg("Metadata refreshed using the shared LLM endpoint!");
      }
    } catch (err) {
      setError(err.message || "Failed to generate metadata with LLM");
    } finally {
      setGeneratingAI(false);
    }
  };

  const handleSaveAndSync = async () => {
    if (!content.trim()) {
      setError("Document content cannot be empty.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccessMsg("");

    const kwArray = keywords
      .split(",")
      .map((k) => k.trim())
      .filter(Boolean);

    try {
      const result = await updateDocument(sourcePath, {
        content,
        title,
        document_type: docType,
        summary,
        keywords: kwArray,
      });

      setSuccessMsg(
        `Document updated! ChromaDB re-indexed ${result.chunk_count} chunks. Only this document was modified.`
      );
      if (onUpdated) onUpdated();
      // Reload updated details and chunks
      await loadDoc();
    } catch (err) {
      setError(err.message || "Failed to update vector database");
    } finally {
      setSaving(false);
    }
  };

  if (!isOpen) return null;

  const stats = doc?.stats || {};
  const frontmatter = doc?.frontmatter || {};
  const hasFrontmatter = Object.keys(frontmatter).length > 0;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-dialog md-inspector-modal" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="modal-header">
          <div className="modal-title-wrap">
            <span className="modal-badge-icon">{doc?.is_md ? "📝" : "📄"}</span>
            <div>
              <h2>{title || sourcePath}</h2>
              <span className="modal-path-sub">{sourcePath}</span>
            </div>
          </div>
          <button className="modal-close-btn" onClick={onClose} title="Close">
            ×
          </button>
        </div>

        {loading ? (
          <div className="modal-loading-body">
            <div className="loading-spinner" />
            <p>Loading document and ChromaDB vectors…</p>
          </div>
        ) : (
          <div className="inspector-content">
            {error && <div className="form-error-banner">{error}</div>}
            {successMsg && <div className="form-success-banner">{successMsg}</div>}

            {/* Document Metrics Bar */}
            <div className="doc-metrics-bar">
              <div className="metric-chip">
                <span className="metric-label">Format:</span>
                <span className="metric-val uppercase">{doc?.file_type}</span>
              </div>
              <div className="metric-chip">
                <span className="metric-label">Size:</span>
                <span className="metric-val">{Math.round((stats.size_bytes || 0) / 1024)} KB</span>
              </div>
              <div className="metric-chip">
                <span className="metric-label">Lines:</span>
                <span className="metric-val">{stats.line_count || 0}</span>
              </div>
              <div className="metric-chip">
                <span className="metric-label">Words:</span>
                <span className="metric-val">{stats.word_count || 0}</span>
              </div>
              <div className="metric-chip highlight-chip">
                <span className="metric-label">ChromaDB Chunks:</span>
                <span className="metric-val">{doc?.chunk_count || 0}</span>
              </div>
            </div>

            {/* YAML Frontmatter Inspector (for MD files) */}
            {hasFrontmatter && (
              <div className="frontmatter-box">
                <div className="frontmatter-title">
                  <span>📌 Frontmatter Metadata (YAML)</span>
                </div>
                <div className="frontmatter-grid">
                  {Object.entries(frontmatter).map(([k, v]) => (
                    <div key={k} className="frontmatter-item">
                      <span className="fm-key">{k}:</span>
                      <span className="fm-val">{typeof v === "object" ? JSON.stringify(v) : String(v)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Inspector Navigation Tabs */}
            <div className="inspector-tabs" role="tablist">
              <button
                className={`tab-btn ${activeTab === "editor" ? "active" : ""}`}
                onClick={() => setActiveTab("editor")}
              >
                ✏️ Markdown Editor
              </button>
              <button
                className={`tab-btn ${activeTab === "preview" ? "active" : ""}`}
                onClick={() => setActiveTab("preview")}
              >
                👁️ Preview
              </button>
              <button
                className={`tab-btn ${activeTab === "chunks" ? "active" : ""}`}
                onClick={() => setActiveTab("chunks")}
              >
                🧩 Vector Chunks ({doc?.chunk_count || 0})
              </button>
              <button
                className={`tab-btn ${activeTab === "ai-metadata" ? "active" : ""}`}
                onClick={() => setActiveTab("ai-metadata")}
              >
                🤖 AI Metadata
              </button>
            </div>

            {/* Tab 1: Editor */}
            {activeTab === "editor" && (
              <div className="tab-pane editor-pane">
                <textarea
                  className="md-textarea"
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  placeholder="Enter markdown content..."
                  spellCheck={false}
                />
              </div>
            )}

            {/* Tab 2: Preview */}
            {activeTab === "preview" && (
              <div className="tab-pane preview-pane">
                <div className="markdown-render-area">
                  <pre className="preview-pre">{content}</pre>
                </div>
              </div>
            )}

            {/* Tab 3: ChromaDB Chunks View */}
            {activeTab === "chunks" && (
              <div className="tab-pane chunks-pane">
                <div className="chunks-intro">
                  <p>
                    These are the exact chunks and embeddings currently indexed in ChromaDB for this document.
                    When you save updates, only these chunks are replaced.
                  </p>
                </div>
                <div className="chunks-list">
                  {doc?.chunks?.map((chunk) => {
                    const isExpanded = expandedChunkId === chunk.id;
                    return (
                      <div key={chunk.id} className="chunk-card">
                        <div
                          className="chunk-card-header"
                          onClick={() => setExpandedChunkId(isExpanded ? null : chunk.id)}
                        >
                          <div className="chunk-header-left">
                            <span className="chunk-badge">#{chunk.chunk_index}</span>
                            <span className="chunk-section">{chunk.section || "General Section"}</span>
                          </div>
                          <div className="chunk-header-right">
                            <span className="chunk-chars">{chunk.char_length} chars</span>
                            <span className="chunk-arrow">{isExpanded ? "▲" : "▼"}</span>
                          </div>
                        </div>
                        {isExpanded && (
                          <div className="chunk-body">
                            <div className="chunk-id-tag">ID: {chunk.id}</div>
                            <pre className="chunk-text">{chunk.text}</pre>
                          </div>
                        )}
                      </div>
                    );
                  })}
                  {(!doc?.chunks || doc.chunks.length === 0) && (
                    <div className="no-chunks-alert">No chunks currently found in ChromaDB for this document.</div>
                  )}
                </div>
              </div>
            )}

            {/* Tab 4: AI Metadata */}
            {activeTab === "ai-metadata" && (
              <div className="tab-pane ai-metadata-pane">
                <div className="ai-meta-banner">
                  <div>
                    <strong>Shared LLM Inference Endpoint Integration</strong>
                    <p>Uses the exact same vLLM / OpenAI endpoint configured for StudentBuddy inference.</p>
                  </div>
                  <button
                    type="button"
                    className="btn-ai-refresh"
                    onClick={handleRegenerateAIMetadata}
                    disabled={generatingAI}
                  >
                    {generatingAI ? "🤖 Generating…" : "🤖 Refresh with AI"}
                  </button>
                </div>

                <div className="form-group">
                  <label>Official Document Title</label>
                  <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} />
                </div>

                <div className="form-group">
                  <label>Document Classification / Type</label>
                  <input type="text" value={docType} onChange={(e) => setDocType(e.target.value)} />
                </div>

                <div className="form-group">
                  <label>Summary</label>
                  <textarea
                    rows={3}
                    value={summary}
                    onChange={(e) => setSummary(e.target.value)}
                    placeholder="Concise overview for retrieval..."
                  />
                </div>

                <div className="form-group">
                  <label>Keywords / Tags (comma-separated)</label>
                  <input
                    type="text"
                    value={keywords}
                    onChange={(e) => setKeywords(e.target.value)}
                    placeholder="admissions, fees, eligibility"
                  />
                </div>
              </div>
            )}
          </div>
        )}

        {/* Footer */}
        <div className="modal-footer inspector-footer">
          <div className="footer-notice">
            <span className="notice-icon">⚡</span>
            <span>
              <strong>Selective Ingestion:</strong> Only this document will be re-chunked and embedded in ChromaDB.
            </span>
          </div>

          <div className="footer-actions">
            <button className="btn-secondary" onClick={onClose} disabled={saving}>
              Close
            </button>
            <button className="btn-primary btn-save-update" onClick={handleSaveAndSync} disabled={saving || loading}>
              {saving ? "Updating ChromaDB…" : "Save & Update Vector DB"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
