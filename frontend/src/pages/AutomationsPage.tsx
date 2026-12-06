import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Play, RefreshCcw } from "lucide-react";
import { api } from "../App";

export default function AutomationsPage() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const rules = useQuery({ queryKey: ["automation-rules"], queryFn: () => api("/automations/rules") });
  const runs = useQuery({ queryKey: ["automation-runs"], queryFn: () => api("/automations/runs") });
  const create = useMutation({ mutationFn: (body: any) => api("/automations/rules", { method: "POST", body: JSON.stringify(body) }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["automation-rules"] }); qc.invalidateQueries({ queryKey: ["automation-runs"] }); setOpen(false); }, onError: (err) => setError((err as Error).message) });
  const execute = useMutation({ mutationFn: () => api("/automations/runs", { method: "POST" }), onSuccess: () => qc.invalidateQueries({ queryKey: ["automation-runs"] }), onError: (err) => setError((err as Error).message) });
  function submit(e: React.FormEvent<HTMLFormElement>) { e.preventDefault(); const f = new FormData(e.currentTarget); create.mutate({ name: f.get("name"), trigger_type: f.get("trigger_type"), offset_days: Number(f.get("offset_days")), active: true }); }
  return (
    <div className="page">
      <div className="page-title"><div><p>Workflow engine</p><h1>Automations</h1></div><div className="button-row"><button className="secondary-button" disabled={execute.isPending} onClick={() => execute.mutate()}><Play size={16} />{execute.isPending ? "Running…" : "Run now"}</button><button className="primary-button" onClick={() => { setError(""); setOpen(true); }}><Plus size={17} />New rule</button></div></div>
      {error && <div className="error-banner">{error}</div>}
      <div className="dashboard-grid"><section className="panel"><div className="panel-header"><h2>Active rules</h2></div>{rules.isLoading ? <div className="empty-state" role="status">Loading rules…</div> : rules.error ? <div className="error-banner" role="alert">{(rules.error as Error).message}</div> : rules.data?.length === 0 ? <div className="empty-state"><RefreshCcw size={28} /><p>No automation rules</p></div> : <div className="list">{rules.data?.map((r: any) => <div className="list-row" key={r.id}><div><strong>{r.name}</strong><span>{r.trigger_type === "before_due" ? `${r.offset_days} days before due date` : `${r.offset_days} days after due date`}</span></div><span className="status sent">{r.active ? "Active" : "Inactive"}</span></div>)}</div>}</section><section className="panel"><div className="panel-header"><h2>Execution history</h2></div>{runs.isLoading ? <div className="empty-state" role="status">Loading runs…</div> : runs.error ? <div className="error-banner" role="alert">{(runs.error as Error).message}</div> : runs.data?.length === 0 ? <div className="empty-state">No executions recorded</div> : <div className="activity-list">{runs.data?.map((r: any) => <div className="activity-row" key={r.id}><div><strong>{r.status}</strong><span>{r.created_at}</span></div><span className={`status ${r.status.toLowerCase()}`}>{r.status}</span></div>)}</div>}</section></div>
      {open && <div className="modal-backdrop"><form className="modal" onSubmit={submit}><div className="modal-header"><h2>Create automation rule</h2><button type="button" className="icon-button" onClick={() => setOpen(false)}>×</button></div>{error && <div className="error-banner">{error}</div>}<label>Rule name<input name="name" required /></label><div className="form-grid"><label>Trigger<select name="trigger_type"><option value="before_due">Before due date</option><option value="after_due">After due date</option></select></label><label>Offset days<input name="offset_days" type="number" min="0" defaultValue="7" required /></label></div><div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setOpen(false)}>Cancel</button><button className="primary-button" disabled={create.isPending}>{create.isPending ? "Creating…" : "Create rule"}</button></div></form></div>}
    </div>
  );
}
