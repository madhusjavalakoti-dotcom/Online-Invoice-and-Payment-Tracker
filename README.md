# Online Payment Tracker

A responsive Flask web application for recording income, payments, and expenses. It includes account registration and login, a financial dashboard, searchable transaction history, payment status tracking, monthly charts, reports, and CSV/PDF exports.

## Features

- Secure password hashing, login/logout, per-user data isolation, and CSRF-protected forms.
- Dashboard totals for income, expenses, paid payments, and pending/overdue payments.
- Create, edit, search, filter, and delete payment, expense, and income records.
- Automatically marks a pending payment as overdue when its due date passes.
- Daily, weekly, and monthly reports with Chart.js visualizations and PDF/CSV downloads.
- MySQL support, with SQLite as the out-of-the-box local development database.
- Responsive interface for desktop and mobile screens.

## Project structure

```text
app/
  __init__.py          Flask app factory and extensions
  auth.py              Registration, login, and logout
  forms.py             Validated WTForms
  main.py              Dashboard, profile, and transaction CRUD
  models.py            Users, Categories, Transactions, Payments, Expenses
  reports.py           Analytics and PDF/CSV exports
  static/
    css/app.css
    js/app.js
  templates/
run.py                 Local development entry point
requirements.txt
.env.example
```

## Run locally (Windows / PowerShell)

Python 3.10 or later is recommended.

1. Open PowerShell in this project folder.
2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Create your local configuration:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set `SECRET_KEY` in `.env` to a long, random value. If `DATABASE_URL` is blank, the app creates a local SQLite database at `instance/tracker.db`.

5. Start the application:

   ```powershell
   python run.py
   ```

6. Open <http://127.0.0.1:5000> and create an account.

Run the automated tests with:

```powershell
python -m pytest
```

## Use MySQL

Install and start MySQL, then create an empty database and a dedicated database user. For example:

```sql
CREATE DATABASE payment_tracker CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'tracker_user'@'localhost' IDENTIFIED BY 'replace-with-a-strong-password';
GRANT ALL PRIVILEGES ON payment_tracker.* TO 'tracker_user'@'localhost';
```

Set `DATABASE_URL` in `.env`:

```text
DATABASE_URL=mysql+pymysql://tracker_user:replace-with-a-strong-password@localhost/payment_tracker?charset=utf8mb4
```

Restart `python run.py`. SQLAlchemy creates the application tables when the app starts. For production, set a persistent strong `SECRET_KEY`, use HTTPS, configure backups, and run behind a production WSGI server rather than Flask's development server.

## Database tables

The app creates `users`, `categories`, `transactions`, `payments`, and `expenses`. Each payment and expense is linked to a transaction; categories and transactions are scoped to their owner. Income is represented as a transaction with the `income` type.

## Reports and exports

Choose a daily, weekly, or monthly period on the Reports page. The selected period is used for both the on-page charts and the downloadable CSV and PDF reports. Currency is currently displayed in USD.
