import { useState, useRef } from "react";
import {
  uploadDocumentFile,
  createDocument,
  previewMetadata,
  previewUrlDocument,
  ingestUrlDocument,
} from "../api/client.js";

const DEFAULT_CATEGORIES = [
  "Academic",
  "Academic Rules-Guidelines",
  "Admissions",
  "administration",
  "Announcement",
  "faculty",
  "placements",
  "programs_of_study",
  "scholarships DAIICT 2026",
  "student_services",
];

export default function NewDocumentModal({ isOpen, onClose, onCreated, availableCategories = [] }) {
  const [tab, setTab] = useState("upload"); // "upload" | "url" | "editor"
  const [category, setCategory] = useState("Academic");
  const [customCategory, setCustomCategory] = useState("");

  // Upload file state
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadTitle, setUploadTitle] = useState("");
  const fileInputRef = useRef(null);

  // Import from URL state
  const [webUrl, setWebUrl] = useState("");
  const [useJsRender, setUseJsRender] = useState(false);
  const [cleanWithLlm, setCleanWithLlm] = useState(false);
  const [urlPreviewed, setUrlPreviewed] = useState(false);
  const [urlFilename, setUrlFilename] = useState("");
  const [urlTitle, setUrlTitle] = useState("");
  const [urlMarkdown, setUrlMarkdown] = useState("");
  const [extractionMethod, setExtractionMethod] = useState("");
  const [fetchingUrl, setFetchingUrl] = useState(false);

  // Manual editor state
  const [filename, setFilename] = useState("");
  const [content, setContent] = useState("");
  const [editorTitle, setEditorTitle] = useState("");
  const [docType, setDocType] = useState("Policy & Guidelines");
  const [summary, setSummary] = useState("");
  const [keywords, setKeywords] = useState("");

  // Status
  const [saving, setSaving] = useState(false);
  const [generatingAI, setGeneratingAI] = useState(false);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");

  if (!isOpen) return null;

  const categories = Array.from(
    new Set([...DEFAULT_CATEGORIES, ...availableCategories.filter((c) => c && c !== "all")])
  );

  const finalCategory = category === "custom" ? customCategory.trim() || "Academic" : category;

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedFile(file);
      setError("");
      if (!uploadTitle) {
        const nameWithoutExt = file.name.replace(/\.[^/.]+$/, "").replace(/[-_]/g, " ");
        setUploadTitle(nameWithoutExt);
      }
    }
  };

  const handleFileUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Please select a document file (.pdf, .docx, or .md) to upload.");
      return;
    }

    setSaving(true);
    setError("");
    setStatusMessage("Uploading and extracting document content…");

    try {
      await uploadDocumentFile(selectedFile, finalCategory, {
        title: uploadTitle.trim(),
      });
      if (onCreated) onCreated();
      onClose();
    } catch (err) {
      setError(err.message || "Upload failed. Please verify the document format.");
    } finally {
      setSaving(false);
      setStatusMessage("");
    }
  };

  const handlePreviewUrl = async () => {
    if (!webUrl.trim()) {
      setError("Please paste a valid college webpage URL.");
      return;
    }

    setFetchingUrl(true);
    setError("");
    setStatusMessage("Fetching webpage and dynamically converting to Markdown…");

    try {
      const res = await previewUrlDocument({
        url: webUrl.trim(),
        category: finalCategory,
        use_js_render: useJsRender,
        clean_with_llm: cleanWithLlm,
      });
      setUrlFilename(res.suggested_filename || "webpage_document.md");
      setUrlTitle(res.title || "");
      setUrlMarkdown(res.content_markdown || "");
      setExtractionMethod(res.extraction_method || "");
      setUrlPreviewed(true);
    } catch (err) {
      setError(err.message || "Could not fetch or convert this URL.");
    } finally {
      setFetchingUrl(false);
      setStatusMessage("");
    }
  };

  const handleIngestUrl = async (e) => {
    e.preventDefault();
    if (!webUrl.trim()) {
      setError("Please paste a valid college webpage URL.");
      return;
    }

    setSaving(true);
    setError("");
    setStatusMessage(
      urlPreviewed
        ? "Saving .md, extracting LLM metadata, and indexing into ChromaDB…"
        : "Fetching URL, converting to .md, extracting LLM metadata, and indexing into ChromaDB…"
    );

    try {
      await ingestUrlDocument({
        url: webUrl.trim(),
        category: finalCategory,
        filename: urlFilename.trim() || undefined,
        content: urlPreviewed && urlMarkdown.trim() ? urlMarkdown : undefined,
        title: urlTitle.trim() || undefined,
        use_js_render: useJsRender,
        clean_with_llm: cleanWithLlm,
      });
      if (onCreated) onCreated();
      onClose();
    } catch (err) {
      setError(err.message || "Failed to ingest webpage URL.");
    } finally {
      setSaving(false);
      setStatusMessage("");
    }
  };

  const handleManualCreate = async (e) => {
    e.preventDefault();
    if (!filename.trim()) {
      setError("Filename is required.");
      return;
    }
    if (!content.trim()) {
      setError("Document content cannot be empty.");
      return;
    }

    let finalName = filename.trim();
    if (!finalName.endsWith(".md") && !finalName.endsWith(".txt")) {
      finalName += ".md";
    }

    setSaving(true);
    setError("");
    setStatusMessage("Ingesting document and embedding chunks…");

    const kwArray = keywords
      .split(",")
      .map((k) => k.trim())
      .filter(Boolean);

    try {
      await createDocument({
        filename: finalName,
        category: finalCategory,
        content,
        title: editorTitle.trim() || finalName,
        document_type: docType.trim() || "Document",
        summary: summary.trim(),
        keywords: kwArray,
      });

      if (onCreated) onCreated();
      onClose();
    } catch (err) {
      setError(err.message || "Failed to create document.");
    } finally {
      setSaving(false);
      setStatusMessage("");
    }
  };

  const handleAIAutoFill = async () => {
    if (!content.trim()) {
      setError("Please write some document content first to extract metadata.");
      return;
    }
    setGeneratingAI(true);
    setError("");

    try {
      const res = await previewMetadata(content, filename || "new_document.md");
      const meta = res.metadata;
      if (meta) {
        if (!editorTitle) setEditorTitle(meta.title || "");
        if (meta.document_type) setDocType(meta.document_type);
        if (meta.summary) setSummary(meta.summary);
        if (Array.isArray(meta.keywords)) setKeywords(meta.keywords.join(", "));
      }
    } catch (err) {
      setError(err.message || "Failed to generate metadata with LLM");
    } finally {
      setGeneratingAI(false);
    }
  };

  const getFileBadge = (name) => {
    const ext = name.split(".").pop().toLowerCase();
    return ext.toUpperCase();
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-dialog new-doc-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-wrap">
            <span className="modal-badge-icon">➕</span>
            <div>
              <h2>Add Document to Knowledge Base</h2>
              <span className="modal-path-sub">
                Upload PDF/Word/Markdown, import any College Webpage URL, or draft Markdown
              </span>
            </div>
          </div>
          <button className="modal-close-btn" onClick={onClose} title="Close">
            ×
          </button>
        </div>

        {/* Tab Selector */}
        <div className="modal-tab-bar">
          <button
            type="button"
            className={`modal-tab-btn ${tab === "upload" ? "active" : ""}`}
            onClick={() => {
              setTab("upload");
              setError("");
            }}
          >
            📁 Upload File (PDF, DOCX, MD)
          </button>
          <button
            type="button"
            className={`modal-tab-btn ${tab === "url" ? "active" : ""}`}
            onClick={() => {
              setTab("url");
              setError("");
            }}
          >
            🌐 Import from URL
          </button>
          <button
            type="button"
            className={`modal-tab-btn ${tab === "editor" ? "active" : ""}`}
            onClick={() => {
              setTab("editor");
              setError("");
            }}
          >
            ✏️ Paste / Draft Markdown
          </button>
        </div>

        {error && (
          <div className="form-error-banner" style={{ margin: "14px 20px 0" }}>
            {error}
          </div>
        )}
        {statusMessage && (
          <div className="form-success-banner" style={{ margin: "14px 20px 0" }}>
            <span className="spinner-inline" /> {statusMessage}
          </div>
        )}

        {/* TAB 1: FILE UPLOAD (PDF, DOCX, MD) */}
        {tab === "upload" && (
          <form onSubmit={handleFileUpload} className="new-doc-form">
            <div className="form-group">
              <label>Target Category Folder</label>
              <select value={category} onChange={(e) => setCategory(e.target.value)}>
                {categories.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
                <option value="custom">+ New Category Folder…</option>
              </select>
            </div>

            {category === "custom" && (
              <div className="form-group">
                <label>New Folder Name</label>
                <input
                  type="text"
                  value={customCategory}
                  onChange={(e) => setCustomCategory(e.target.value)}
                  placeholder="e.g. Research_Grants"
                  required
                />
              </div>
            )}

            <div
              className={`file-dropzone ${selectedFile ? "has-file" : ""}`}
              onClick={() => fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.doc,.md,.txt"
                onChange={handleFileChange}
                style={{ display: "none" }}
              />

              {selectedFile ? (
                <div className="selected-file-card">
                  <span className={`file-type-pill file-${selectedFile.name.split(".").pop().toLowerCase()}`}>
                    {getFileBadge(selectedFile.name)}
                  </span>
                  <div className="selected-file-details">
                    <strong>{selectedFile.name}</strong>
                    <span>{Math.round(selectedFile.size / 1024)} KB</span>
                  </div>
                  <button
                    type="button"
                    className="btn-change-file"
                    onClick={(e) => {
                      e.stopPropagation();
                      fileInputRef.current?.click();
                    }}
                  >
                    Change File
                  </button>
                </div>
              ) : (
                <div className="dropzone-empty">
                  <span className="dropzone-icon">📄</span>
                  <p className="dropzone-text">Click or drag a file here to upload</p>
                  <span className="dropzone-formats">Accepts PDF (.pdf), Word (.docx), or Markdown (.md, .txt)</span>
                </div>
              )}
            </div>

            <div className="form-group" style={{ marginTop: 16 }}>
              <label>Document Title (Optional)</label>
              <input
                type="text"
                value={uploadTitle}
                onChange={(e) => setUploadTitle(e.target.value)}
                placeholder="Leave blank to use the filename or auto-detected title"
              />
            </div>

            <div className="upload-workflow-note">
              <span>
                ⚡ <strong>Automatic Pipeline:</strong> Extracts document text, generates metadata via the shared LLM
                endpoint, chunks, and selectively indexes into ChromaDB.
              </span>
            </div>

            <div className="modal-footer" style={{ padding: "14px 0 0" }}>
              <button type="button" className="btn-secondary" onClick={onClose} disabled={saving}>
                Cancel
              </button>
              <button type="submit" className="btn-primary" disabled={saving || !selectedFile}>
                {saving ? "Ingesting Document…" : "➕ Upload & Ingest into Vector DB"}
              </button>
            </div>
          </form>
        )}

        {/* TAB 2: IMPORT FROM COLLEGE WEBPAGE URL */}
        {tab === "url" && (
          <form onSubmit={handleIngestUrl} className="new-doc-form">
            <div className="form-row">
              <div className="form-group" style={{ gridColumn: "1 / -1" }}>
                <label>College Webpage URL *</label>
                <div className="url-fetch-row">
                  <input
                    type="url"
                    value={webUrl}
                    onChange={(e) => {
                      setWebUrl(e.target.value);
                      setUrlPreviewed(false);
                    }}
                    placeholder="https://www.daiict.ac.in/..."
                    required
                  />
                  <button
                    type="button"
                    className="btn-ai-inline url-preview-btn"
                    onClick={handlePreviewUrl}
                    disabled={fetchingUrl || saving}
                  >
                    {fetchingUrl ? "Fetching…" : "🔍 Fetch & Convert to .md"}
                  </button>
                </div>
              </div>
            </div>

            <div className="form-row">
              <div className="form-group">
                <label>Target Category Folder</label>
                <select value={category} onChange={(e) => setCategory(e.target.value)}>
                  {categories.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                  <option value="custom">+ New Category Folder…</option>
                </select>
              </div>

              <div className="form-group url-options-group">
                <label>Dynamic Conversion Options</label>
                <div className="url-checkboxes">
                  <label className="checkbox-inline">
                    <input
                      type="checkbox"
                      checked={useJsRender}
                      onChange={(e) => setUseJsRender(e.target.checked)}
                    />
                    <span>Render JS (for SPA pages)</span>
                  </label>
                  <label className="checkbox-inline">
                    <input
                      type="checkbox"
                      checked={cleanWithLlm}
                      onChange={(e) => setCleanWithLlm(e.target.checked)}
                    />
                    <span>Clean layout with AI</span>
                  </label>
                </div>
              </div>
            </div>

            {category === "custom" && (
              <div className="form-group">
                <label>New Folder Name</label>
                <input
                  type="text"
                  value={customCategory}
                  onChange={(e) => setCustomCategory(e.target.value)}
                  placeholder="e.g. Research_Grants"
                  required
                />
              </div>
            )}

            {urlPreviewed && (
              <>
                <div className="form-row">
                  <div className="form-group">
                    <label>Generated .md Filename</label>
                    <input
                      type="text"
                      value={urlFilename}
                      onChange={(e) => setUrlFilename(e.target.value)}
                      placeholder="webpage_document.md"
                    />
                  </div>
                  <div className="form-group">
                    <label>
                      Document Title{" "}
                      {extractionMethod && <span className="extraction-pill">{extractionMethod}</span>}
                    </label>
                    <input
                      type="text"
                      value={urlTitle}
                      onChange={(e) => setUrlTitle(e.target.value)}
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label>Converted Markdown Preview (Editable before ingesting)</label>
                  <textarea
                    className="new-doc-textarea"
                    rows={8}
                    value={urlMarkdown}
                    onChange={(e) => setUrlMarkdown(e.target.value)}
                  />
                </div>
              </>
            )}

            <div className="upload-workflow-note">
              <span>
                🌐 <strong>Dynamic Web-to-MD Pipeline:</strong> Automatically removes navbars/footers, preserves
                tables &amp; headings into <code>.md</code>, extracts metadata via the shared LLM endpoint, and indexes
                into ChromaDB.
              </span>
            </div>

            <div className="modal-footer" style={{ padding: "14px 0 0" }}>
              <button type="button" className="btn-secondary" onClick={onClose} disabled={saving || fetchingUrl}>
                Cancel
              </button>
              <button type="submit" className="btn-primary" disabled={saving || fetchingUrl || !webUrl.trim()}>
                {saving ? "Converting & Ingesting…" : "➕ Save .md & Ingest into Vector DB"}
              </button>
            </div>
          </form>
        )}

        {/* TAB 3: MANUAL DRAFT / PASTE */}
        {tab === "editor" && (
          <form onSubmit={handleManualCreate} className="new-doc-form">
            <div className="form-row">
              <div className="form-group">
                <label>Filename *</label>
                <input
                  type="text"
                  value={filename}
                  onChange={(e) => setFilename(e.target.value)}
                  placeholder="e.g. Leave_Policy_2026.md"
                  required
                />
              </div>

              <div className="form-group">
                <label>Category Folder</label>
                <select value={category} onChange={(e) => setCategory(e.target.value)}>
                  {categories.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                  <option value="custom">+ New Category Folder…</option>
                </select>
              </div>
            </div>

            {category === "custom" && (
              <div className="form-group">
                <label>New Folder Name</label>
                <input
                  type="text"
                  value={customCategory}
                  onChange={(e) => setCustomCategory(e.target.value)}
                  placeholder="e.g. Research_Grants"
                  required
                />
              </div>
            )}

            <div className="form-row">
              <div className="form-group">
                <label>Document Title</label>
                <input
                  type="text"
                  value={editorTitle}
                  onChange={(e) => setEditorTitle(e.target.value)}
                  placeholder="Official document title"
                />
              </div>
              <div className="form-group">
                <label>Classification / Type</label>
                <input
                  type="text"
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  placeholder="e.g. Academic Policy, Guide"
                />
              </div>
            </div>

            <div className="form-group">
              <div className="editor-label-row">
                <label>Markdown Content *</label>
                <button
                  type="button"
                  className="btn-ai-inline"
                  onClick={handleAIAutoFill}
                  disabled={generatingAI}
                >
                  {generatingAI ? "🤖 Analyzing…" : "🤖 Auto-Fill Metadata with AI"}
                </button>
              </div>
              <textarea
                className="new-doc-textarea"
                rows={7}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="# Document Heading&#10;&#10;Write or paste your markdown text here..."
                required
              />
            </div>

            <div className="form-row">
              <div className="form-group">
                <label>Summary (Optional)</label>
                <input
                  type="text"
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  placeholder="Brief summary for RAG retrieval"
                />
              </div>
              <div className="form-group">
                <label>Keywords (Comma-separated)</label>
                <input
                  type="text"
                  value={keywords}
                  onChange={(e) => setKeywords(e.target.value)}
                  placeholder="policy, attendance, leave"
                />
              </div>
            </div>

            <div className="modal-footer" style={{ padding: "14px 0 0" }}>
              <button type="button" className="btn-secondary" onClick={onClose} disabled={saving}>
                Cancel
              </button>
              <button type="submit" className="btn-primary" disabled={saving}>
                {saving ? "Ingesting into Vector DB…" : "➕ Save & Ingest into Vector DB"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
