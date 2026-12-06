import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BadgeDollarSign, Eye, EyeOff } from "lucide-react";

type AuthMode = "login" | "signup" | "forgot-password";

export default function AuthPage({ mode }: { mode: AuthMode }) {
  const [show, setShow] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);
    const form = new FormData(event.currentTarget);
    const isSignup = mode === "signup";
    const body = isSignup
      ? {
          full_name: form.get("full_name"),
          email: form.get("email"),
          password: form.get("password"),
          organization_name: form.get("organization_name"),
        }
      : { email: form.get("email"), password: form.get("password") };

    try {
      const response = await fetch(`/api/auth/${isSignup ? "register" : "login"}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await response.json();
      if (!response.ok) {
        const detail = Array.isArray(data.detail)
          ? data.detail.map((item: { msg?: string }) => item.msg).filter(Boolean).join(". ")
          : typeof data.detail === "string" ? data.detail : "Authentication failed";
        throw new Error(detail);
      }
      localStorage.setItem("collectiq_auth", JSON.stringify(data));
      window.location.assign("/dashboard");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Authentication failed");
      setLoading(false);
    }
  }

  if (mode === "forgot-password") {
    return (
      <div className="auth-page">
        <Link className="auth-brand" to="/"><span className="brand-mark"><BadgeDollarSign size={24} /></span><strong>CollectIQ</strong></Link>
        <section className="auth-card">
          <div className="auth-heading"><p>Account access</p><h1>Password recovery</h1></div>
          <p className="recovery-notice">Password reset is not enabled for this workspace. Please contact your workspace administrator for help accessing your account.</p>
          <Link className="primary-button full auth-link-button" to="/login">Return to login</Link>
        </section>
      </div>
    );
  }

  const isSignup = mode === "signup";
  return (
    <div className="auth-page">
      <Link className="auth-brand" to="/"><span className="brand-mark"><BadgeDollarSign size={24} /></span><strong>CollectIQ</strong></Link>
      <form className="auth-card" onSubmit={submit}>
        <div className="auth-heading"><p>Accounts receivable automation</p><h1>{isSignup ? "Create your workspace" : "Welcome back"}</h1></div>
        {error && <div className="error-banner" role="alert">{error}</div>}
        {isSignup && <label>Full name<input name="full_name" autoComplete="name" required minLength={2} /></label>}
        {isSignup && <label>Organization name<input name="organization_name" autoComplete="organization" required minLength={2} /></label>}
        <label>Work email<input name="email" type="email" autoComplete="email" required /></label>
        <label>Password<div className="password-field"><input name="password" aria-label="Password" type={show ? "text" : "password"} autoComplete={isSignup ? "new-password" : "current-password"} required minLength={8} /><button type="button" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"}>{show ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></label>
        {!isSignup && <Link className="forgot-link" to="/forgot-password">Forgot password?</Link>}
        <button className="primary-button full" disabled={loading}>{loading ? "Please wait…" : isSignup ? "Create account" : "Sign in"}</button>
        <p className="auth-switch">
          {isSignup ? "Already have an account? " : "New to CollectIQ? "}
          <Link to={isSignup ? "/login" : "/signup"}>{isSignup ? "Sign in" : "Create account"}</Link>
        </p>
      </form>
    </div>
  );
}
