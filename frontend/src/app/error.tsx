"use client";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <div className="notice">
      <h2>We couldn’t open this page.</h2>
      <button className="primary" onClick={reset}>
        Try again
      </button>
    </div>
  );
}
