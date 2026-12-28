# PennyWise – Personal Expense Tracker

A server-rendered personal finance app built with Flask, Jinja2, SQLAlchemy, and SQLite. PennyWise lets each account record income and expenses, set category budgets, review trends, and export date-range reports. Entries are manual; the app does not connect to financial institutions.

## Features

- Registration, sign-in, sign-out, profile preferences, and password changes
- User-owned income and expense transactions with search, filters, sorting, and pagination
- Default and custom categories with safe deletion checks
- Monthly category budgets, utilization progress, and near-limit / exceeded notifications
- Dashboard with period totals, all-time balance, six-month cash flow, spending breakdown, and recent activity
- Custom-period report with CSV and PDF exports
- INR default currency, selectable display currency, and date format preference
- CSRF protection, Werkzeug password hashing, ORM queries, and per-user record scoping
- Responsive layouts for desktop and mobile

## Technology

Python 3.10+, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, SQLite, Jinja2, Chart.js, Bootstrap 5, and ReportLab.

## Run locally on Windows

```powershell
cd ExpenseTracker
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set a private random `SECRET_KEY`. The database defaults to `instance/pennywise.db`; SQLAlchemy creates its tables when the app starts. To use another database, set `DATABASE_URL` (for example `postgresql+psycopg://...`) and install the matching SQLAlchemy database driver.

```powershell
python run.py
```

Open `http://127.0.0.1:5000`. Keep `.env` out of source control.

## Deployment & Hosting Notes

### Vercel

This repository includes a Flask entry point (`main.py`) and Vercel function settings. Link the GitHub repository to Vercel with the project root set to the repository root. Set `SECRET_KEY` and a persistent Postgres `DATABASE_URL` in Vercel's Production environment before deploying. SQLite is intended for local development and is not durable on serverless function filesystems.

### Why not Netlify?
Netlify is built for static sites and serverless functions, so it **cannot** natively run a persistent Python Flask WSGI server (`gunicorn run:app`) or persist a local SQLite database (`instance/pennywise.db`).

### Recommended Python Hosts (Render, Railway, Fly.io, PythonAnywhere)
This repository includes a `Procfile` (`web: gunicorn run:app`) for Python PaaS hosts:

1. **Build command**: `pip install -r requirements.txt`
2. **Start command**: `gunicorn run:app`
3. **Required environment variables**:
   - `SECRET_KEY`: a long random secret string
   - `FLASK_DEBUG`: `0`
   - `DATABASE_URL`: a persistent database URL (for example, managed PostgreSQL `postgresql+psycopg://...` with the matching driver added to `requirements.txt`, since container filesystems on cloud hosts are ephemeral for SQLite)

## Tests

```powershell
python -m pytest
```

The test suite uses an isolated in-memory SQLite database and checks authentication, transaction CRUD and ownership, summaries, budget calculations, and report downloads.

## Project structure

```text
ExpenseTracker/
├── app/
│   ├── auth/              # Registration and session routes
│   ├── budgets/           # Monthly category budgets
│   ├── categories/        # Category CRUD
│   ├── main/              # Landing page and dashboard
│   ├── models/            # SQLAlchemy data models
│   ├── reports/           # Date-range reports and exports
│   ├── services/          # Shared financial and budget calculations
│   ├── settings/          # Profile, password, notifications
│   ├── static/            # CSS and JavaScript
│   ├── templates/         # Jinja2 pages and components
│   └── transactions/      # Income and expense CRUD
├── config.py
├── requirements.txt
├── run.py
└── tests/
```

## Database overview

`users`, `categories`, `transactions`, `budgets`, and `notifications` are modeled with SQLAlchemy. Monetary values use `Numeric(12, 2)` and Python `Decimal` for input and calculations. A user/category/month/year unique constraint prevents duplicate budgets. Route lookups include the signed-in user's ID, and category ownership/type is checked on transaction writes.

## Screenshots

Add screenshots of the dashboard, transaction list, budget page, and report view here after running the app.

## Future enhancements

- Alembic migrations for schema upgrades
- More report presets and user-defined budget warning thresholds
- Optional JSON backup and restore
- Add further currencies and locale-aware formatting

