import SourceList from "./SourceList.jsx";
import LoadingIndicator from "./LoadingIndicator.jsx";

function escapeHtml(str) {
  return (str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatInline(escaped) {
  return escaped
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
}

function renderSafeMarkdown(rawText) {
  const escaped = escapeHtml(rawText);
  const lines = escaped.split("\n");
  const html = [];
  let inList = false;
  let inTable = false;

  const closeList = () => {
    if (inList) {
      html.push("</ul>");
      inList = false;
    }
  };
  const closeTable = () => {
    if (inTable) {
      html.push("</tbody></table></div>");
      inTable = false;
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) {
      closeList();
      closeTable();
      continue;
    }
    if (line.startsWith("|") && line.endsWith("|")) {
      closeList();
      const cells = line.slice(1, -1).split("|").map((c) => c.trim());
      if (cells.every((c) => /^[-:]+$/.test(c))) continue;
      if (!inTable) {
        inTable = true;
        html.push('<div class="md-table-wrap"><table class="md-table"><thead><tr>');
        cells.forEach((c) => html.push(`<th>${formatInline(c)}</th>`));
        html.push("</tr></thead><tbody>");
      } else {
        html.push("<tr>");
        cells.forEach((c) => html.push(`<td>${formatInline(c)}</td>`));
        html.push("</tr>");
      }
      continue;
    }
    closeTable();

    if (/^[-*•]\s+/.test(line)) {
      if (!inList) {
        inList = true;
        html.push('<ul class="md-list">');
      }
      html.push(`<li>${formatInline(line.replace(/^[-*•]\s+/, ""))}</li>`);
      continue;
    }
    closeList();

    if (/^#{1,3}\s+/.test(line)) {
      const content = line.replace(/^#{1,3}\s+/, "");
      html.push(`<p class="md-heading"><strong>${formatInline(content)}</strong></p>`);
    } else {
      html.push(`<p>${formatInline(line)}</p>`);
    }
  }
  closeList();
  closeTable();
  return html.join("");
}

function extractClarificationOptions(text, explicitOptions) {
  if (Array.isArray(explicitOptions) && explicitOptions.length > 0) {
    return explicitOptions;
  }
  if (!text || !text.includes("1)") || !text.includes("2)")) return [];
  const opts = [];
  const re = /(\d+)\)\s*([^\n]+?)(?=\s+\d+\)|$)/g;
  let m;
  while ((m = re.exec(text)) !== null) {
    opts.push(m[2].trim());
  }
  return opts;
}

export default function ChatMessage({ message, onQuickReply, onRetry, isLastAssistant }) {
  const { role, text, sources, retrievedCount, status, error, originalQuery, clarificationOptions } = message;
  const isUser = role === "user";
  const options = !isUser && status === "done" && isLastAssistant
    ? extractClarificationOptions(text, clarificationOptions)
    : [];

  return (
    <div className={`chat-message ${isUser ? "chat-message-user" : "chat-message-assistant"}`}>
      <div className="chat-message-role">{isUser ? "You" : "StudentBuddy"}</div>

      {status === "waiting-first-token" && <LoadingIndicator label="Retrieving and thinking…" />}

      {status === "error" ? (
        <div className="chat-message-error" role="alert">
          <p>{error || "Something went wrong. Please try again."}</p>
          {onRetry && originalQuery && (
            <button type="button" className="retry-btn" onClick={() => onRetry(originalQuery)}>
              Retry
            </button>
          )}
        </div>
      ) : (
        <div
          className="chat-message-text"
          dangerouslySetInnerHTML={{ __html: renderSafeMarkdown(text) }}
        />
      )}

      {options.length > 0 && onQuickReply && (
        <div className="clarify-options" role="group" aria-label="Clarification options">
          {options.map((opt, idx) => (
            <button
              key={idx}
              type="button"
              className="clarify-option-btn"
              onClick={() => onQuickReply(opt)}
            >
              {opt}
            </button>
          ))}
        </div>
      )}

      {!isUser && typeof retrievedCount === "number" && retrievedCount > 0 && status !== "error" && (
        <p className="retrieval-count">Retrieved {retrievedCount} document(s)</p>
      )}

      {!isUser && status === "done" && <SourceList sources={sources} />}
    </div>
  );
}
