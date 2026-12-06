import { Component, useEffect, useState, type ErrorInfo, type ReactNode } from "react";
import { Navigate, NavLink, Outlet, Route, Routes, useNavigate } from "react-router-dom";
import {
  BadgeDollarSign, ChevronRight, CircleDollarSign, ClipboardCheck,
  LayoutDashboard, MailWarning, RefreshCcw, Settings, Users, WalletCards,
  FileText, Scale, LogOut, Menu, X,
} from "lucide-react";
import AuthPage from "./pages/AuthPage";
import HomePage from "./pages/HomePage";
import DashboardPage from "./pages/DashboardPage";
import CustomersPage from "./pages/CustomersPage";
import InvoicesPage from "./pages/InvoicesPage";
import PaymentsPage from "./pages/PaymentsPage";
import CollectionsPage from "./pages/CollectionsPage";
import DisputesPage from "./pages/DisputesPage";
import ReconciliationPage from "./pages/ReconciliationPage";
import AutomationsPage from "./pages/AutomationsPage";
import ReportsPage from "./pages/ReportsPage";
import SettingsPage from "./pages/SettingsPage";

export type AuthState = {
  access_token: string;
  organization_id: string;
  user: { id: string; email: string; full_name: string };
};

const navigation = [
  { path: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { path: "/customers", label: "Customers", icon: Users },
  { path: "/invoices", label: "Invoices", icon: FileText },
  { path: "/payments", label: "Payments", icon: WalletCards },
  { path: "/collections", label: "Collections", icon: MailWarning },
  { path: "/disputes", label: "Disputes", icon: Scale },
  { path: "/reconciliation", label: "Reconciliation", icon: RefreshCcw },
  { path: "/automations", label: "Automations", icon: ClipboardCheck },
  { path: "/reports", label: "Reports", icon: CircleDollarSign },
  { path: "/settings", label: "Settings", icon: Settings },
];

export function getAuth(): AuthState | null {
  const raw = localStorage.getItem("collectiq_auth");
  if (!raw) return null;
  try {
    const auth: unknown = JSON.parse(raw);
    if (
      typeof auth === "object" && auth !== null &&
      "access_token" in auth && typeof auth.access_token === "string" &&
      "organization_id" in auth && typeof auth.organization_id === "string" &&
      "user" in auth && typeof auth.user === "object" && auth.user !== null &&
      "id" in auth.user && typeof auth.user.id === "string" &&
      "email" in auth.user && typeof auth.user.email === "string" &&
      "full_name" in auth.user && typeof auth.user.full_name === "string"
    ) return auth as AuthState;
  } catch {
    localStorage.removeItem("collectiq_auth");
  }
  localStorage.removeItem("collectiq_auth");
  return null;
}

export async function api(path: string, options: RequestInit = {}) {
  const auth = getAuth();
  const headers = new Headers(options.headers);
  if (auth) headers.set("Authorization", `Bearer ${auth.access_token}`);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(`/api${path}`, { ...options, headers });
  const body = response.headers.get("content-type")?.includes("application/json") ? await response.json() : null;
  if (response.status === 401 && auth) {
    localStorage.removeItem("collectiq_auth");
    window.dispatchEvent(new Event("collectiq:session-expired"));
  }
  if (!response.ok) throw new Error(body?.detail || `Request failed (${response.status})`);
  return body;
}

class AppErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("CollectIQ render error", error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="route-error">
          <div className="brand-mark"><BadgeDollarSign size={21} /></div>
          <h1>Something went wrong</h1>
          <p>We couldn't display this page. Try again or return to the homepage.</p>
          <a className="primary-button" href="/">Return home</a>
        </main>
      );
    }
    return this.props.children;
  }
}

