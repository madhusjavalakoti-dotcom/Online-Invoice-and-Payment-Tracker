import csv
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from io import BytesIO, StringIO
from xml.sax.saxutils import escape

from flask import Blueprint, Response, abort, make_response, render_template, request
from flask_login import current_user, login_required
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app import db
from app.models import Transaction

reports_bp = Blueprint("reports", __name__)
VALID_PERIODS = {"daily", "weekly", "monthly"}


def _period_dates(period):
    today = date.today()
    if period == "daily":
        start = today
        end = today + timedelta(days=1)
    elif period == "weekly":
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=7)
    else:
        start = today.replace(day=1)
        end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return start, end


def _get_report_data(period):
    start, end = _period_dates(period)
    transactions = db.session.execute(
        db.select(Transaction)
        .where(
            Transaction.user_id == current_user.id,
            Transaction.occurred_at >= datetime.combine(start, time.min),
            Transaction.occurred_at < datetime.combine(end, time.min),
        )
        .order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
    ).scalars().all()

    income = sum(
        (item.amount for item in transactions if item.kind == "income" and item.status == "paid"),
        Decimal("0.00"),
    )
    expenses = sum(
        (item.amount for item in transactions if item.kind == "expense"), Decimal("0.00")
    )
    payments = sum(
        (
            item.amount
            for item in transactions
            if item.kind == "payment" and item.status == "paid"
        ),
        Decimal("0.00"),
    )
    category_totals = {}
    for item in transactions:
        if item.kind in {"payment", "expense"} and item.status == "paid":
            label = item.category.name
            category_totals[label] = category_totals.get(label, Decimal("0.00")) + item.amount
    category_totals = sorted(category_totals.items(), key=lambda pair: pair[1], reverse=True)

    return {
        "period": period,
        "start": start,
        "end": end - timedelta(days=1),
        "transactions": transactions,
        "income": income,
        "expenses": expenses,
        "payments": payments,
        "category_labels": [item[0] for item in category_totals],
        "category_values": [float(item[1]) for item in category_totals],
    }


@reports_bp.get("/reports")
@login_required
def reports():
    period = request.args.get("period", "monthly")
    if period not in VALID_PERIODS:
        period = "monthly"
    return render_template("reports.html", report=_get_report_data(period))


@reports_bp.get("/reports/export.csv")
@login_required
def export_csv():
    period = request.args.get("period", "monthly")
    if period not in VALID_PERIODS:
        abort(400, description="Choose daily, weekly, or monthly.")
    report = _get_report_data(period)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["Date", "Type", "Description", "Category", "Amount", "Status", "Due date", "Reference"]
    )
    for item in report["transactions"]:
        writer.writerow(
            [
                item.occurred_at.date().isoformat(),
                item.kind.title(),
                item.description,
                item.category.name,
                f"{item.amount:.2f}",
                item.display_status.title(),
                item.due_date.isoformat() if item.due_date else "",
                item.payment.reference if item.payment and item.payment.reference else "",
            ]
        )
    response = Response("\ufeff" + output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = f"attachment; filename=tracker-{period}-report.csv"
    return response


@reports_bp.get("/reports/export.pdf")
@login_required
def export_pdf():
    period = request.args.get("period", "monthly")
    if period not in VALID_PERIODS:
        abort(400, description="Choose daily, weekly, or monthly.")
    report = _get_report_data(period)
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.45 * inch,
        leftMargin=0.45 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Online Payment Tracker - Report", styles["Title"]),
        Paragraph(
            f"{period.title()} report | {report['start'].isoformat()} to {report['end'].isoformat()}",
            styles["Normal"],
        ),
        Spacer(1, 0.18 * inch),
        Paragraph(
            f"Income: {report['income']:.2f} &nbsp;&nbsp; "
            f"Expenses: {report['expenses']:.2f} &nbsp;&nbsp; "
            f"Paid payments: {report['payments']:.2f}",
            styles["Heading3"],
        ),
        Spacer(1, 0.12 * inch),
    ]
    rows = [["Date", "Type", "Description", "Category", "Amount", "Status", "Due date"]]
    for item in report["transactions"]:
        rows.append(
            [
                item.occurred_at.strftime("%Y-%m-%d"),
                item.kind.title(),
                Paragraph(escape(item.description), styles["BodyText"]),
                escape(item.category.name),
                f"{item.amount:.2f}",
                item.display_status.title(),
                item.due_date.isoformat() if item.due_date else "-",
            ]
        )
    table = Table(
        rows,
        repeatRows=1,
        colWidths=[0.85 * inch, 0.8 * inch, 3.6 * inch, 1.2 * inch, 1.0 * inch, 1.0 * inch, 0.9 * inch],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#153f73")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dce4ee")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7fb")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(table)
    document.build(story)
    response = make_response(buffer.getvalue())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f"attachment; filename=tracker-{period}-report.pdf"
    return response
