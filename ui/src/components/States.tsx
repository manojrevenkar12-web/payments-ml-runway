export function Loading() {
  return (
    <div className="state" role="status" aria-label="Loading results">
      {[72, 54, 64].map((w) => (
        <div key={w} className="skeleton" style={{ width: `${w}%` }} />
      ))}
    </div>
  );
}

export function Failed({ message }: { message: string }) {
  return (
    <div className="state" role="alert">
      <strong>The results could not be loaded.</strong>
      <span>{message}</span>
    </div>
  );
}

export function Empty({ what, fix }: { what: string; fix: string }) {
  return (
    <div className="state">
      <strong>{what}</strong>
      <span>
        <code>{fix}</code>
      </span>
    </div>
  );
}
