from calendar import month_name
from datetime import date, datetime, time
from decimal import Decimal

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import db
from app.forms import ProfileForm, TransactionForm
from app.models import Category, Expense, Payment, Transaction, User

main_bp = Blueprint("main", __name__)
VALID_KINDS = {"payment", "expense", "income"}


def _owned_transaction(transaction_id):
    transaction = db.session.get(Transaction, transaction_id)
    if not transaction or transaction.user_id != current_user.id:
        abort(404)
    return transaction


def _set_category_choices(form, kind):
    categories = db.session.execute(
        db.select(Category)
        .where(Category.user_id == current_user.id, Category.kind == kind)
        .order_by(Category.name)
    ).scalars().all()
    form.category_id.choices = [(category.id, category.name) for category in categories]
    return categories


def _configure_form(form, kind=None):
    selected_kind = form.kind.data if form.kind.data in VALID_KINDS else kind or "payment"
    categories = _set_category_choices(form, selected_kind)
    return categories


def _save_transaction(transaction, form):
    kind = form.kind.data
    if kind not in VALID_KINDS:
        return False

    if transaction.kind != kind:
        if transaction.payment:
            db.session.delete(transaction.payment)
            transaction.payment = None
        if transaction.expense:
            db.session.delete(transaction.expense)
            transaction.expense = None

    transaction.kind = kind
    transaction.category_id = form.category_id.data
    transaction.amount = form.amount.data.quantize(Decimal("0.01"))
    transaction.description = form.description.data.strip()
    transaction.occurred_at = datetime.combine(form.occurred_at.data, time.min)
    transaction.due_date = form.due_date.data if kind == "payment" else None
    transaction.status = form.status.data if kind == "payment" else "paid"

    if kind in {"payment", "income"}:
        if not transaction.payment:
            transaction.payment = Payment()
        transaction.payment.reference = (form.reference.data or "").strip() or None
        transaction.expense = None
    else:
        if not transaction.expense:
            transaction.expense = Expense()
        transaction.payment = None

    return True


def _parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _transaction_query(kind=None):
    query = db.select(Transaction).where(Transaction.user_id == current_user.id)
    selected_kind = request.args.get("kind", "")
    if kind:
        selected_kind = kind
    if selected_kind in VALID_KINDS:
        query = query.where(Transaction.kind == selected_kind)

    selected_status = request.args.get("status", "")
    if selected_status in {"paid", "pending", "failed"}:
        query = query.where(Transaction.status == selected_status)

    search = request.args.get("q", "").strip()
    if search:
        query = query.where(Transaction.description.ilike(f"%{search}%"))

    start_date = _parse_date(request.args.get("from"))
    end_date = _parse_date(request.args.get("to"))
    if start_date:
        query = query.where(Transaction.occurred_at >= datetime.combine(start_date, time.min))
    if end_date:
        query = query.where(
            Transaction.occurred_at
            <= datetime.combine(end_date, time.max)
        )

    return query.order_by(Transaction.occurred_at.desc(), Transaction.id.desc())


