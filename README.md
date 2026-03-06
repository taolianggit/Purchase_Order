# Purchase Order Web Application

This project converts an Excel-based purchase order workflow into a Python web application.

## Features
- Purchase order form with line items.
- PDF generation for each purchase order.
- Emailing PDF through configurable SMTP settings.
- Vendor management.
- User management with admin/user roles.
- Full data persistence in a relational DB through SQLAlchemy.
- Audit logging for key actions (login, create records, PDF export, email events).

## Tech Stack
- Flask
- Flask-Login
- Flask-SQLAlchemy
- ReportLab (PDF generation)

## Database options
You can choose DB by setting `DATABASE_URL`:
- SQLite (default): `sqlite:///purchase_order.db`
- MySQL: `mysql+pymysql://user:password@host:3306/db_name`
- PostgreSQL: `postgresql+psycopg2://user:password@host:5432/db_name`

> MS Access is not recommended for web server concurrency. MySQL/PostgreSQL is preferred.

## Quick Start
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Open `http://localhost:5000`.

Default login:
- username: `admin`
- password: `admin123`

## Environment variables
- `SECRET_KEY` - Flask secret key.
- `DATABASE_URL` - SQLAlchemy DB URI.

## Notes
- SMTP password is stored as plain text in this demo implementation.
- For production, use encrypted secrets (Vault/KMS or platform secret manager).
