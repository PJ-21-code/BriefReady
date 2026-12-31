export const CATEGORIES = [
  "deliverable",
  "feature",
  "constraint",
  "date",
  "responsibility",
];

export const CATEGORY_LABELS = {
  deliverable: "Deliverables",
  feature: "Features",
  constraint: "Constraints",
  date: "Dates & Milestones",
  responsibility: "Responsibilities",
};

export function groupItemsByLabel(items) {
  return {
    confirmed: items.filter((item) => item.label === "Confirmed"),
    confirmedByUser: items.filter((item) => item.label === "Confirmed by user"),
    unclear: items.filter((item) => item.label === "Unclear"),
    missing: items.filter((item) => item.label === "Missing"),
  };
}

export function formatBriefText(items) {
  const { confirmed, confirmedByUser, unclear, missing } = groupItemsByLabel(items);
  const lines = ["PROJECT BRIEF", "=============", ""];

  lines.push("CONFIRMED (QUOTED FROM REQUEST)");
  lines.push("-------------------------------");
  if (confirmed.length === 0) {
    lines.push("- To be confirmed");
  } else {
    for (const cat of CATEGORIES) {
      const catItems = confirmed.filter((item) => item.category === cat);
      if (catItems.length === 0) continue;
      lines.push(`${CATEGORY_LABELS[cat]}:`);
      for (const item of catItems) {
        lines.push(`  - ${item.text}${item.quote ? ` ("${item.quote}")` : ""}`);
      }
    }
  }

  lines.push("");
  lines.push("CONFIRMED BY USER (UNQUOTED)");
  lines.push("----------------------------");
  if (confirmedByUser.length === 0) {
    lines.push("- None");
  } else {
    for (const item of confirmedByUser) {
      lines.push(`- [${CATEGORY_LABELS[item.category] || item.category}] ${item.text}`);
    }
  }

  lines.push("");
  lines.push("DELIVERABLES CHECKLIST");
  lines.push("----------------------");
  const checklistConfirmed = confirmed.filter(
    (item) => item.category === "deliverable" || item.category === "feature"
  );
  if (checklistConfirmed.length === 0) {
    lines.push("[ ] To be confirmed");
  } else {
    for (const item of checklistConfirmed) {
      lines.push(`[x] ${item.text}`);
    }
  }

  lines.push("");
  lines.push("OPEN / TO BE CONFIRMED");
  lines.push("----------------------");
  if (unclear.length === 0 && missing.length === 0) {
    lines.push("- None");
  } else {
    for (const item of unclear) {
      lines.push(`- [Unclear] ${item.text}`);
    }
    for (const item of missing) {
      lines.push(`- [Missing] ${item.text}`);
    }
  }

  return lines.join("\n");
}

export function formatQuestionsText(questions) {
  const active = questions.filter((q) => q.text.trim().length > 0);
  if (active.length === 0) {
    return "No open questions for the client.";
  }

  const lines = [
    "QUESTIONS FOR THE CLIENT",
    "========================",
    "",
    "Thanks for sending your request! To confirm scope, price, and schedule, could you clarify:",
    "",
  ];

  active.forEach((q, idx) => {
    lines.push(`${idx + 1}. ${q.text.trim()}`);
    if (Array.isArray(q.options) && q.options.length > 0) {
      lines.push(`   Options: ${q.options.join(" / ")}`);
    }
    if (q.selectedOption) {
      const note = q.customNote?.trim() ? ` — ${q.customNote.trim()}` : "";
      lines.push(`   Client note: ${q.selectedOption}${note}`);
    } else if (q.customNote?.trim()) {
      lines.push(`   Client note: ${q.customNote.trim()}`);
    }
    lines.push("");
  });

  return lines.join("\n").trimEnd();
}
