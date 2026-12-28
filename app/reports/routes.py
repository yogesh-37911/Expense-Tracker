import csv
import io
from datetime import date
from xml.sax.saxutils import escape

from flask import Blueprint, Response, abort, make_response, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import func

from app import db
from app.models import Category, Transaction
from app.services.finance_service import month_bounds, totals

bp = Blueprint("reports", __name__, url_prefix="/reports")


def report_data():
    default_start, default_end = month_bounds()
    try:
        start = date.fromisoformat(request.args.get("start", default_start.isoformat()))
        end = date.fromisoformat(request.args.get("end", default_end.isoformat()))
        if end < start: raise ValueError
    except ValueError: start, end = default_start, default_end
    summary = totals(current_user.id, start, end)
    categories = (db.session.query(Category.name, func.sum(Transaction.amount)).join(Transaction, Transaction.category_id == Category.id)
                  .filter(Transaction.user_id == current_user.id, Transaction.transaction_type == "expense", Transaction.transaction_date >= start, Transaction.transaction_date <= end)
                  .group_by(Category.name).order_by(func.sum(Transaction.amount).desc()).all())
    rows = Transaction.query.filter_by(user_id=current_user.id).filter(Transaction.transaction_date >= start, Transaction.transaction_date <= end).order_by(Transaction.transaction_date.desc()).all()
    return start, end, summary, categories, rows


@bp.get("")
@login_required
def index():
    start, end, summary, categories, rows = report_data()
    return render_template("reports/index.html", start=start.isoformat(), end=end.isoformat(), summary=summary, categories=categories, rows=rows)


@bp.get("/export.csv")
@login_required
def export_csv():
    start, end, summary, categories, rows = report_data()
    output = io.StringIO(); writer = csv.writer(output)
    writer.writerow(["PennyWise report", start.isoformat(), end.isoformat()]); writer.writerow(["Income", str(summary["income"])]); writer.writerow(["Expenses", str(summary["expenses"])]); writer.writerow(["Net savings", str(summary["savings"])]); writer.writerow([])
    writer.writerow(["Date", "Type", "Title", "Category", "Payment", "Amount", "Description"])
    for row in rows: writer.writerow([row.transaction_date, row.transaction_type, row.title, row.category.name, row.payment_method, row.amount, row.description])
    return Response("\ufeff" + output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=pennywise-report.csv"})


@bp.get("/export.pdf")
@login_required
def export_pdf():
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet
    except ImportError: abort(503, "Install ReportLab to export PDF reports.")
    start, end, summary, categories, rows = report_data()
    currency = current_user.currency
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, title="PennyWise report")
    styles = getSampleStyleSheet()
    story = [
        Paragraph("PennyWise · Financial report", styles["Title"]),
        Paragraph(escape(current_user.full_name), styles["Normal"]),
        Paragraph(f"{start:%d %b %Y} – {end:%d %b %Y}", styles["Normal"]),
        Spacer(1, 18),
        Paragraph(
            f"Income: {currency} {summary['income']:,.2f} &nbsp;&nbsp; "
            f"Expenses: {currency} {summary['expenses']:,.2f} &nbsp;&nbsp; "
            f"Net savings: {currency} {summary['savings']:,.2f}",
            styles["Heading2"],
        ),
    ]
    table_style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9f1ed")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#173b31")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#dce5df")),
        ("PADDING", (0, 0), (-1, -1), 7),
    ])
    if categories:
        cat_data = [["Expense category", "Amount"]] + [
            [name, f"{currency} {amount:,.2f}"] for name, amount in categories
        ]
        cat_table = Table(cat_data, repeatRows=1, colWidths=[340, 180])
        cat_table.setStyle(table_style)
        story.extend([Spacer(1, 12), Paragraph("Expense breakdown", styles["Heading3"]), Spacer(1, 6), cat_table])
    if rows:
        tx_data = [["Date", "Type / title", "Category", "Amount"]] + [
            [
                f"{r.transaction_date:%d %b %Y}",
                f"{r.transaction_type.title()}: {r.title}",
                r.category.name,
                f"{currency} {r.amount:,.2f}",
            ]
            for r in rows
        ]
        tx_table = Table(tx_data, repeatRows=1, colWidths=[90, 220, 110, 100])
        tx_table.setStyle(table_style)
        story.extend([Spacer(1, 16), Paragraph("Transactions", styles["Heading3"]), Spacer(1, 6), tx_table])
    if not categories and not rows:
        story.extend([Spacer(1, 12), Paragraph("No transactions recorded for this period.", styles["Normal"])])
    doc.build(story)
    response = make_response(buffer.getvalue())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = "attachment; filename=pennywise-report.pdf"
    return response

