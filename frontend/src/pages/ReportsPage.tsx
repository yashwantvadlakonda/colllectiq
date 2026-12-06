import { useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { api } from "../App";
import { formatINR } from "../currency";

export default function ReportsPage() {
  const { data, isLoading, error } = useQuery({ queryKey: ["collections-report"], queryFn: () => api("/reports/collections") });
  return (
    <div className="page">
      <div className="page-title"><div><p>Business intelligence</p><h1>Reports</h1></div></div>
      {error && <div className="error-banner" role="alert">{(error as Error).message}</div>}
      <section className="table-panel">{isLoading ? <div className="empty-state" role="status">Loading report…</div> : error ? <div className="empty-state">Report data could not be loaded.</div> : data?.length === 0 ? <div className="empty-state"><FileText size={28} /><p>No report data</p><span>Invoices and payments will populate this report.</span></div> : <div className="table-wrap"><table><thead><tr><th>Invoice</th><th>Customer</th><th>Due date</th><th>Days overdue</th><th>Balance</th><th>Status</th></tr></thead><tbody>{data?.map((r: any) => <tr key={r.invoice_number}><td><strong>{r.invoice_number}</strong></td><td>{r.customer}</td><td>{r.due_date}</td><td>{r.days_overdue}</td><td>{formatINR(r.balance)}</td><td><span className={`status ${r.status.toLowerCase().replace(" ", "-")}`}>{r.status}</span></td></tr>)}</tbody></table></div>}</section>
    </div>
  );
}