@main_bp.get("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("auth.login"))


@main_bp.get("/dashboard")
@login_required
def dashboard():
    transactions = db.session.execute(
        db.select(Transaction)
        .where(Transaction.user_id == current_user.id)
        .order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
    ).scalars().all()

    total_income = sum(
        (item.amount for item in transactions if item.kind == "income" and item.status == "paid"),
        Decimal("0.00"),
    )
    total_expenses = sum(
        (item.amount for item in transactions if item.kind == "expense"),
        Decimal("0.00"),
    )
    total_payments = sum(
        (item.amount for item in transactions if item.kind == "payment" and item.status == "paid"),
        Decimal("0.00"),
    )
    pending_payments = sum(
        (item.amount for item in transactions if item.is_pending), Decimal("0.00")
    )

    today = date.today()
    chart_months = []
    for offset in range(5, -1, -1):
        index = today.year * 12 + today.month - 1 - offset
        year, month_index = divmod(index, 12)
        month = month_index + 1
        chart_months.append((year, month))

    chart_labels = [month_name[month][:3] for _, month in chart_months]
    expense_data = []
    payment_data = []
    for year, month in chart_months:
        monthly = [
            item
            for item in transactions
            if item.occurred_at.year == year and item.occurred_at.month == month
        ]
        expense_data.append(
            float(sum((item.amount for item in monthly if item.kind == "expense"), Decimal("0.00")))
        )
        payment_data.append(
            float(
                sum(
                    (
                        item.amount
                        for item in monthly
                        if item.kind == "payment" and item.status == "paid"
                    ),
                    Decimal("0.00"),
                )
            )
        )

    return render_template(
        "dashboard.html",
        total_income=total_income,
        total_expenses=total_expenses,
        total_payments=total_payments,
        pending_payments=pending_payments,
        recent_transactions=transactions[:7],
        chart_labels=chart_labels,
        expense_data=expense_data,
        payment_data=payment_data,
    )


@main_bp.get("/categories.json")
@login_required
def category_options():
    kind = request.args.get("kind", "")
    if kind not in VALID_KINDS:
        abort(400, description="Choose a valid transaction type.")
    categories = db.session.execute(
        db.select(Category)
        .where(Category.user_id == current_user.id, Category.kind == kind)
        .order_by(Category.name)
    ).scalars().all()
    return jsonify([{"id": item.id, "name": item.name} for item in categories])


@main_bp.route("/transactions/new", methods=["GET", "POST"])
@main_bp.route("/payments/new", methods=["GET", "POST"])
@login_required
def new_transaction():
    form = TransactionForm()
    initial_kind = request.args.get("kind", "payment")
    if initial_kind not in VALID_KINDS:
        initial_kind = "payment"
    if request.method == "GET":
        form.kind.data = initial_kind
        form.occurred_at.data = date.today()
        form.status.data = "paid"

    categories = _configure_form(form, initial_kind)
    if request.method == "POST" and form.validate_on_submit():
        transaction = Transaction(user_id=current_user.id)
        if _save_transaction(transaction, form):
            db.session.add(transaction)
            db.session.commit()
            flash("Transaction added.", "success")
            return redirect(url_for("main.transactions"))

    return render_template(
        "transaction_form.html",
        form=form,
        categories=categories,
        page_title="Add transaction",
        transaction=None,
    )


@main_bp.get("/transactions")
@login_required
def transactions():
    rows = db.session.execute(_transaction_query()).scalars().all()
    return render_template(
        "transactions.html",
        transactions=rows,
        selected_kind=request.args.get("kind", ""),
        selected_status=request.args.get("status", ""),
        search=request.args.get("q", ""),
        date_from=request.args.get("from", ""),
        date_to=request.args.get("to", ""),
        expenses_only=False,
    )


@main_bp.get("/expenses")
@login_required
def expenses():
    rows = db.session.execute(_transaction_query("expense")).scalars().all()
    return render_template(
        "transactions.html",
        transactions=rows,
        selected_kind="expense",
        selected_status=request.args.get("status", ""),
        search=request.args.get("q", ""),
        date_from=request.args.get("from", ""),
        date_to=request.args.get("to", ""),
        expenses_only=True,
    )


@main_bp.route("/transactions/<int:transaction_id>/edit", methods=["GET", "POST"])
@login_required
def edit_transaction(transaction_id):
    transaction = _owned_transaction(transaction_id)
    form = TransactionForm(obj=transaction)
    if request.method == "GET":
        form.kind.data = transaction.kind
        form.occurred_at.data = transaction.occurred_at.date()
        form.due_date.data = transaction.due_date
        form.category_id.data = transaction.category_id
        form.reference.data = transaction.payment.reference if transaction.payment else ""

    categories = _configure_form(form, transaction.kind)
    if request.method == "POST" and form.validate_on_submit():
        _save_transaction(transaction, form)
        db.session.commit()
        flash("Transaction updated.", "success")
        return redirect(url_for("main.transactions"))

    return render_template(
        "transaction_form.html",
        form=form,
        categories=categories,
        page_title="Edit transaction",
        transaction=transaction,
    )


@main_bp.post("/transactions/<int:transaction_id>/delete")
@login_required
def delete_transaction(transaction_id):
    transaction = _owned_transaction(transaction_id)
    return_to_expenses = transaction.kind == "expense"
    db.session.delete(transaction)
    db.session.commit()
    flash("Transaction deleted.", "success")
    return redirect(
        url_for("main.expenses") if return_to_expenses else url_for("main.transactions")
    )


@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        duplicate = db.session.execute(
            db.select(User).where(User.email == email, User.id != current_user.id)
        ).scalar_one_or_none()
        if duplicate:
            form.email.errors.append("That email address is already in use.")
        else:
            current_user.name = form.name.data.strip()
            current_user.email = email
            db.session.commit()
            flash("Your profile has been updated.", "success")
            return redirect(url_for("main.profile"))
    return render_template("profile.html", form=form)
