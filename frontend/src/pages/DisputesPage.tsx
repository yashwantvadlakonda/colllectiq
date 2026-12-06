import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Scale } from "lucide-react";
import { api } from "../App";

export default function DisputesPage() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const disputes = useQuery({ queryKey: ["disputes"], queryFn: () => api("/disputes") });
  const invoices = useQuery({ queryKey: ["dispute-invoices"], queryFn: () => api("/invoices") });
  const create = useMutation({ mutationFn: (body: any) => api("/disputes", { method: "POST", body: JSON.stringify(body) }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["disputes"] }); qc.invalidateQueries({ queryKey: ["dispute-invoices"] }); setOpen(false); }, onError: (err) => setError((err as Error).message) });
  async function updateStatus(id: string, status: string) { setError(""); try { await api(`/disputes/${id}/status?status=${encodeURIComponent(status)}`, { method: "PUT" }); qc.invalidateQueries({ queryKey: ["disputes"] }); } catch (reason) { setError((reason as Error).message); } }
  function submit(e: React.FormEvent<HTMLFormElement>) { e.preventDefault(); const f = new FormData(e.currentTarget); create.mutate({ invoice_id: f.get("invoice_id"), reason: f.get("reason"), assigned_to: f.get("assigned_to") || null }); }
  return (
    <div className="page">
      <div className="page-title"><div><p>Case management</p><h1>Disputes</h1></div><button className="primary-button" onClick={() => { setError(""); setOpen(true); }}><Plus size={17} />Create dispute</button></div>
      {error && !open && <div className="error-banner" role="alert">{error}</div>}
      {disputes.error && <div className="error-banner" role="alert">{(disputes.error as Error).message}</div>}
      <section className="table-panel">{disputes.isLoading ? <div className="empty-state" role="status">Loading disputes…</div> : disputes.error ? <div className="empty-state">Dispute data could not be loaded.</div> : disputes.data?.length === 0 ? <div className="empty-state"><Scale size={28} /><p>No disputes</p><span>Invoice disputes will appear here.</span></div> : <div className="table-wrap"><table><thead><tr><th>Invoice</th><th>Reason</th><th>Status</th><th>Created</th><th>Action</th></tr></thead><tbody>{disputes.data?.map((d: any) => <tr key={d.id}><td>{d.invoice_id}</td><td>{d.reason}</td><td><span className={`status ${d.status.toLowerCase().replace(" ", "-")}`}>{d.status}</span></td><td>{d.created_at.slice(0,10)}</td><td><select className="inline-select" value={d.status} onChange={e => updateStatus(d.id, e.target.value)}><option>Open</option><option>Under Review</option><option>Resolved</option><option>Rejected</option></select></td></tr>)}</tbody></table></div>}</section>
      {open && <div className="modal-backdrop"><form className="modal" onSubmit={submit}><div className="modal-header"><h2>Create dispute</h2><button type="button" className="icon-button" onClick={() => setOpen(false)}>×</button></div>{error && <div className="error-banner" role="alert">{error}</div>}{invoices.error && <div className="error-banner" role="alert">{(invoices.error as Error).message}</div>}<label>Invoice<select name="invoice_id" required disabled={invoices.isLoading || Boolean(invoices.error)}><option value="">Select invoice</option>{invoices.data?.map((i: any) => <option value={i.id} key={i.id}>{i.invoice_number} — {i.customer_name}</option>)}</select></label>{invoices.isLoading && <p role="status">Loading invoices…</p>}<label>Reason<textarea name="reason" required /></label><label>Assigned to<input name="assigned_to" placeholder="User ID or name" /></label><div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setOpen(false)}>Cancel</button><button className="primary-button" disabled={create.isPending || invoices.isLoading || Boolean(invoices.error)}>{create.isPending ? "Creating…" : "Create dispute"}</button></div></form></div>}
    </div>
  );
}
