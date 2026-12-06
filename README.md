# CollectIQ

CollectIQ is a full-stack accounts receivable automation application with a FastAPI backend and React/Vite frontend.

## Local development

1. Configure `DATABASE_URL` and a strong `JWT_SECRET` in your process environment. Configure SMTP credentials only if email delivery is needed. Do not copy the current `.env.example` into a live environment before replacing its values.
2. Start PostgreSQL and the application:
   ```powershell
   docker compose up --build
   ```
3. Open `http://localhost:5173`.
4. API documentation is at `http://localhost:8000/docs`.

For local backend-only development:

```powershell
cd backend
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

For frontend-only development:

```powershell
cd frontend
npm install
npm run dev
```

## Tests

```powershell
cd backend
pytest
cd ..\frontend
npm test
```
