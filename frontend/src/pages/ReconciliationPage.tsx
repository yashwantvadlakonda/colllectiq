import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCcw, Upload } from "lucide-react";
import { api } from "../App";
import { formatINR } from "../currency";

export default function ReconciliationPage() {
  const qc = useQueryClient();
  const [selectedPayments, setSelectedPayments] = useState<Record<string, string>>({});
  const [actionError, setActionError] = useState("");
  const [pendingId, setPendingId] = useState("");
  const { data, isLoading, error } = useQuery({ queryKey: ["reconciliation"], queryFn: () => api("/reconciliation") });
  async function importCsv(e: React.ChangeEvent<HTMLInputElement>) { const file = e.target.files?.[0]; if (!file) return; const form = new FormData(); form.append("file", file); try { const r = await api("/reconciliation/import", { method: "POST", body: form }); qc.invalidateQueries({ queryKey: ["reconciliation"] }); alert(`${r.imported} transactions imported${r.duplicates ? `; ${r.duplicates} duplicates skipped` : ""}`); } catch (err) { alert((err as Error).message); } }
  async function confirm(id: string) {
    setActionError("");
    setPendingId(id);
    try {
      const paymentId = selectedPayments[id];
      const query = paymentId ? `?payment_id=${encodeURIComponent(paymentId)}` : "";
      await api(`/reconciliation/${id}/confirm${query}`, { method: "POST" });
      qc.invalidateQueries({ queryKey: ["reconciliation"] });
      qc.invalidateQueries({ queryKey: ["payments"] });
    } catch (err) {
      setActionError((err as Error).message);
    } finally {
      setPendingId("");
    }
  }
  return (
    <div className="page">
      <div className="page-title"><div><p>Cash matching</p><h1>Reconciliation</h1></div><label className="primary-button upload-button"><Upload size={16} />Import bank CSV<input type="file" accept=".csv" onChange={importCsv} /></label></div>
      {error && <div className="error-banner">{(error as Error).message}</div>}
      {actionError && <div className="error-banner" role="alert">{actionError}</div>}
      <section className="table-panel">{isLoading ? <div className="empty-state" role="status">Loading transactions…</div> : error ? <div className="empty-state">Reconciliation data could not be loaded.</div> : data?.length === 0 ? <div className="empty-state"><RefreshCcw size={28} /><p>No bank transactions</p><span>Import a bank CSV to begin reconciliation.</span></div> : <div className="table-wrap"><table><thead><tr><th>Date</th><th>Reference</th><th>Amount</th><th>Status</th><th>Action</th></tr></thead><tbody>{data?.map((r: any) => <tr key={r.id}><td>{r.transaction_date}</td><td>{r.reference || "—"}</td><td><strong>{formatINR(r.amount)}</strong></td><td><span className={`status ${r.status.toLowerCase()}`}>{r.status}</span></td><td>{r.status === "Matched" ? <button className="secondary-button" disabled={pendingId === r.id} onClick={() => confirm(r.id)}>{pendingId === r.id ? "Confirming…" : "Confirm"}</button> : r.status === "Ambiguous" ? <div className="button-row"><select className="inline-select" aria-label={`Select payment for ${r.reference || r.transaction_date}`} value={selectedPayments[r.id] || ""} onChange={e => setSelectedPayments(current => ({ ...current, [r.id]: e.target.value }))}><option value="">Select matching payment</option>{r.candidates.map((candidate: any) => <option value={candidate.id} key={candidate.id}>{candidate.transaction_reference || candidate.invoice_id} · {formatINR(candidate.amount)}</option>)}</select><button className="secondary-button" disabled={!selectedPayments[r.id] || pendingId === r.id} onClick={() => confirm(r.id)}>{pendingId === r.id ? "Confirming…" : "Confirm"}</button></div> : "—"}</td></tr>)}</tbody></table></div>}</section>
    </div>
  );
}
