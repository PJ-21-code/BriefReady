import React, { useCallback, useEffect, useRef, useState } from "react";
import { reviewRequestText } from "./api.js";
import PasteScreen, { DEMO_SAMPLE } from "./components/PasteScreen.jsx";
import ReviewScreen from "./components/ReviewScreen.jsx";
import EditScreen from "./components/EditScreen.jsx";
import SendScreen from "./components/SendScreen.jsx";

const STEPS = [
  { id: "paste", label: "1. Paste" },
  { id: "review", label: "2. Review" },
  { id: "edit", label: "3. Edit" },
  { id: "send", label: "4. Send" },
];

export default function App() {
  const [screen, setScreen] = useState("paste");
  const [requestText, setRequestText] = useState("");
  const [mode, setMode] = useState(null);
  const [items, setItems] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [copyFeedback, setCopyFeedback] = useState("");
  const copyTimerRef = useRef(null);
  const nextIdRef = useRef(1);

  const hasResult = mode !== null;

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) {
        clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  async function handleReviewSubmit() {
    setError("");
    setIsLoading(true);
    try {
      const data = await reviewRequestText(requestText);
      setMode(data.mode);
      setItems(Array.isArray(data.items) ? data.items : []);
      setQuestions(
        Array.isArray(data.questions)
          ? data.questions.map((q) => ({ ...q, selectedOption: "", customNote: "" }))
          : []
      );
      setScreen("review");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally {
      setIsLoading(false);
    }
  }

  function handleUpdateItem(id, patch) {
    setItems((prev) =>
      prev.map((item) => (item.id === id ? { ...item, ...patch } : item))
    );
  }

  function handleConfirmByUser(id) {
    setItems((prev) =>
      prev.map((item) =>
        item.id === id
          ? {
              ...item,
              label: "Confirmed by user",
              quote: "",
              start: null,
              end: null,
            }
          : item
      )
    );
  }

  function handleRemoveItem(id) {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }

  function handleAddItem({ category, text }) {
    const id = `user-item-${nextIdRef.current++}`;
    setItems((prev) => [
      ...prev,
      {
        id,
        category,
        label: "Confirmed by user",
        text,
        quote: "",
        start: null,
        end: null,
      },
    ]);
  }

  function handleUpdateQuestion(id, patch) {
    setQuestions((prev) =>
      prev.map((q) => (q.id === id ? { ...q, ...patch } : q))
    );
  }

  function handleRemoveQuestion(id) {
    setQuestions((prev) => prev.filter((q) => q.id !== id));
  }

  function handleAddQuestion(text) {
    const id = `user-q-${nextIdRef.current++}`;
    setQuestions((prev) => [
      ...prev,
      {
        id,
        text,
        options: [],
        priority: 3,
        selectedOption: "",
        customNote: "",
      },
    ]);
  }

  const handleCopyText = useCallback(async (text, kind) => {
    if (copyTimerRef.current) {
      clearTimeout(copyTimerRef.current);
    }

    let copied = false;
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        await navigator.clipboard.writeText(text);
        copied = true;
      }
    } catch {
      copied = false;
    }

    if (!copied) {
      // Fallback for non-HTTPS contexts (e.g. phone testing over local Wi-Fi).
      try {
        const helper = document.createElement("textarea");
        helper.value = text;
        helper.setAttribute("readonly", "");
        helper.style.position = "fixed";
        helper.style.left = "-9999px";
        document.body.appendChild(helper);
        helper.select();
        copied = document.execCommand("copy");
        document.body.removeChild(helper);
      } catch {
        copied = false;
      }
    }

    setCopyFeedback(copied ? kind : "error");
    copyTimerRef.current = setTimeout(() => setCopyFeedback(""), 2500);
  }, []);

  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="app-header">
        <div className="container header-inner">
          <div className="brand">
            <span className="brand-dot" aria-hidden="true" />
            <div>
              <h1>BriefReady</h1>
              <p className="brand-tagline">Turn messy requests into verified briefs</p>
            </div>
          </div>

          <nav aria-label="Workflow steps" className="step-nav">
            {STEPS.map((step) => {
              const disabled = step.id !== "paste" && !hasResult;
              const isActive = screen === step.id;
              return (
                <button
                  key={step.id}
                  type="button"
                  className={`step-tab ${isActive ? "step-tab-active" : ""}`}
                  aria-current={isActive ? "step" : undefined}
                  disabled={disabled}
                  onClick={() => setScreen(step.id)}
                >
                  {step.label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main id="main-content" className="container main-content">
        {screen === "paste" && (
          <PasteScreen
            requestText={requestText}
            onChangeText={(value) => {
              setRequestText(value);
              if (error) setError("");
            }}
            onLoadSample={() => {
              setRequestText(DEMO_SAMPLE);
              setError("");
            }}
            onSubmit={handleReviewSubmit}
            isLoading={isLoading}
            error={error}
          />
        )}

        {screen === "review" && (
          <ReviewScreen
            requestText={requestText}
            mode={mode}
            items={items}
            onGoToEdit={() => setScreen("edit")}
            onBackToPaste={() => setScreen("paste")}
          />
        )}

        {screen === "edit" && (
          <EditScreen
            items={items}
            onUpdateItem={handleUpdateItem}
            onConfirmByUser={handleConfirmByUser}
            onRemoveItem={handleRemoveItem}
            onAddItem={handleAddItem}
            onBackToReview={() => setScreen("review")}
            onGoToSend={() => setScreen("send")}
          />
        )}

        {screen === "send" && (
          <SendScreen
            items={items}
            questions={questions}
            onUpdateQuestion={handleUpdateQuestion}
            onRemoveQuestion={handleRemoveQuestion}
            onAddQuestion={handleAddQuestion}
            onBackToEdit={() => setScreen("edit")}
            onCopyText={handleCopyText}
            copyFeedback={copyFeedback}
          />
        )}
      </main>

      <footer className="app-footer">
        <div className="container footer-inner">
          <span className="muted small">
            BriefReady keeps your pasted text in memory only and never stores requests or quotes.
          </span>
        </div>
      </footer>
    </div>
  );
}
