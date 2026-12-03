import { useState } from "react";

export default function ChatInput({ onSubmit, onStop, disabled, isStreaming }) {
  const [value, setValue] = useState("");

  const submit = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSubmit(trimmed);
    setValue("");
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  return (
    <div className="chat-input-wrapper">
      <label htmlFor="chat-input" className="sr-only">
        Ask a question
      </label>
      <textarea
        id="chat-input"
        className="chat-input"
        placeholder="Ask StudentBuddy anything about coursework, regulations, campus…"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        rows={1}
        aria-label="Chat message input"
        disabled={disabled}
      />
      <div className="chat-input-toolbar">
        <span className="chat-input-hint">Enter to send, Shift+Enter for newline</span>
        <div className="chat-input-actions">
          {isStreaming && onStop && (
            <button
              type="button"
              className="stop-button"
              onClick={onStop}
              aria-label="Stop generating"
            >
              Stop
            </button>
          )}
          <button
            type="button"
            className="send-button"
            onClick={submit}
            disabled={disabled || !value.trim()}
            aria-label="Send message"
          >
            Send message
          </button>
        </div>
      </div>
    </div>
  );
}