function ProtectedLayout({ auth, onLogout }: { auth: AuthState; onLogout: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="app-shell">
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="brand"><div className="brand-mark"><BadgeDollarSign size={21} /></div><span>CollectIQ</span><button className="icon-button close-menu" aria-label="Close navigation" onClick={() => setOpen(false)}><X size={18} /></button></div>
        <nav aria-label="Dashboard navigation">
          {navigation.map(({ path, label, icon: Icon }) => (
            <NavLink key={path} to={path} onClick={() => setOpen(false)} className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
              <Icon size={18} /><span>{label}</span><ChevronRight size={14} className="nav-chevron" />
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="avatar">{auth.user.full_name[0]?.toUpperCase() || "U"}</div>
          <div className="user-meta"><strong>{auth.user.full_name}</strong><span>{auth.user.email}</span></div>
          <button className="icon-button" onClick={onLogout} title="Log out" aria-label="Log out"><LogOut size={17} /></button>
        </div>
      </aside>
      {open && <button className="backdrop" aria-label="Close menu" onClick={() => setOpen(false)} />}
      <main className="main">
        <header className="mobile-header"><button className="icon-button" aria-label="Open navigation" onClick={() => setOpen(true)}><Menu size={20} /></button><strong>CollectIQ</strong></header>
        <Outlet />
      </main>
    </div>
  );
}

function ProtectedRoute({ auth }: { auth: AuthState | null | undefined }) {
  if (auth === undefined) return <div className="route-loading" role="status">Checking your session…</div>;
  return auth ? <Outlet /> : <Navigate to="/login" replace />;
}

function PublicAuthRoute({ auth, mode }: { auth: AuthState | null | undefined; mode: "login" | "signup" }) {
  if (auth === undefined) return <div className="route-loading" role="status">Checking your session…</div>;
  if (auth) return <Navigate to="/dashboard" replace />;
  return <AuthPage mode={mode} />;
}

function NotFoundPage() {
  return (
    <main className="route-error">
      <p className="eyebrow">404 · Page not found</p>
      <h1>This page isn’t here.</h1>
      <p>The address may be outdated, or the page may have moved.</p>
      <NavLink className="primary-button" to="/">Return home</NavLink>
    </main>
  );
}

export default function App() {
  const [auth, setAuth] = useState<AuthState | null | undefined>(() => getAuth() ? undefined : null);
  const navigate = useNavigate();

  useEffect(() => {
    const savedAuth = getAuth();
    if (!savedAuth) {
      setAuth(null);
      return;
    }
    api("/auth/me").then((user) => {
      const verified: AuthState = {
        access_token: savedAuth.access_token,
        organization_id: user.organization_id,
        user: { id: user.id, email: user.email, full_name: user.full_name },
      };
      localStorage.setItem("collectiq_auth", JSON.stringify(verified));
      setAuth(verified);
    }).catch(() => {
      localStorage.removeItem("collectiq_auth");
      setAuth(null);
    });
  }, []);

  useEffect(() => {
    const expireSession = () => {
      setAuth(null);
      navigate("/login", { replace: true });
    };
    window.addEventListener("collectiq:session-expired", expireSession);
    return () => window.removeEventListener("collectiq:session-expired", expireSession);
  }, [navigate]);

  function logout() {
    localStorage.removeItem("collectiq_auth");
    setAuth(null);
    navigate("/login", { replace: true });
  }

  return (
    <AppErrorBoundary>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<PublicAuthRoute auth={auth} mode="login" />} />
        <Route path="/signup" element={<PublicAuthRoute auth={auth} mode="signup" />} />
        <Route path="/forgot-password" element={<AuthPage mode="forgot-password" />} />
        <Route element={<ProtectedRoute auth={auth} />}>
          <Route element={<ProtectedLayout auth={auth as AuthState} onLogout={logout} />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/customers" element={<CustomersPage />} />
            <Route path="/invoices" element={<InvoicesPage />} />
            <Route path="/payments" element={<PaymentsPage />} />
            <Route path="/collections" element={<CollectionsPage />} />
            <Route path="/disputes" element={<DisputesPage />} />
            <Route path="/reconciliation" element={<ReconciliationPage />} />
            <Route path="/automations" element={<AutomationsPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </AppErrorBoundary>
  );
}
