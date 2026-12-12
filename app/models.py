from datetime import date, datetime
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    categories = db.relationship(
        "Category", back_populates="user", cascade="all, delete-orphan"
    )
    transactions = db.relationship(
        "Transaction", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name = db.Column(db.String(60), nullable=False)
    kind = db.Column(db.String(20), nullable=False)
    user = db.relationship("User", back_populates="categories")
    transactions = db.relationship("Transaction", back_populates="category")
    __table_args__ = (
        db.UniqueConstraint("user_id", "name", "kind", name="uq_category_user_name_kind"),
    )


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    kind = db.Column(db.String(20), nullable=False, index=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    description = db.Column(db.String(200), nullable=False)
    occurred_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    due_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="paid", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", back_populates="transactions")
    category = db.relationship("Category", back_populates="transactions")
    payment = db.relationship(
        "Payment", back_populates="transaction", uselist=False, cascade="all, delete-orphan"
    )
    expense = db.relationship(
        "Expense", back_populates="transaction", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def display_status(self):
        if (
            self.kind == "payment"
            and self.status == "pending"
            and self.due_date
            and self.due_date < date.today()
        ):
            return "overdue"
        return self.status

    @property
    def is_pending(self):
        return self.kind == "payment" and self.display_status in {"pending", "overdue"}


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(
        db.Integer,
        db.ForeignKey("transactions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    reference = db.Column(db.String(100), nullable=True)
    transaction = db.relationship("Transaction", back_populates="payment")


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(
        db.Integer,
        db.ForeignKey("transactions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    transaction = db.relationship("Transaction", back_populates="expense")


DEFAULT_CATEGORIES = {
    "payment": ("Housing", "Utilities", "Shopping", "Subscriptions", "Other"),
    "expense": ("Food", "Transport", "Health", "Household", "Other"),
    "income": ("Salary", "Freelance", "Investment", "Other"),
}


def seed_categories(user):
    for kind, names in DEFAULT_CATEGORIES.items():
        for name in names:
            db.session.add(Category(user=user, name=name, kind=kind))
