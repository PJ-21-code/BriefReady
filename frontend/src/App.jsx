import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  createProject,
  deleteProject,
  getProject,
  listProjects,
  reviewRequestText,
  updateProject,
} from "./api.js";
import AuthScreen from "./components/AuthScreen.jsx";
import ProjectsScreen from "./components/ProjectsScreen.jsx";
import PasteScreen, { DEMO_SAMPLE } from "./components/PasteScreen.jsx";
import ReviewScreen from "./components/ReviewScreen.jsx";
import EditScreen from "./components/EditScreen.jsx";
import SendScreen from "./components/SendScreen.jsx";
import { formatBriefText } from "./utils/format.js";

const STEPS = [
  { id: "projects", label: "My projects" },
  { id: "paste", label: "1. Paste" },
  { id: "review", label: "2. Review" },
  { id: "edit", label: "3. Edit" },
  { id: "send", label: "4. Send" },
];

const TOKEN_KEY = "briefready_token";
const USER_KEY = "briefready_user";

function deriveTitle(text) {
  const cleaned = text.trim().replace(/\s+/g, " ");
  if (!cleaned) return "Untitled project";
  return cleaned.length > 60 ? `${cleaned.slice(0, 57)}...` : cleaned;
}

function buildProjectPayload(requestText, mode, items, questions, titleOverride) {
  const checklist = items.filter(
    (item) =>
      item.label === "Confirmed" &&
      (item.category === "deliverable" || item.category === "feature")
  );
  return {
    title: titleOverride || deriveTitle(requestText),
    request_text: requestText,
    data: {
      mode,
      items,
      brief: formatBriefText(items),
      checklist,
      questions,
    },
  };
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || "");
  const [username, setUsername] = useState(() => sessionStorage.getItem(USER_KEY) || "");
  const [screen, setScreen] = useState("projects");

  const [projects, setProjects] = useState([]);
  const [projectsLoading, setProjectsLoading] = useState(false);
  const [projectsError, setProjectsError] = useState("");
  const [currentProjectId, setCurrentProjectId] = useState(null);
  const [currentProjectTitle, setCurrentProjectTitle] = useState("");
  const [saveStatus, setSaveStatus] = useState("");

  const [requestText, setRequestText] = useState("");
  const [mode, setMode] = useState(null);
  const [items, setItems] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [copyFeedback, setCopyFeedback] = useState("");
  const copyTimerRef = useRef(null);
  const saveTimerRef = useRef(null);
  const nextIdRef = useRef(1);

  const hasResult = mode !== null;

  const handleLogout = useCallback(() => {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(USER_KEY);
    setToken("");
    setUsername("");
    setProjects([]);
    setCurrentProjectId(null);
    setCurrentProjectTitle("");
    setRequestText("");
    setMode(null);
    setItems([]);
    setQuestions([]);
    setError("");
    setProjectsError("");
    setSaveStatus("");
    setScreen("projects");
  }, []);

  const refreshProjects = useCallback(
    async (activeToken) => {
      if (!activeToken) return;
      setProjectsLoading(true);
      setProjectsError("");
      try {
        const list = await listProjects(activeToken);
        setProjects(Array.isArray(list) ? list : []);
      } catch (err) {
        if (err && err.status === 401) {
          handleLogout();
          return;
        }
        setProjectsError(err instanceof Error ? err.message : "Could not load projects.");
      } finally {
        setProjectsLoading(false);
      }
    },
    [handleLogout]
  );

  useEffect(() => {
    if (token) {
      refreshProjects(token);
    }
  }, [token, refreshProjects]);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) clearTimeout(copyTimerRef.current);
      if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
    };
  }, []);

  function flashSaveStatus(msg) {
    if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
    setSaveStatus(msg);
    saveTimerRef.current = setTimeout(() => setSaveStatus(""), 2500);
  }

  function handleAuthSuccess(newToken, newUsername) {
    sessionStorage.setItem(TOKEN_KEY, newToken);
    sessionStorage.setItem(USER_KEY, newUsername);
    setToken(newToken);
    setUsername(newUsername);
    setScreen("projects");
  }

  async function saveCurrentProject(overrides = {}) {
    if (!token) return;
    const text = overrides.requestText ?? requestText;
    const nextMode = overrides.mode ?? mode;
    const nextItems = overrides.items ?? items;
    const nextQuestions = overrides.questions ?? questions;
    const nextTitle = overrides.title ?? currentProjectTitle;
    const payload = buildProjectPayload(text, nextMode, nextItems, nextQuestions, nextTitle);

    try {
      let saved;
      if (currentProjectId) {
        saved = await updateProject(token, currentProjectId, payload);
      } else {
        saved = await createProject(token, payload);
      }
      setCurrentProjectId(saved.id);
      setCurrentProjectTitle(saved.title);
      await refreshProjects(token);
      flashSaveStatus("Saved");
    } catch (err) {
      if (err && err.status === 401) {
        handleLogout();
        return;
      }
      flashSaveStatus("Save failed");
    }
  }

  async function handleReviewSubmit() {
    setError("");
    setIsLoading(true);
    try {
      const data = await reviewRequestText(requestText);
      const nextItems = Array.isArray(data.items) ? data.items : [];
      const nextQuestions = Array.isArray(data.questions)
        ? data.questions.map((q) => ({ ...q, selectedOption: "", customNote: "" }))
        : [];
      setMode(data.mode);
      setItems(nextItems);
      setQuestions(nextQuestions);
      setScreen("review");
      await saveCurrentProject({
        requestText,
        mode: data.mode,
        items: nextItems,
        questions: nextQuestions,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally {
      setIsLoading(false);
    }
  }

  function handleNewProject() {
    setCurrentProjectId(null);
    setCurrentProjectTitle("");
    setRequestText("");
    setMode(null);
    setItems([]);
    setQuestions([]);
    setError("");
    setSaveStatus("");
    setScreen("paste");
  }

  async function handleOpenProject(projectId) {
    setProjectsError("");
    try {
      const proj = await getProject(token, projectId);
      const projData = proj.data || {};
      setCurrentProjectId(proj.id);
      setCurrentProjectTitle(proj.title);
      setRequestText(proj.request_text || "");
      setMode(projData.mode || null);
      setItems(Array.isArray(projData.items) ? projData.items : []);
      setQuestions(Array.isArray(projData.questions) ? projData.questions : []);
      setError("");
      setScreen(projData.mode ? "review" : "paste");
    } catch (err) {
      if (err && err.status === 401) {
        handleLogout();
        return;
      }
      setProjectsError(err instanceof Error ? err.message : "Could not open project.");
    }
  }

  async function handleDeleteProject(projectId) {
    setProjectsError("");
    try {
      await deleteProject(token, projectId);
      if (currentProjectId === projectId) {
        setCurrentProjectId(null);
        setCurrentProjectTitle("");
      }
      await refreshProjects(token);
    } catch (err) {
      if (err && err.status === 401) {
        handleLogout();
        return;
      }
      setProjectsError(err instanceof Error ? err.message : "Could not delete project.");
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

          {token && (
            <nav aria-label="Workflow steps" className="step-nav">
              {STEPS.map((step) => {
                const disabled =
                  step.id !== "projects" && step.id !== "paste" && !hasResult;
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
              {hasResult && (
                <button
                  type="button"
                  className="step-tab"
                  onClick={() => saveCurrentProject()}
                >
                  {saveStatus || "Save"}
                </button>
              )}
              <button
                type="button"
                className="step-tab"
                onClick={handleLogout}
                title={`Log out ${username}`}
              >
                Log out ({username})
              </button>
            </nav>
          )}
        </div>
      </header>

      <main id="main-content" className="container main-content">
        {!token ? (
          <AuthScreen onAuthSuccess={handleAuthSuccess} />
        ) : (
          <>
            {screen === "projects" && (
              <ProjectsScreen
                projects={projects}
                currentProjectId={currentProjectId}
                isLoading={projectsLoading}
                error={projectsError}
                onNew={handleNewProject}
                onOpen={handleOpenProject}
                onDelete={handleDeleteProject}
              />
            )}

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
          </>
        )}
      </main>

      <footer className="app-footer">
        <div className="container footer-inner">
          <span className="muted small">
            Saved projects are linked to your account. Passwords cannot be recovered.
          </span>
        </div>
      </footer>
    </div>
  );
}
