import { useQuery } from "@tanstack/react-query";
import { Building2, Mail, ShieldCheck } from "lucide-react";
import { api, getAuth } from "../App";

export default function SettingsPage() {
  const auth = getAuth();
  const audit = useQuery({ queryKey: ["audit"], queryFn: () => api("/audit") });
  return (
    <div className="page">
      <div className="page-title"><div><p>Workspace</p><h1>Settings</h1></div></div>
      <div className="settings-grid"><section className="panel"><div className="setting-icon"><Building2 size={20} /></div><div><p>Organization</p><h2>{auth?.organization_id}</h2><span>Organization-scoped workspace</span></div></section><section className="panel"><div className="setting-icon"><ShieldCheck size={20} /></div><div><p>Account</p><h2>{auth?.user.full_name}</h2><span>{auth?.user.email}</span></div></section><section className="panel"><div className="setting-icon"><Mail size={20} /></div><div><p>Email integration</p><h2>SMTP configuration</h2><span>Configured through server environment variables</span></div></section></div>
      <section className="panel audit-panel"><div className="panel-header"><div><p>Security</p><h2>Recent audit activity</h2></div></div>{audit.isLoading ? <div className="empty-state" role="status">Loading audit activity…</div> : audit.error ? <div className="error-banner" role="alert">{(audit.error as Error).message}</div> : audit.data?.length === 0 ? <div className="empty-state">No audit activity</div> : <div className="activity-list">{audit.data?.map((r: any) => <div className="activity-row" key={r.id}><div className="activity-icon"><ShieldCheck size={16} /></div><div><strong>{r.action}</strong><span>{r.entity_type} · {r.created_at}</span></div></div>)}</div>}</section>
    </div>
  );
}
