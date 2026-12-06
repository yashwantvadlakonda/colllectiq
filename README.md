# CollectIQ – AI-Powered Accounts Receivable & Collections Automation

**Automate Collections. Accelerate Cash Flow.**

CollectIQ is an AI-powered accounts receivable and collections management platform designed to help businesses manage invoices, track outstanding payments, automate payment reminders, and organize customer communication through a centralized dashboard.

It aims to reduce manual collection efforts, improve payment visibility, and help businesses manage their cash flow more efficiently.

---

## Table of Contents

- [About the Project](#about-the-project)
- [Problem Statement](#problem-statement)
- [Our Solution](#our-solution)
- [Key Features](#key-features)
- [How It Works](#how-it-works)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Project Structure](#project-structure)
- [Installation and Setup](#installation-and-setup)
- [Environment Variables](#environment-variables)
- [Application Modules](#application-modules)
- [Security](#security)
- [Future Improvements](#future-improvements)
- [Contributing](#contributing)
- [License](#license)

---

## About the Project

Managing accounts receivable is an important part of every business. However, tracking unpaid invoices, following up with customers, handling payment disputes, and maintaining payment records can become time-consuming when performed manually.

CollectIQ brings these activities into one platform with intelligent automation and AI-assisted customer communication.

**Our goal:** Make business collections more organized, efficient, and less dependent on manual follow-ups.

## Problem Statement

Businesses commonly face these challenges:

- Manually tracking unpaid and overdue invoices.
- Spending time sending payment reminders.
- Difficulty monitoring customer payment commitments.
- Missing important customer responses.
- Managing payment disputes through scattered communication.
- Lack of centralized visibility into collections activities.
- Difficulty matching bank transactions with invoices.

## Our Solution

CollectIQ provides a centralized platform to manage the accounts receivable lifecycle.

It helps businesses organize customers and invoices, monitor outstanding balances, prioritize collections, manage payment reminders, classify customer responses, and track payment activities.

AI-assisted features help organize customer communication, while important financial decisions remain under human control.

## Key Features

### 1. Customer Management
- Add and manage customer information.
- Maintain customer contact details.
- Access customer-related invoice information.

### 2. Invoice Management
- Create and manage invoices.
- Track invoice due dates.
- Monitor paid, pending, partially paid, and overdue invoices.
- View outstanding balances.

### 3. Payment Tracking
- Record customer payments.
- Support partial payment tracking.
- Automatically calculate remaining invoice balances.
- Maintain payment history.

### 4. Automated Payment Reminders
- Identify overdue invoices.
- Organize payment follow-ups.
- Send reminders through configured email integrations.
- Track reminder activity.

### 5. AI-Powered Customer Reply Classification
Classify customer responses into meaningful categories:

| Customer Message | Classification |
|---|---|
| I have completed the payment. | Payment Completed |
| I will pay next Monday. | Promise to Pay |
| The invoice amount is incorrect. | Payment Dispute |
| Please send another invoice copy. | Invoice Copy Request |
| Unclear response | Human Review |

### 6. Collections Prioritization
- Identify overdue invoices.
- Organize follow-up priorities.
- Focus on pending customer payments.
- Track collection activities.

### 7. Dispute Management
- Record customer payment disputes.
- Track dispute status.
- Organize disputed invoices.
- Support human review and resolution.

### 8. Bank Statement Reconciliation
- Upload bank transaction CSV files.
- Compare transactions with invoice and payment records.
- Identify potential matches.
- Review unmatched or uncertain transactions.

### 9. Dashboard and Analytics
- View outstanding invoice information.
- Monitor overdue payments.
- Track payment activity.
- Understand collections performance.
- Review recent activities.

### 10. Automation and Audit Logs
- Organize automation activities.
- Track reminder execution history.
- Maintain records of important actions.

*Feature availability depends on the current implementation and configuration of the application.*

---

## How It Works

```mermaid
flowchart TD
    A[Register / Login] --> B[Add Customers]
    B --> C[Create Invoices]
    C --> D[Monitor Outstanding Payments]
    D --> E[Identify Overdue Invoices]
    E --> F[Prioritize Collections]
    F --> G[Send Payment Reminders]
    G --> H[Receive Customer Replies]
    H --> I[AI Reply Classification]
    I --> J{Response Type}
    J -->|Payment Completed| K[Update Payment Records]
    J -->|Promise to Pay| L[Track Payment Commitment]
    J -->|Dispute| M[Human Review]
    J -->|Unclear| N[Manual Review]
    K --> O[Dashboard and Reports]
    L --> O
    M --> O
    N --> O
```

## Technology Stack

The following is the intended technology stack. Update it to match the actual technologies used in the repository.

| Layer | Technology |
|---|---|
| Frontend | React.js, Vite, TypeScript |
| Styling | Tailwind CSS, shadcn/ui |
| Backend | Python, FastAPI |
| Database | SQLite / PostgreSQL |
| ORM | SQLAlchemy |
| Authentication | JWT Authentication |
| AI Integration | LLM API / Rule-Based Classification |
| Email Integration | SMTP |
| API Communication | REST API |
| Version Control | Git and GitHub |

## System Architecture

```mermaid
flowchart TD
    U[User] --> F[React Frontend]
    F --> API[FastAPI Backend]
    API --> AUTH[Authentication]
    API --> DB[(Database)]
    API --> AI[AI Reply Classification]
    API --> EMAIL[Email Integration]
    API --> AUTO[Collections Automation]
    AUTO --> DB
    AI --> DB
    EMAIL --> DB
```

## Project Structure

Example project structure. Update folder names according to your actual repository.

```text
CollectIQ/
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── layouts/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── assets/
│   │   └── App.tsx
│   ├── package.json
│   └── vite.config.ts
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── core/
│   │   └── main.py
│   ├── requirements.txt
│   └── .env.example
│
├── README.md
└── .gitignore
```

## Installation and Setup

### Prerequisites

Install the following:

- Node.js and npm
- Python 3.10+
- Git
- A code editor such as Visual Studio Code

### 1. Clone the Repository

```bash
git clone https://github.com/yashwantvadlakonda/CollectIQ.git
```

```bash
cd CollectIQ
```

### 2. Backend Setup

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the environment variables in a `.env` file.

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend API:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the frontend:

```bash
npm run dev
```

Frontend:

```text
http://localhost:5173
```

*Note: Adjust commands and paths if your repository uses a different structure.*

## Environment Variables

Create a `.env` file inside the backend directory.

```env
DATABASE_URL=sqlite:///./collectiq.db

JWT_SECRET=your-secret-key

SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=

LLM_API_KEY=
LLM_PROVIDER=rule-based
```

**Important:**
- Replace placeholder values with your own configuration.
- Use an application password for Gmail SMTP when applicable.
- Never upload your `.env` file or API keys to GitHub.
- Email and AI integrations may require valid credentials.
- Missing integrations should be treated as unconfigured, not as successful operations.

## Application Modules

| Module | Purpose |
|---|---|
| Dashboard | Overview of receivables and collection activity |
| Customers | Customer information management |
| Invoices | Invoice creation and tracking |
| Payments | Payment records and outstanding balances |
| Collections | Payment reminders and follow-ups |
| Disputes | Customer dispute management |
| Reconciliation | Bank transaction matching |
| Automations | Collections automation workflows |
| Reports | Collections analytics and reporting |
| Settings | Application and integration configuration |

## Security

CollectIQ is designed with financial data security in mind.

Security practices to implement and verify include:

- Secure password hashing.
- JWT-based authentication.
- Protected API endpoints.
- Input validation.
- Organization-level data isolation.
- Environment-based secret management.
- Controlled handling of financial records.
- Human review for uncertain AI classifications and disputed transactions.

## Future Improvements

Potential improvements include:

- WhatsApp payment reminders.
- More advanced AI-based collections prioritization.
- Accounting software integrations.
- Real-time payment gateway integrations.
- Advanced cash flow forecasting.
- Multi-currency support.
- Advanced financial analytics.
- More configurable automation workflows.

## Contributing

Contributions, suggestions, and feedback are welcome.

1. Fork the repository.
2. Create a new feature branch.
3. Make your changes.
4. Test your implementation.
5. Submit a pull request.

```bash
git checkout -b feature/your-feature-name
git add .
git commit -m "Add: your feature description"
git push origin feature/your-feature-name
```

## License

No license has been specified yet. Usage, modification, and redistribution permissions should be defined by adding an appropriate LICENSE file.

---

**CollectIQ – Automate Collections. Accelerate Cash Flow.**

Built to make accounts receivable management smarter, simpler, and more organized.
