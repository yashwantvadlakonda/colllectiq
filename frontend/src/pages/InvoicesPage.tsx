import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search, Upload, FileText } from "lucide-react";
import { api } from "../App";
import { formatINR } from "../currency";

export default function InvoicesPage() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const customers = useQuery({ queryKey: ["invoice-customers"], queryFn: () => api("/customers?page_size=100") });
  const invoices = useQuery({ queryKey: ["invoices", search], queryFn: () => api(`/invoices?search=${encodeURIComponent(search)}`) });
  const create = useMutation({ mutationFn: (body: any) => api("/invoices", { method: "POST", body: JSON.stringify(body) }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["invoices"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); setOpen(false); }, onError: (err) => setError((err as Error).message) });
  async function importCsv(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]; if (!file) return;
    const form = new FormData(); form.append("file", file);
    try { const result = await api("/invoices/import/csv", { method: "POST", body: form }); qc.invalidateQueries({ queryKey: ["invoices"] }); alert(`${result.imported} invoices imported${result.errors.length ? `; ${result.errors.length} rows need attention` : ""}`); } catch (err) { alert((err as Error).message); }
  }
  function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault(); const f = new FormData(e.currentTarget);
    create.mutate({ customer_id: f.get("customer_id"), invoice_number: f.get("invoice_number"), issue_date: f.get("issue_date"), due_date: f.get("due_date"), status: f.get("status"), items: [{ description: f.get("description"), quantity: Number(f.get("quantity")), unit_price: Number(f.get("unit_price")), tax_rate: Number(f.get("tax_rate") || 0) }] });
  }
  return (
    <div className="page">
      <div className="page-title"><div><p>Receivables</p><h1>Invoices</h1></div><div className="button-row"><label className="secondary-button upload-button"><Upload size={16} />Import CSV<input type="file" accept=".csv" onChange={importCsv} /></label><button className="primary-button" onClick={() => { setError(""); setOpen(true); }}><Plus size={17} />Create invoice</button></div></div>
      <div className="toolbar"><label className="search-box"><Search size={17} /><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search invoices…" /></label></div>
      {invoices.error && <div className="error-banner" role="alert">{(invoices.error as Error).message}</div>}
      <section className="table-panel">{invoices.isLoading ? <div className="empty-state" role="status">Loading invoices…</div> : invoices.error ? <div className="empty-state">Invoice data could not be loaded.</div> : invoices.data?.length === 0 ? <div className="empty-state"><FileText size={28} /><p>No invoices yet</p><span>Create or import an invoice to get started.</span></div> :
        <div className="table-wrap"><table><thead><tr><th>Invoice</th><th>Customer</th><th>Due date</th><th>Total</th><th>Balance</th><th>Status</th></tr></thead><tbody>{invoices.data?.map((i: any) => <tr key={i.id}><td><strong>{i.invoice_number}</strong></td><td>{i.customer_name}</td><td>{i.due_date}</td><td>{formatINR(i.total)}</td><td>{formatINR(i.balance)}</td><td><span className={`status ${i.status.toLowerCase().replace(" ", "-")}`}>{i.status}</span></td></tr>)}</tbody></table></div>}</section>
      {open && <div className="modal-backdrop"><form className="modal wide" onSubmit={submit}><div className="modal-header"><h2>Create invoice</h2><button type="button" className="icon-button" onClick={() => setOpen(false)}>×</button></div>{error && <div className="error-banner">{error}</div>}{customers.error && <div className="error-banner" role="alert">{(customers.error as Error).message}</div>}<div className="form-grid"><label>Invoice number<input name="invoice_number" required /></label><label>Customer<select name="customer_id" required disabled={customers.isLoading || Boolean(customers.error)}><option value="">Select customer</option>{customers.data?.items.map((c: any) => <option value={c.id} key={c.id}>{c.company_name}</option>)}</select></label></div><div className="form-grid"><label>Issue date<input name="issue_date" type="date" required /></label><label>Due date<input name="due_date" type="date" required /></label></div><label>Status<select name="status"><option value="Draft">Draft</option><option value="Sent">Sent</option></select></label><div className="line-divider" /><label>Description<input name="description" required /></label><div className="form-grid three"><label>Quantity<input name="quantity" type="number" min="0.0001" step="0.0001" defaultValue="1" required /></label><label>Unit price (₹)<input name="unit_price" type="number" min="0.01" step="0.01" required /></label><label>Tax %<input name="tax_rate" type="number" min="0" step="0.001" defaultValue="0" /></label></div><div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setOpen(false)}>Cancel</button><button className="primary-button" disabled={create.isPending || customers.isLoading || Boolean(customers.error)}>{create.isPending ? "Creating…" : "Create invoice"}</button></div></form></div>}
    </div>
  );
}
