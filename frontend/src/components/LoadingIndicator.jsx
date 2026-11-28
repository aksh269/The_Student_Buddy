export default function LoadingIndicator({ label = "Thinking…" }) {
  return (
    <div className="loading-indicator" role="status" aria-live="polite">
      <span className="loading-dot" />
      <span className="loading-dot" />
      <span className="loading-dot" />
      <span className="loading-label">{label}</span>
    </div>
  );
}