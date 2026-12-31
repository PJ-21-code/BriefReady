const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");

export async function reviewRequestText(text) {
  let response;
  try {
    response = await fetch(`${API_BASE}/api/review`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ text }),
    });
  } catch {
    throw new Error(
      "Could not reach the BriefReady backend. Check that the API server is running and try again."
    );
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    // Non-JSON response handled below.
  }

  if (!response.ok) {
    const message =
      data && typeof data.detail === "string"
        ? data.detail
        : `Request failed (${response.status}). Please try again.`;
    throw new Error(message);
  }

  return data;
}
