import React, { useMemo, useState } from "react";
import { formatBriefText, formatQuestionsText } from "../utils/format.js";

const TOP_COUNT = 5;

export default function SendScreen({
  items,
  questions,
  onUpdateQuestion,
  onRemoveQuestion,
  onAddQuestion,
  onBackToEdit,
  onCopyText,
  copyFeedback,
}) {
  const [showAll, setShowAll] = useState(false);
  const [newQuestion, setNewQuestion] = useState("");

  const visibleQuestions = useMemo(
    () => (showAll ? questions : questions.slice(0, TOP_COUNT)),
    [questions, showAll]
  );
  const hiddenCount = Math.max(0, questions.length - TOP_COUNT);

  const briefPreview = useMemo(() => formatBriefText(items), [items]);
  const questionsPreview = useMemo(() => formatQuestionsText(questions), [questions]);

  function handleAdd(event) {
    event.preventDefault();
    const cleaned = newQuestion.trim();
    if (!cleaned) return;
    onAddQuestion(cleaned);
    setNewQuestion("");
    setShowAll(true);
  }

  return (
    <section className="screen" aria-labelledby="send-heading">
      <div className="screen-header">
        <div>
          <h2 id="send-heading">Send questions &amp; copy brief</h2>
          <p className="muted">
            Questions are ordered by impact on price and deadline. The top 5 appear first.
          </p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary" onClick={onBackToEdit}>
            Back to edit
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => onCopyText(briefPreview, "brief")}
          >
            {copyFeedback === "brief" ? "Brief copied!" : "Copy brief"}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onCopyText(questionsPreview, "questions")}
          >
            {copyFeedback === "questions" ? "Questions copied!" : "Copy questions"}
          </button>
        </div>
      </div>

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {copyFeedback === "brief" && "Brief copied to clipboard."}
        {copyFeedback === "questions" && "Questions copied to clipboard."}
        {copyFeedback === "error" && "Could not copy automatically."}
      </div>

      {copyFeedback === "error" && (
        <div className="alert alert-error" role="alert">
          Clipboard access failed. Select and copy the text from the preview boxes below.
        </div>
      )}

      <div className="card">
        <div className="panel-title-row">
          <h3>Questions for the client ({questions.length})</h3>
          {hiddenCount > 0 && (
            <button
              type="button"
              className="btn btn-ghost btn-small"
              aria-expanded={showAll}
              onClick={() => setShowAll((prev) => !prev)}
            >
              {showAll ? "Show top 5 only" : `Show ${hiddenCount} more`}
            </button>
          )}
        </div>

        {questions.length === 0 ? (
          <p className="empty-state">No open questions left.</p>
        ) : (
          <ol className="questions-list">
            {visibleQuestions.map((q, index) => (
              <li key={q.id} className="question-card">
                <div className="question-header">
                  <span className="priority-pill">Priority {q.priority}</span>
                  <span className="muted small">Question {index + 1}</span>
                  <button
                    type="button"
                    className="btn btn-ghost btn-small btn-danger ml-auto"
                    onClick={() => onRemoveQuestion(q.id)}
                  >
                    Remove
                  </button>
                </div>

                <label className="sr-only" htmlFor={`q-text-${q.id}`}>
                  Question {index + 1} text
                </label>
                <input
                  id={`q-text-${q.id}`}
                  type="text"
                  className="input"
                  value={q.text}
                  onChange={(event) =>
                    onUpdateQuestion(q.id, { text: event.target.value })
                  }
                />

                {Array.isArray(q.options) && q.options.length > 0 && (
                  <fieldset className="options-fieldset">
                    <legend className="muted small">Quick answer options</legend>
                    <div className="options-row">
                      {q.options.map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          className={`chip ${q.selectedOption === opt ? "chip-active" : ""}`}
                          aria-pressed={q.selectedOption === opt}
                          onClick={() =>
                            onUpdateQuestion(q.id, {
                              selectedOption: q.selectedOption === opt ? "" : opt,
                            })
                          }
                        >
                          {opt}
                        </button>
                      ))}
                    </div>
                  </fieldset>
                )}

                {(!q.options || q.options.length === 0 || q.selectedOption === "Other") && (
                  <input
                    type="text"
                    className="input input-note"
                    value={q.customNote || ""}
                    onChange={(event) =>
                      onUpdateQuestion(q.id, { customNote: event.target.value })
                    }
                    placeholder={
                      q.selectedOption === "Other"
                        ? "Specify your 'Other' answer or note..."
                        : "Optional client answer or note..."
                    }
                  />
                )}
              </li>
            ))}
          </ol>
        )}

        <form className="add-form add-question-form" onSubmit={handleAdd}>
          <label className="sr-only" htmlFor="new-question-input">
            Add a question
          </label>
          <input
            id="new-question-input"
            type="text"
            className="input"
            value={newQuestion}
            onChange={(event) => setNewQuestion(event.target.value)}
            placeholder="Add a custom question for the client..."
          />
          <button type="submit" className="btn btn-secondary">
            Add question
          </button>
        </form>
      </div>

      <div className="preview-grid">
        <div className="card">
          <div className="panel-title-row">
            <h3>Brief preview</h3>
            <button
              type="button"
              className="btn btn-ghost btn-small"
              onClick={() => onCopyText(briefPreview, "brief")}
            >
              {copyFeedback === "brief" ? "Copied!" : "Copy brief"}
            </button>
          </div>
          <pre className="preview-box">{briefPreview}</pre>
        </div>
        <div className="card">
          <div className="panel-title-row">
            <h3>Questions preview</h3>
            <button
              type="button"
              className="btn btn-ghost btn-small"
              onClick={() => onCopyText(questionsPreview, "questions")}
            >
              {copyFeedback === "questions" ? "Copied!" : "Copy questions"}
            </button>
          </div>
          <pre className="preview-box">{questionsPreview}</pre>
        </div>
      </div>
    </section>
  );
}
