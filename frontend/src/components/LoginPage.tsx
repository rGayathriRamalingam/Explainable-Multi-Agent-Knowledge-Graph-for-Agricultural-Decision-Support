import { useState, FormEvent } from "react";
import { useAuth } from "../context/AuthContext";
import "./LoginPage.css";

type Mode = "login" | "register";
type ContactMethod = "email" | "phone";

export default function LoginPage() {
  const { login, register, loginAsGuest } = useAuth();
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [contactMethod, setContactMethod] = useState<ContactMethod>("email");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    if (mode === "register" && password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }

    if (mode === "register") {
      const emailValue = email?.trim();
      const phoneValue = phone?.trim();

      if (contactMethod === "email" && !emailValue) {
        setError("Please provide your email address");
        return;
      }

      if (contactMethod === "phone" && !phoneValue) {
        setError("Please provide your phone number");
        return;
      }
    }

    setLoading(true);
    try {
      if (mode === "login") {
        await login(username, password);
      } else {
        await register(username, email, password, phone || undefined);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const switchMode = (next: Mode) => {
    setMode(next);
    setError(null);
    setUsername("");
    setEmail("");
    setPhone("");
    setContactMethod("email");
    setPassword("");
    setConfirmPassword("");
  };

  const handleGuestLogin = async () => {
    setLoading(true);
    try {
      await loginAsGuest();
    } catch (err) {
      setError("Failed to continue as guest");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        {/* Brand */}
        <div className="login-brand">
          <span className="login-brand-icon">🌱</span>
          <h1 className="login-brand-name">AGRI-KG-IR</h1>
          <p className="login-brand-sub">
            Multi-Agent Knowledge Graph for Agricultural Decision Support
          </p>
        </div>

        {/* Tabs */}
        <div className="login-tabs">
          <button
            className={`login-tab ${mode === "login" ? "active" : ""}`}
            onClick={() => switchMode("login")}
            type="button"
          >
            Sign In
          </button>
          <button
            className={`login-tab ${mode === "register" ? "active" : ""}`}
            onClick={() => switchMode("register")}
            type="button"
          >
            Create Account
          </button>
        </div>

        {/* Form */}
        <form className="login-form" onSubmit={handleSubmit} noValidate>
          <div className="login-field">
            <label htmlFor="username">Username</label>
            <input
              id="username"
              type="text"
              autoComplete={mode === "login" ? "username" : "username"}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter your username"
              required
              disabled={loading}
            />
          </div>

          {mode === "register" && (
            <div className="login-field">
              <label>Contact Method</label>
              <div className="login-tabs" role="tablist" aria-label="Contact method">
                <button
                  type="button"
                  className={`login-tab ${contactMethod === "email" ? "active" : ""}`}
                  onClick={() => {
                    setContactMethod("email");
                    setPhone("");
                    setError(null);
                  }}
                  disabled={loading}
                >
                  Use Email
                </button>
                <button
                  type="button"
                  className={`login-tab ${contactMethod === "phone" ? "active" : ""}`}
                  onClick={() => {
                    setContactMethod("phone");
                    setEmail("");
                    setError(null);
                  }}
                  disabled={loading}
                >
                  Use Phone
                </button>
              </div>
            </div>
          )}

          {mode === "register" && contactMethod === "email" && (
            <div className="login-field">
              <label htmlFor="email">Email Address</label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                required
                disabled={loading}
              />
            </div>
          )}

          {mode === "register" && contactMethod === "phone" && (
            <div className="login-field">
              <label htmlFor="phone">Phone Number</label>
              <input
                id="phone"
                type="tel"
                autoComplete="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91 98765 43210"
                required
                disabled={loading}
              />
            </div>
          )}

          <div className="login-field">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={
                mode === "register"
                  ? "Min 8 chars, letters + digits"
                  : "Enter your password"
              }
              required
              disabled={loading}
            />
          </div>

          {mode === "register" && (
            <div className="login-field">
              <label htmlFor="confirmPassword">Confirm Password</label>
              <input
                id="confirmPassword"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Repeat your password"
                required
                disabled={loading}
              />
            </div>
          )}

          {error && <div className="login-error">{error}</div>}

          <button
            type="submit"
            className="login-submit"
            disabled={loading}
          >
            {loading
              ? "Please wait…"
              : mode === "login"
              ? "Sign In"
              : "Create Account"}
          </button>
        </form>

        <div className="login-divider">
          <span>or</span>
        </div>

        <button
          type="button"
          className="login-guest"
          onClick={handleGuestLogin}
          disabled={loading}
        >
          Continue as Guest
        </button>

        <p className="login-footer-note">
          Agricultural knowledge graph powered by Neo4j AuraDB
        </p>
      </div>
    </div>
  );
}
