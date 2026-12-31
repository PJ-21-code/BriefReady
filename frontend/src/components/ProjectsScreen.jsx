import React from "react";

export default function ProjectsScreen({
  projects,
  currentProjectId,
  isLoading,
  error,
  onNew,
  onOpen,
  onDelete,
}) {
  return (
    <section className="screen" aria-labelledby="projects-heading">
      <div className="card">
        <div className="screen-header">
          <div>
            <h2 id="projects-heading">My projects</h2>
            <p className="muted">Open a saved project or start a new request review.</p>
          </div>
          <button type="button" className="btn btn-primary" onClick={onNew}>
            New project
          </button>
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        {isLoading ? (
          <p className="muted">Loading projects...</p>
        ) : projects.length === 0 ? (
          <p className="empty-state">No saved projects yet. Start a review to save one.</p>
        ) : (
          <ul className="item-list">
            {projects.map((proj) => (
              <li
                key={proj.id}
                className={`edit-item-row ${proj.id === currentProjectId ? "item-row-selected" : ""}`}
              >
                <div className="panel-title-row" style={{ marginBottom: 0 }}>
                  <div>
                    <p className="item-text">{proj.title}</p>
                    <p className="muted small">
                      Updated: {new Date(proj.updated_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="header-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-small"
                      onClick={() => onOpen(proj.id)}
                    >
                      Open
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-small btn-danger"
                      onClick={() => onDelete(proj.id)}
                    >
                      Delete
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
