import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search, Users } from "lucide-react";
import { api } from "../App";

export default function CustomersPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const { data, isLoading, error: queryError } = useQuery({ queryKey: ["customers", search], queryFn: () => api(`/customers?search=${encodeURIComponent(search)}`) });
  const mutation = useMutation({ mutationFn: (body: any) => api("/customers", { method: "POST", body: JSON.stringify(body) }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["customers"] }); setOpen(false); }, onError: (err) => setError((err as Error).message) });
  function submit(e: React.FormEvent<HTMLFormElement>) { e.preventDefault(); const form = new FormData(e.currentTarget); mutation.mutate({ company_name: form.get("company_name"), email: form.get("email"), phone: form.get("phone") || null, billing_address: form.get("billing_address") || null, tax_identifier: form.get("tax_identifier") || null }); }
  return (
    <div className="page">
      <div className="page-title"><div><p>Relationships</p><h1>Customers</h1></div><button className="primary-button" onClick={() => { setError(""); setOpen(true); }}><Plus size={17} />Add customer</button></div>
      <div className="toolbar"><label className="search-box"><Search size={17} /><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search customers…" /></label></div>
      {queryError && <div className="error-banner" role="alert">{(queryError as Error).message}</div>}
      <section className="table-panel">{isLoading ? <div className="empty-state" role="status">Loading customers…</div> : queryError ? <div className="empty-state">Customer data could not be loaded.</div> : data?.items.length === 0 ? <div className="empty-state"><Users size={28} /><p>No customers yet</p><span>Add your first customer to begin.</span></div> :
        <div className="table-wrap"><table><thead><tr><th>Company</th><th>Email</th><th>Phone</th><th>Tax ID</th><th>Reminders</th></tr></thead><tbody>{data?.items.map((c: any) => <tr key={c.id}><td><strong>{c.company_name}</strong></td><td>{c.email}</td><td>{c.phone || "—"}</td><td>{c.tax_identifier || "—"}</td><td><span className={`status ${c.communication_enabled ? "sent" : "draft"}`}>{c.communication_enabled ? "Enabled" : "Paused"}</span></td></tr>)}</tbody></table></div>}</section>
      {open && <div className="modal-backdrop"><form className="modal" onSubmit={submit}><div className="modal-header"><h2>Add customer</h2><button type="button" className="icon-button" onClick={() => setOpen(false)}>×</button></div>{error && <div className="error-banner">{error}</div>}<label>Company name<input name="company_name" required /></label><label>Email<input name="email" type="email" required /></label><div className="form-grid"><label>Phone<input name="phone" /></label><label>Tax identifier<input name="tax_identifier" /></label></div><label>Billing address<textarea name="billing_address" /></label><div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setOpen(false)}>Cancel</button><button className="primary-button" disabled={mutation.isPending}>{mutation.isPending ? "Saving…" : "Save customer"}</button></div></form></div>}
    </div>
  );
}
