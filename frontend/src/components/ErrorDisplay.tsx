interface ErrorDisplayProps {
  error: string;
  requestId?: string;
  onRetry?: () => void;
}

export default function ErrorDisplay({ error, requestId, onRetry }: ErrorDisplayProps) {
  return (
    <div className="error-card" role="alert">
      <div className="error-icon">⚠️</div>
      <div className="error-content">
        <h3>Error</h3>
        <p>{error}</p>
        {requestId && (
          <p className="request-id">Request ID: {requestId}</p>
        )}
        {onRetry && (
          <button onClick={onRetry} className="retry-button">
            Try Again
          </button>
        )}
      </div>
    </div>
  );
}
