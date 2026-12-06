import {
  ArrowDownRight, ArrowRight, BadgeDollarSign, BellRing, Bot, Check,
  ChevronRight, CircleDollarSign, FileText, GitCompareArrows, MessageSquareText,
  Scale, ShieldCheck, Sparkles, Target, Workflow,
} from "lucide-react";
import { Link } from "react-router-dom";

const features = [
  { title: "Invoice management", description: "Create, import and monitor invoices from one organized workspace.", icon: FileText, to: "/invoices" },
  { title: "Automated reminders", description: "Manage payment follow-ups and review delivery history.", icon: BellRing, to: "/collections" },
  { title: "Customer reply classification", description: "Classify customer replies and review suggested next actions.", icon: MessageSquareText, to: "/collections" },
  { title: "Collections prioritization", description: "Use overdue balances and aging information to focus your team's queue.", icon: Target, to: "/dashboard" },
  { title: "Dispute management", description: "Track invoice disputes, ownership and resolution status.", icon: Scale, to: "/disputes" },
  { title: "Payment tracking", description: "Record payments and keep invoice balances current.", icon: CircleDollarSign, to: "/payments" },
  { title: "Bank reconciliation", description: "Import bank transactions and review suggested matches.", icon: GitCompareArrows, to: "/reconciliation" },
  { title: "Analytics and reports", description: "Review receivables, overdue balances and collection activity.", icon: Workflow, to: "/reports" },
];

const problems = [
  "Manual payment follow-ups",
  "Delayed customer payments",
  "Untracked overdue invoices",
  "Time-consuming reconciliation",
  "Difficult dispute management",
];

const steps = [
  ["01", "Add or import invoices", "Bring your receivables into one clear workspace."],
  ["02", "Monitor outstanding payments", "See invoice balances, due dates and aging in context."],
  ["03", "Automate customer follow-ups", "Coordinate reminders and review customer replies."],
  ["04", "Track and reconcile", "Record payments and match bank activity to invoices."],
];

