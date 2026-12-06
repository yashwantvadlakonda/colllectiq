import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, WalletCards } from "lucide-react";
import { api } from "../App";
import { formatINR } from "../currency";

export default function PaymentsPage() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const payments = useQuery({ queryKey: ["payments"], queryFn: () => api("/payments") });
  const invoices = useQuery({ queryKey: ["payment-invoices"], queryFn: () => api("/invoices") });
  const create = useMutation({ mutationFn: (body: any) => api("/payments", { method: "POST", body: JSON.stringify(body) }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["payments"] }); qc.invalidateQueries({ queryKey: ["payment-invoices"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); setOpen(false); }, onError: (err) => setError((err as Error).message) });
  function submit(e: React.FormEvent<HTMLFormElement>) { e.preventDefault(); const f = new FormData(e.currentTarget); create.mutate({ invoice_id: f.get("invoice_id"), amount: Number(f.get("amount")), payment_date: f.get("payment_date"), method: f.get("method"), transaction_reference: f.get("transaction_reference") || null }); }
  return (
    <div className="page">
      <div className="page-title"><div><p>Cash application</p><h1>Payments</h1></div><button className="primary-button" onClick={() => { setError(""); setOpen(true); }}><Plus size={17} />Record payment</button></div>
      {payments.error && <div className="error-banner" role="alert">{(payments.error as Error).message}</div>}
      <section className="table-panel">{payments.isLoading ? <div className="empty-state" role="status">Loading payments…</div> : payments.error ? <div className="empty-state">Payment data could not be loaded.</div> : payments.data?.length === 0 ? <div className="empty-state"><WalletCards size={28} /><p>No payments recorded</p><span>Recording a payment will update the invoice balance.</span></div> :
        <div className="table-wrap"><table><thead><tr><th>Date</th><th>Method</th><th>Reference</th><th>Amount</th></tr></thead><tbody>{payments.data?.map((p: any) => <tr key={p.id}><td>{p.payment_date}</td><td>{p.method}</td><td>{p.transaction_reference || "—"}</td><td><strong>{formatINR(p.amount)}</strong></td></tr>)}</tbody></table></div>}</section>
      {open && <div className="modal-backdrop"><form className="modal" onSubmit={submit}><div className="modal-header"><h2>Record payment</h2><button type="button" className="icon-button" onClick={() => setOpen(false)}>×</button></div>{error && <div className="error-banner">{error}</div>}{invoices.error && <div className="error-banner" role="alert">{(invoices.error as Error).message}</div>}<label>Invoice<select name="invoice_id" required disabled={invoices.isLoading || Boolean(invoices.error)}><option value="">Select invoice</option>{invoices.data?.filter((i: any) => Number(i.balance) > 0).map((i: any) => <option key={i.id} value={i.id}>{i.invoice_number} — {formatINR(i.balance)} due</option>)}</select></label>{invoices.isLoading && <p role="status">Loading invoices…</p>}<div className="form-grid"><label>Amount (₹)<input name="amount" type="number" min="0.01" step="0.01" required /></label><label>Payment date<input name="payment_date" type="date" required /></label></div><div className="form-grid"><label>Method<select name="method"><option>Bank transfer</option><option>UPI</option><option>NEFT</option><option>RTGS</option><option>IMPS</option><option>Card</option><option>Check</option><option>Cash</option></select></label><label>Transaction reference<input name="transaction_reference" /></label></div><div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setOpen(false)}>Cancel</button><button className="primary-button" disabled={create.isPending || invoices.isLoading || Boolean(invoices.error)}>{create.isPending ? "Saving…" : "Record payment"}</button></div></form></div>}
    </div>
  );
}
