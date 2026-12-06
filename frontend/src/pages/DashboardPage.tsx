import { useQuery } from "@tanstack/react-query";
import { BadgeDollarSign, Clock3, ReceiptText, TrendingUp, WalletCards } from "lucide-react";
import { api } from "../App";
import { formatINR } from "../currency";

export default function DashboardPage() {
  const { data, isLoading, error } = useQuery({ queryKey: ["dashboard"], queryFn: () => api("/dashboard") });
  if (isLoading) return <div className="page"><div className="page-title"><h1>Overview</h1></div><div className="cards-grid">{[1,2,3,4].map(i => <div className="metric-card skeleton" key={i} />)}</div></div>;
  if (error) return <div className="page"><div className="error-banner">{(error as Error).message}</div></div>;
  const cards = [
    ["Outstanding", data.total_outstanding, WalletCards, "unpaid"],
    ["Overdue", data.total_overdue, Clock3, "overdue"],
    ["Collected", data.total_collected, BadgeDollarSign, "collected"],
    ["Collection rate", `${data.collection_rate}%`, TrendingUp, "rate"],
  ] as const;
  return (
    <div className="page">
      <div className="page-title"><div><p>Financial overview</p><h1>Overview</h1></div></div>
      <div className="cards-grid">
        {cards.map(([label, value, Icon, kind]) => <div className="metric-card" key={label}><div className={`metric-icon ${kind}`}><Icon size={20} /></div><div><span>{label}</span><strong>{kind === "rate" ? value : formatINR(value)}</strong></div></div>)}
      </div>
      <div className="dashboard-grid">
        <section className="panel"><div className="panel-header"><div><p>Aging analysis</p><h2>Outstanding receivables</h2></div></div>
          {Object.entries(data.aging).every(([, v]) => Number(v) === 0) ? <div className="empty-state"><ReceiptText size={28} /><p>No aging balances</p></div> :
            <div className="aging-chart">{Object.entries(data.aging).map(([label, value]) => <div className="aging-row" key={label}><span>{label} days</span><div className="bar"><i style={{ width: `${Math.max(4, Number(value) / Math.max(1, ...Object.values(data.aging).map(Number)) * 100)}%` }} /></div><strong>{formatINR(String(value))}</strong></div>)}</div>}
        </section>
        <section className="panel"><div className="panel-header"><div><p>Payments</p><h2>Recent activity</h2></div></div>
          {data.recent_payments.length === 0 ? <div className="empty-state"><WalletCards size={28} /><p>No payments recorded</p></div> :
            <div className="activity-list">{data.recent_payments.map((p: any) => <div className="activity-row" key={p.id}><div className="activity-icon"><WalletCards size={16} /></div><div><strong>{p.method}</strong><span>{p.payment_date}</span></div><b>{formatINR(p.amount)}</b></div>)}</div>}
        </section>
      </div>
    </div>
  );
}
