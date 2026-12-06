import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mail, MessageSquare, Send } from "lucide-react";
import { api } from "../App";

export default function CollectionsPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"reminders" | "replies">("reminders");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const invoices = useQuery({ queryKey: ["collections-invoices"], queryFn: () => api("/invoices") });
  const reminders = useQuery({ queryKey: ["reminders"], queryFn: () => api("/reminders") });
  const replies = useQuery({ queryKey: ["replies"], queryFn: () => api("/replies") });
  const send = useMutation({ mutationFn: (id: string) => api(`/reminders/${id}/send`, { method: "POST" }), onSuccess: () => qc.invalidateQueries({ queryKey: ["reminders"] }), onError: (err) => setError((err as Error).message) });
  const eligibleInvoices = invoices.data?.filter((invoice: any) => invoice.status !== "Paid" && invoice.status !== "Disputed") ?? [];
  async function classify(e: React.FormEvent) { e.preventDefault(); setError(""); try { await api("/replies", { method: "POST", body: JSON.stringify({ message }) }); setMessage(""); qc.invalidateQueries({ queryKey: ["replies"] }); } catch (err) { setError((err as Error).message); } }
  return (
    <div className="page">
      <div className="page-title"><div><p>Communication</p><h1>Collections</h1></div></div>
      <div className="tabs"><button className={tab === "reminders" ? "active" : ""} onClick={() => setTab("reminders")}><Mail size={16} />Reminders</button><button className={tab === "replies" ? "active" : ""} onClick={() => setTab("replies")}><MessageSquare size={16} />Customer replies</button></div>
      {error && <div className="error-banner">{error}</div>}
      {tab === "reminders" ? <div className="dashboard-grid"><section className="panel"><div className="panel-header"><h2>Unpaid invoices</h2></div>{invoices.isLoading ? <div className="empty-state" role="status">Loading invoices…</div> : invoices.error ? <div className="error-banner" role="alert">{(invoices.error as Error).message}</div> : eligibleInvoices.length === 0 ? <div className="empty-state"><Mail size={28} /><p>No reminder-eligible invoices</p></div> : <div className="list">{eligibleInvoices.map((i: any) => <div className="list-row" key={i.id}><div><strong>{i.invoice_number}</strong><span>{i.customer_name} · due {i.due_date}</span></div><button className="secondary-button" disabled={send.isPending} onClick={() => send.mutate(i.id)}><Send size={15} />Send</button></div>)}</div>}</section><section className="panel"><div className="panel-header"><h2>Delivery history</h2></div>{reminders.isLoading ? <div className="empty-state" role="status">Loading reminders…</div> : reminders.error ? <div className="error-banner" role="alert">{(reminders.error as Error).message}</div> : reminders.data?.length === 0 ? <div className="empty-state">No reminder activity</div> : <div className="activity-list">{reminders.data?.map((r: any) => <div className="activity-row" key={r.id}><div><strong>{r.reminder_type}</strong><span>{r.scheduled_for}</span></div><span className={`status ${r.status.toLowerCase()}`}>{r.status}</span></div>)}</div>}</section></div> :
        <div className="dashboard-grid"><section className="panel"><div className="panel-header"><h2>Classify reply</h2></div><form className="reply-form" onSubmit={classify}><label htmlFor="customer-reply">Customer reply</label><textarea id="customer-reply" value={message} onChange={e => setMessage(e.target.value)} placeholder="Paste a customer reply…" required /><button className="primary-button" disabled={!message.trim()}><Send size={16} />Classify</button></form></section><section className="panel"><div className="panel-header"><h2>Reply history</h2></div>{replies.isLoading ? <div className="empty-state" role="status">Loading replies…</div> : replies.error ? <div className="error-banner" role="alert">{(replies.error as Error).message}</div> : replies.data?.length === 0 ? <div className="empty-state"><MessageSquare size={28} /><p>No replies classified</p></div> : <div className="activity-list">{replies.data?.map((r: any) => <div className="reply-row" key={r.id}><strong>{r.classification}</strong><p>{r.original_message}</p><span>{r.recommended_action}</span>{r.confidence && Number(r.confidence) < 0.7 && <b className="review-badge">Human review</b>}</div>)}</div>}</section></div>}
    </div>
  );
}
