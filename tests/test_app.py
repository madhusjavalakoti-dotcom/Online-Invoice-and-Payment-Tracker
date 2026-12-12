from datetime import date, timedelta
from decimal import Decimal

import pytest

from app import create_app, db
from app.models import Category, Expense, Payment, Transaction, User


@pytest.fixture()
def app():
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "WTF_CSRF_ENABLED": False,
        }
    )
    with application.app_context():
        db.drop_all()
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, email="alex@example.com"):
    return client.post(
        "/register",
        data={
            "name": "Alex User",
            "email": email,
            "password": "secure-pass-123",
            "confirm_password": "secure-pass-123",
        },
        follow_redirects=True,
    )


def category_id(app, kind):
    with app.app_context():
        return db.session.execute(
            db.select(Category.id).where(Category.kind == kind).order_by(Category.id)
        ).scalar_one()


def test_registration_creates_hashed_password_and_starter_categories(app, client):
    response = register(client)
    assert response.status_code == 200
    with app.app_context():
        user = db.session.execute(
            db.select(User).where(User.email == "alex@example.com")
        ).scalar_one()
        assert user.password_hash != "secure-pass-123"
        assert user.check_password("secure-pass-123")
        assert len(user.categories) == 14
    assert b"Your money, at a glance." in response.data


def test_login_logout_and_external_redirect_protection(client):
    register(client)
    client.post("/logout")

    response = client.post(
        "/login?next=https://example.org/",
        data={"email": "alex@example.com", "password": "secure-pass-123"},
    )
    assert response.status_code == 302
    assert response.location.endswith("/dashboard")

    response = client.post("/logout")
    assert response.status_code == 302
    assert response.location.endswith("/login")
    assert client.get("/dashboard").status_code == 302


def test_payment_crud_and_overdue_status(app, client):
    register(client)
    response = client.post(
        "/transactions/new",
        data={
            "kind": "payment",
            "amount": "42.50",
            "description": "Internet bill",
            "category_id": str(category_id(app, "payment")),
            "occurred_at": date.today().isoformat(),
            "due_date": (date.today() - timedelta(days=1)).isoformat(),
            "status": "pending",
            "reference": "INV-4",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Internet bill" in response.data
    with app.app_context():
        transaction = db.session.execute(
            db.select(Transaction).where(Transaction.description == "Internet bill")
        ).scalar_one()
        assert transaction.amount == Decimal("42.50")
        assert transaction.display_status == "overdue"
        assert transaction.payment.reference == "INV-4"
        transaction_id = transaction.id

    response = client.post(
        f"/transactions/{transaction_id}/edit",
        data={
            "kind": "expense",
            "amount": "15.00",
            "description": "Internet bill corrected",
            "category_id": str(category_id(app, "expense")),
            "occurred_at": date.today().isoformat(),
            "status": "paid",
            "reference": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        transaction = db.session.get(Transaction, transaction_id)
        assert transaction.kind == "expense"
        assert transaction.payment is None
        assert transaction.expense is not None
        assert db.session.query(Payment).count() == 0
        assert db.session.query(Expense).count() == 1

    response = client.post(f"/transactions/{transaction_id}/delete", follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(Transaction, transaction_id) is None
        assert db.session.query(Expense).count() == 0


def test_users_cannot_view_each_others_transactions(app, client):
    register(client)
    response = client.post(
        "/transactions/new",
        data={
            "kind": "payment",
            "amount": "18.00",
            "description": "Private payment",
            "category_id": str(category_id(app, "payment")),
            "occurred_at": date.today().isoformat(),
            "status": "paid",
            "reference": "",
        },
    )
    assert response.status_code == 302
    with app.app_context():
        first_transaction_id = db.session.execute(db.select(Transaction.id)).scalar_one()

    client.post("/logout")
    register(client, "sam@example.com")
    response = client.get(f"/transactions/{first_transaction_id}/edit")
    assert response.status_code == 404


def test_reports_export_csv_and_pdf(app, client):
    register(client)
    client.post(
        "/transactions/new",
        data={
            "kind": "expense",
            "amount": "9.99",
            "description": "Coffee",
            "category_id": str(category_id(app, "expense")),
            "occurred_at": date.today().isoformat(),
            "status": "paid",
            "reference": "",
        },
    )

    csv_response = client.get("/reports/export.csv?period=daily")
    assert csv_response.status_code == 200
    assert b"Coffee" in csv_response.data
    assert b"Expense" in csv_response.data

    pdf_response = client.get("/reports/export.pdf?period=daily")
    assert pdf_response.status_code == 200
    assert pdf_response.mimetype == "application/pdf"
    assert pdf_response.data.startswith(b"%PDF")