export default function HomePage() {
  return (
    <div className="landing-page">
      <header className="landing-nav">
        <Link className="landing-brand" to="/" aria-label="CollectIQ home">
          <span className="brand-mark"><BadgeDollarSign size={21} /></span>
          <span>CollectIQ</span>
        </Link>
        <nav className="landing-links" aria-label="Main navigation">
          <Link to="/">Home</Link>
          <a href="#features">Features</a>
          <a href="#how-it-works">How it works</a>
          <a href="#about">About</a>
        </nav>
        <div className="landing-actions">
          <Link className="landing-login" to="/login">Login</Link>
          <Link className="primary-button" to="/signup">Get Started <ArrowRight size={16} /></Link>
        </div>
      </header>

      <main>
        <section className="hero-section">
          <div className="hero-copy">
            <div className="hero-kicker"><Sparkles size={15} /> Accounts receivable, in better rhythm</div>
            <h1>Automate Collections.<br /><span>Accelerate Cash Flow.</span></h1>
            <p>CollectIQ helps businesses automate invoice monitoring, payment reminders, customer communication and collections workflows using intelligent automation.</p>
            <div className="hero-buttons">
              <Link className="primary-button" to="/signup">Get Started <ArrowRight size={17} /></Link>
              <a className="secondary-button" href="#features">Explore Features <ArrowDownRight size={16} /></a>
            </div>
            <div className="hero-assurance"><ShieldCheck size={17} /><span>One connected workspace for your receivables team</span></div>
          </div>
          <div className="hero-visual" aria-label="Illustrative collections workflow preview">
            <div className="visual-glow" />
            <div className="preview-window">
              <div className="preview-topbar">
                <div className="preview-brand"><span className="preview-dot" />CollectIQ <span>/ Overview</span></div>
                <div className="preview-user">CQ</div>
              </div>
              <div className="preview-body">
                <div className="preview-title"><div><small>WORKSPACE OVERVIEW</small><h2>Collections workflow</h2></div><span className="preview-period">Live workspace</span></div>
                <div className="preview-summary">
                  <div><span>Invoice monitoring</span><strong>In one place</strong><small><Check size={13} /> Connected to receivables</small></div>
                  <div><span>Customer follow-ups</span><strong>Ready to review</strong><small><Check size={13} /> Reminder history available</small></div>
                </div>
                <div className="preview-workflow">
                  <div className="preview-section-heading"><span>WORKFLOW ACTIVITY</span><span>Overview</span></div>
                  <div className="preview-row"><span className="preview-icon green"><FileText size={15} /></span><div><strong>Invoice monitoring</strong><small>Due dates and balances in view</small></div><span className="preview-state">Tracking</span></div>
                  <div className="preview-row"><span className="preview-icon blue"><BellRing size={15} /></span><div><strong>Payment reminders</strong><small>Delivery history ready to review</small></div><span className="preview-state">Managed</span></div>
                  <div className="preview-row"><span className="preview-icon violet"><GitCompareArrows size={15} /></span><div><strong>Payment reconciliation</strong><small>Review imported bank activity</small></div><span className="preview-state">Available</span></div>
                </div>
                <div className="preview-note"><Bot size={16} /><span>Keep each step of the collections process connected.</span><ChevronRight size={15} /></div>
              </div>
            </div>
            <div className="visual-caption">A clearer view of your collections workflow</div>
          </div>
        </section>

        <section className="problem-section" id="about">
          <div className="section-heading">
            <p className="eyebrow">The collections challenge</p>
            <h2>Receivables work shouldn’t live in a dozen places.</h2>
            <p>When follow-ups, disputes and reconciliation are disconnected, it’s harder to see what needs attention.</p>
          </div>
          <div className="problem-list">
            {problems.map((problem) => <div className="problem-item" key={problem}><span><span className="problem-dash" /></span>{problem}</div>)}
          </div>
        </section>

        <section className="features-section" id="features">
          <div className="section-heading centered">
            <p className="eyebrow">A connected receivables toolkit</p>
            <h2>Everything your collections workflow needs.</h2>
            <p>Practical tools for the work between sending an invoice and reconciling its payment.</p>
          </div>
          <div className="feature-grid">
            {features.map(({ title, description, icon: Icon, to }) => (
              <Link className="feature-card" to={to} key={title}>
                <span className="feature-icon"><Icon size={20} /></span>
                <span className="feature-title">{title}</span>
                <span className="feature-description">{description}</span>
                <span className="feature-link">Explore <ArrowRight size={14} /></span>
              </Link>
            ))}
          </div>
        </section>

        <section className="steps-section" id="how-it-works">
          <div className="section-heading">
            <p className="eyebrow">How it works</p>
            <h2>From invoice to reconciliation, with fewer handoffs.</h2>
            <p>Keep the essentials of your collections process connected in a consistent workflow.</p>
          </div>
          <div className="steps-grid">
            {steps.map(([number, title, description]) => (
              <article className="step-card" key={number}>
                <span className="step-number">{number}</span>
                <h3>{title}</h3>
                <p>{description}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="benefits-section">
          <div className="benefits-copy">
            <p className="eyebrow">Built for steady progress</p>
            <h2>Make collections easier to manage, day to day.</h2>
            <p>CollectIQ brings routine receivables work together, so teams can spend less time switching tools and more time acting on clear information.</p>
            <Link className="text-link" to="/signup">Explore CollectIQ <ArrowRight size={16} /></Link>
          </div>
          <div className="benefits-list">
            {[
              "Reduce repetitive manual work.",
              "Improve payment follow-up consistency.",
              "Identify overdue invoices faster.",
              "Maintain clear financial records.",
            ].map((benefit) => <div key={benefit}><span><Check size={16} /></span>{benefit}</div>)}
          </div>
        </section>

        <section className="final-cta">
          <div className="cta-mark"><BadgeDollarSign size={22} /></div>
          <p className="eyebrow">CollectIQ</p>
          <h2>Take Control of Your Collections.</h2>
          <p>Bring invoice tracking, payment reminders and collections workflows into one platform.</p>
          <Link className="primary-button" to="/signup">Get Started <ArrowRight size={16} /></Link>
        </section>
      </main>

      <footer className="landing-footer">
        <Link className="landing-brand" to="/">
          <span className="brand-mark"><BadgeDollarSign size={20} /></span>
          <span>CollectIQ</span>
        </Link>
        <div className="footer-links">
          <a href="#features">Features</a>
          <a href="#about">About</a>
          <Link to="/login">Login</Link>
          <Link to="/signup">Get Started</Link>
        </div>
        <span className="copyright">© {new Date().getFullYear()} CollectIQ. All rights reserved.</span>
      </footer>
    </div>
  );
}
