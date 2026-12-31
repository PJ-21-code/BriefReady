import React from "react";

export const DEMO_SAMPLE =
  "Build a modern website quickly for our bakery. We need a menu page and a contact form. I'll send the photos.";

const MIN_LEN = 10;
const MAX_LEN = 5000;

export default function PasteScreen({
  requestText,
  onChangeText,
  onLoadSample,
  onSubmit,
  isLoading,
  error,
}) {
  const charCount = requestText.length;
  const trimmedLen = requestText.trim().length;
  const isTooShort = charCount > 0 && trimmedLen < MIN_LEN;
  const isTooLong = charCount > MAX_LEN;
  const canSubmit = trimmedLen >= MIN_LEN && !isTooLong && !isLoading;

  function handleFormSubmit(event) {
    event.preventDefault();
    if (canSubmit) {
      onSubmit();
    }
  }

  return (
    <section className="screen" aria-labelledby="paste-heading">
      <div className="card">
        <div className="screen-header">
          <div>
            <h2 id="paste-heading">Paste a client request</h2>
            <p className="muted">
              Paste one email or chat message. BriefReady verifies every quote against the
              original text and flags vague words or missing details.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onLoadSample}
            disabled={isLoading}
          >
            Load bakery sample
          </button>
        </div>

        <div className="notice" role="note">
          <strong>Privacy notice:</strong> Your text is sent to an AI service. Remove names,
          phone numbers and passwords.
        </div>

        <form onSubmit={handleFormSubmit} noValidate>
          <label htmlFor="request-input" className="field-label">
            Project request text
          </label>
          <textarea
            id="request-input"
            className="textarea"
            rows={8}
            value={requestText}
            onChange={(event) => onChangeText(event.target.value)}
            placeholder="Paste the client's message here (10–5000 characters)..."
            aria-describedby="char-counter request-help"
            disabled={isLoading}
          />

          <div className="field-footer">
            <span id="request-help" className="muted small">
              {isTooShort && `Enter at least ${MIN_LEN} non-whitespace characters.`}
              {isTooLong && `Please shorten to ${MAX_LEN} characters or fewer.`}
              {!isTooShort && !isTooLong && "Session stays in browser memory only."}
            </span>
            <span
              id="char-counter"
              className={`char-count ${isTooLong ? "char-count-error" : ""}`}
            >
              {charCount} / {MAX_LEN}
            </span>
          </div>

          {error && (
            <div className="alert alert-error" role="alert">
              {error}
            </div>
          )}

          <div className="actions-row">
            <button type="submit" className="btn btn-primary" disabled={!canSubmit}>
              {isLoading ? (
                <>
                  <span className="spinner" aria-hidden="true" />
                  Reviewing request...
                </>
              ) : (
                "Review request"
              )}
            </button>
            {requestText.length > 0 && (
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => onChangeText("")}
                disabled={isLoading}
              >
                Clear
              </button>
            )}
          </div>
        </form>
      </div>
    </section>
  );
}
