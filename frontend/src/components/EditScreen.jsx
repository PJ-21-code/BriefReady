import React, { useMemo, useState } from "react";
import StatusBadge from "./StatusBadge.jsx";
import { CATEGORIES, CATEGORY_LABELS, groupItemsByLabel } from "../utils/format.js";

export default function EditScreen({
  items,
  onUpdateItem,
  onConfirmByUser,
  onRemoveItem,
  onAddItem,
  onBackToReview,
  onGoToSend,
}) {
  const [newCategory, setNewCategory] = useState("deliverable");
  const [newText, setNewText] = useState("");
  const [addError, setAddError] = useState("");

  const grouped = useMemo(() => groupItemsByLabel(items), [items]);
  const quotedChecklist = useMemo(
    () =>
      grouped.confirmed.filter(
        (item) => item.category === "deliverable" || item.category === "feature"
      ),
    [grouped.confirmed]
  );

  function handleAddSubmit(event) {
    event.preventDefault();
    const cleaned = newText.trim();
    if (!cleaned) {
      setAddError("Enter a short description before adding a point.");
      return;
    }
    onAddItem({
      category: newCategory,
      text: cleaned,
    });
    setNewText("");
    setAddError("");
  }

  return (
    <section className="screen" aria-labelledby="edit-heading">
      <div className="screen-header">
        <div>
          <h2 id="edit-heading">Edit brief &amp; deliverables checklist</h2>
          <p className="muted">
            Only quoted <strong>Confirmed</strong> points feed the brief and checklist. Any
            point you confirm by hand is kept separately as{" "}
            <strong>Confirmed by user</strong>.
          </p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary" onClick={onBackToReview}>
            Back to review
          </button>
          <button type="button" className="btn btn-primary" onClick={onGoToSend}>
            Review questions
          </button>
        </div>
      </div>

      <div className="edit-summary-grid">
        <div className="card">
          <h3>Brief summary (quoted Confirmed only)</h3>
          {grouped.confirmed.length === 0 ? (
            <p className="empty-state">To be confirmed</p>
          ) : (
            <div className="brief-groups">
              {CATEGORIES.map((cat) => {
                const catItems = grouped.confirmed.filter((item) => item.category === cat);
                if (catItems.length === 0) return null;
                return (
                  <div key={cat} className="brief-group">
                    <h4>{CATEGORY_LABELS[cat]}</h4>
                    <ul className="plain-list">
                      {catItems.map((item) => (
                        <li key={item.id}>
                          <span>{item.text}</span>
                          {item.quote && (
                            <span className="inline-quote"> (“{item.quote}”)</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="card">
          <h3>Deliverables checklist</h3>
          {quotedChecklist.length === 0 ? (
            <p className="empty-state">To be confirmed</p>
          ) : (
            <ul className="checklist-list">
              {quotedChecklist.map((item) => (
                <li key={item.id}>
                  <span className="check-box" aria-hidden="true">
                    ✓
                  </span>
                  <span>{item.text}</span>
                </li>
              ))}
            </ul>
          )}

          <div className="separate-section">
            <h4>Confirmed by user (separate from quoted points)</h4>
            {grouped.confirmedByUser.length === 0 ? (
              <p className="muted small">None yet.</p>
            ) : (
              <ul className="plain-list">
                {grouped.confirmedByUser.map((item) => (
                  <li key={item.id}>
                    <StatusBadge label="Confirmed by user" />{" "}
                    <span>{item.text}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>

      <div className="card add-card">
        <h3>Add a manual point (Confirmed by user)</h3>
        <form className="add-form" onSubmit={handleAddSubmit}>
          <label className="sr-only" htmlFor="new-point-category">
            Category
          </label>
          <select
            id="new-point-category"
            className="select"
            value={newCategory}
            onChange={(event) => setNewCategory(event.target.value)}
          >
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>

          <label className="sr-only" htmlFor="new-point-text">
            Point description
          </label>
          <input
            id="new-point-text"
            type="text"
            className="input"
            value={newText}
            onChange={(event) => setNewText(event.target.value)}
            placeholder="e.g. Client confirmed launch date is 15 May 2027"
          />

          <button type="submit" className="btn btn-secondary">
            Add point
          </button>
        </form>
        {addError && (
          <p className="error-inline" role="alert">
            {addError}
          </p>
        )}
      </div>

      <div className="card">
        <h3>All points ({items.length})</h3>
        {items.length === 0 ? (
          <p className="empty-state">No points left. Add a manual point above or start a new review.</p>
        ) : (
          <div className="edit-items-list">
            {items.map((item) => (
              <div key={item.id} className="edit-item-row">
                <div className="edit-item-meta">
                  <StatusBadge label={item.label} />
                  <label className="sr-only" htmlFor={`cat-${item.id}`}>
                    Category for {item.text}
                  </label>
                  <select
                    id={`cat-${item.id}`}
                    className="select select-compact"
                    value={item.category}
                    onChange={(event) =>
                      onUpdateItem(item.id, { category: event.target.value })
                    }
                  >
                    {CATEGORIES.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </div>

                <label className="sr-only" htmlFor={`text-${item.id}`}>
                  Description
                </label>
                <input
                  id={`text-${item.id}`}
                  type="text"
                  className="input"
                  value={item.text}
                  onChange={(event) =>
                    onUpdateItem(item.id, { text: event.target.value })
                  }
                />

                {item.quote && (
                  <p className="item-quote">Original quote: “{item.quote}”</p>
                )}

                <div className="edit-item-actions">
                  {(item.label === "Unclear" || item.label === "Missing") && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-small"
                      onClick={() => onConfirmByUser(item.id)}
                    >
                      Mark Confirmed by user
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn btn-ghost btn-small btn-danger"
                    onClick={() => onRemoveItem(item.id)}
                  >
                    Remove
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
