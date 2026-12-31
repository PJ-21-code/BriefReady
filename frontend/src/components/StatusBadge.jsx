import React from "react";

const BADGE_META = {
  Confirmed: { icon: "✓", className: "badge badge-confirmed" },
  "Confirmed by user": { icon: "✎", className: "badge badge-user-confirmed" },
  Unclear: { icon: "?", className: "badge badge-unclear" },
  Missing: { icon: "!", className: "badge badge-missing" },
};

export default function StatusBadge({ label }) {
  const meta = BADGE_META[label] || { icon: "•", className: "badge" };
  return (
    <span className={meta.className}>
      <span className="badge-icon" aria-hidden="true">
        {meta.icon}
      </span>
      <span>{label}</span>
    </span>
  );
}
