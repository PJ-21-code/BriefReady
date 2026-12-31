import React, { useState } from "react";
import { loginUser, registerUser } from "../api.js";

export default function AuthScreen({ onAuthSuccess }) {
  const [mode, setMode] = useState("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    const cleanedUser = username.trim();
    if (cleanedUser.length < 2) {
      setError("Username must be at least 2 characters.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setIsLoading(true);
    try {
      const data =
        mode === "register"
          ? await registerUser(cleanedUser, password)
          : await loginUser(cleanedUser, password);
      onAuthSuccess(data.access_token, data.username);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <section className="screen" aria-labelledby="auth-heading">
      <div className="card" style={{ maxWidth: 460, width: "100%", margin: "1rem auto" }}>
        <h2 id="auth-heading">{mode === "login" ? "Log in" : "Create account"}</h2>
        <div className="notice" role="note">
          Saved requests and project data are stored in your account. Passwords cannot be
          recovered if forgotten.
        </div>

        <form onSubmit={handleSubmit} noValidate>
          <div style={{ marginBottom: "0.8rem" }}>
            <label htmlFor="auth-username" className="field-label">
              Username
            </label>
            <input
              id="auth-username"
              type="text"
              className="input"
              autoComplete="username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              disabled={isLoading}
            />
          </div>

          <div style={{ marginBottom: "0.9rem" }}>
            <label htmlFor="auth-password" className="field-label">
              Password (8+ characters)
            </label>
            <input
              id="auth-password"
              type="password"
              className="input"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              disabled={isLoading}
            />
          </div>

          {error && (
            <div className="alert alert-error" role="alert">
              {error}
            </div>
          )}

          <div className="actions-row">
            <button type="submit" className="btn btn-primary" disabled={isLoading}>
              {isLoading
                ? "Please wait..."
                : mode === "login"
                ? "Log in"
                : "Register"}
            </button>
            <button
              type="button"
              className="btn btn-ghost"
              disabled={isLoading}
              onClick={() => {
                setMode((prev) => (prev === "login" ? "register" : "login"));
                setError("");
              }}
            >
              {mode === "login" ? "Need an account? Register" : "Have an account? Log in"}
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
