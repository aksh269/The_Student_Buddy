import SourceList from "./SourceList.jsx";
import LoadingIndicator from "./LoadingIndicator.jsx";

export default function ChatMessage({ message }) {
  const { role, text, sources, retrievedCount, status, error } = message;
  const isUser = role === "user";

  return (
    <div
      className={`chat-message ${isUser ? "chat-message-user" : "chat-message-assistant"}`}
    >
      <div className="chat-message-role">{isUser ? "You" : "StudentBuddy"}</div>

      {status === "waiting-first-token" && <LoadingIndicator label="Retrieving and thinking…" />}

      {status === "error" ? (
        <div className="chat-message-error" role="alert">
          {error || "Something went wrong. Please try again."}
        </div>
      ) : (
        <div className="chat-message-text">{text}</div>
      )}

      {!isUser && typeof retrievedCount === "number" && status !== "error" && (
        <p className="retrieval-count">Retrieved {retrievedCount} document(s)</p>
      )}

      {!isUser && status === "done" && <SourceList sources={sources} />}
    </div>
  );
}