import React, { useEffect, useMemo, useRef, useState } from "react";
import StatusBadge from "./StatusBadge.jsx";
import { groupItemsByLabel } from "../utils/format.js";

const FILTERS = ["All", "Confirmed", "Unclear", "Missing", "Confirmed by user"];

export default function ReviewScreen({
  requestText,
  mode,
  items,
  onGoToEdit,
  onBackToPaste,
}) {
  const [filter, setFilter] = useState("All");
  const [selectedId, setSelectedId] = useState(null);
  const highlightRef = useRef(null);

  const counts = useMemo(() => {
    const grouped = groupItemsByLabel(items);
    return {
      All: items.length,
      Confirmed: grouped.confirmed.length,
      Unclear: grouped.unclear.length,
      Missing: grouped.missing.length,
      "Confirmed by user": grouped.confirmedByUser.length,
    };
  }, [items]);

  const filteredItems = useMemo(() => {
    if (filter === "All") return items;
    return items.filter((item) => item.label === filter);
  }, [items, filter]);

  const selectedItem = useMemo(
    () => items.find((item) => item.id === selectedId) || null,
    [items, selectedId]
  );

  useEffect(() => {
    if (highlightRef.current) {
      highlightRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [selectedId]);

  function renderHighlightedRequest() {
    if (
      selectedItem &&
      typeof selectedItem.start === "number" &&
      typeof selectedItem.end === "number" &&
      selectedItem.start >= 0 &&
      selectedItem.end <= requestText.length &&
      selectedItem.start < selectedItem.end
    ) {
      const before = requestText.slice(0, selectedItem.start);
      const quote = requestText.slice(selectedItem.start, selectedItem.end);
      const after = requestText.slice(selectedItem.end);
      const markClass =
        selectedItem.label === "Confirmed"
          ? "quote-mark quote-mark-confirmed"
          : "quote-mark quote-mark-unclear";

      return (
        <div className="source-text">
          <span>{before}</span>
          <mark ref={highlightRef} className={markClass}>
            {quote}
          </mark>
          <span>{after}</span>
        </div>
      );
    }

    return <div className="source-text">{requestText}</div>;
  }

  return (
    <section className="screen" aria-labelledby="review-heading">
      {mode === "rules" && (
        <div className="alert alert-warning" role="status">
          <strong>AI extraction was unavailable.</strong> Showing rules-only review (vague
          terms and missing checklist items only).
        </div>
      )}

      <div className="screen-header">
        <div>
          <h2 id="review-heading">Review extracted points</h2>
          <p className="muted">
            Click any quoted point to highlight its exact words in the original request.
          </p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary" onClick={onBackToPaste}>
            New request
          </button>
          <button type="button" className="btn btn-primary" onClick={onGoToEdit}>
            Edit brief &amp; checklist
          </button>
        </div>
      </div>

      <div className="filter-bar" role="group" aria-label="Filter points by label">
        {FILTERS.map((label) => (
          <button
            key={label}
            type="button"
            className={`chip ${filter === label ? "chip-active" : ""}`}
            aria-pressed={filter === label}
            onClick={() => setFilter(label)}
          >
            {label} ({counts[label]})
          </button>
        ))}
      </div>

      <div className="review-grid">
        <div className="card review-source-card">
          <div className="panel-title-row">
            <h3>Original request</h3>
            <span className="muted small">
              Mode: <strong>{mode === "ai" ? "AI + rules" : "Rules only"}</strong>
            </span>
          </div>
          {requestText ? (
            renderHighlightedRequest()
          ) : (
            <p className="empty-state">No request text loaded yet.</p>
          )}
          {selectedItem && selectedItem.quote ? (
            <p className="muted small highlight-meta">
              Highlighting {selectedItem.label} quote at characters {selectedItem.start}–
              {selectedItem.end}.
            </p>
          ) : (
            <p className="muted small highlight-meta">
              Select a Confirmed or Unclear item to highlight its quote.
            </p>
          )}
        </div>

        <div className="card review-items-card">
          <h3>Points ({filteredItems.length})</h3>
          {filteredItems.length === 0 ? (
            <p className="empty-state">No points match the selected filter.</p>
          ) : (
            <ul className="item-list">
              {filteredItems.map((item) => {
                const hasQuote =
                  typeof item.start === "number" &&
                  typeof item.end === "number" &&
                  item.quote.length > 0;
                const isSelected = selectedId === item.id;

                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      className={`item-row ${isSelected ? "item-row-selected" : ""}`}
                      onClick={() =>
                        setSelectedId(hasQuote && !isSelected ? item.id : null)
                      }
                      aria-pressed={isSelected}
                    >
                      <div className="item-row-top">
                        <StatusBadge label={item.label} />
                        <span className="category-pill">{item.category}</span>
                      </div>
                      <p className="item-text">{item.text}</p>
                      {hasQuote ? (
                        <p className="item-quote">“{item.quote}”</p>
                      ) : (
                        <p className="item-quote muted">
                          {item.label === "Confirmed by user"
                            ? "Added or confirmed manually (no quote)."
                            : "No quote in request — To be confirmed."}
                        </p>
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
