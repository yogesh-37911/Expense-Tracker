import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app import db
from app.models import Category, Notification, Transaction
from app.services.budget_service import check_budget_alerts, spent_for

bp = Blueprint("transactions", __name__, url_prefix="/transactions")
PAYMENT_METHODS = ["Cash", "Debit Card", "Credit Card", "UPI", "Bank Transfer", "Other"]


def owned_transaction(transaction_id):
    row = Transaction.query.filter_by(id=transaction_id, user_id=current_user.id).first()
    if not row: abort(404)
    return row


def parse_payload(kind):
    title = request.form.get("title", "").strip()
    if not title or len(title) > 140:
        raise ValueError("Enter a transaction title (up to 140 characters).")
    try:
        amount = Decimal(request.form.get("amount", "")).quantize(Decimal("0.01"))
        day = date.fromisoformat(request.form.get("transaction_date", ""))
        category_id = int(request.form.get("category_id", ""))
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a valid amount, category, and date.")
    if not amount.is_finite() or amount <= 0 or amount > Decimal("9999999999.99"):
        raise ValueError("Amount must be greater than zero and within the supported limit.")
    category = Category.query.filter_by(id=category_id, user_id=current_user.id, category_type=kind).first()
    if not category:
        raise ValueError("Choose one of your categories for this transaction type.")
    payment_method = request.form.get("payment_method", "Other")
    if payment_method not in PAYMENT_METHODS:
        raise ValueError("Choose a valid payment method.")
    description = request.form.get("description", "").strip()
    if len(description) > 1000:
        raise ValueError("Notes must be 1000 characters or fewer.")
    return dict(
        title=title,
        amount=amount,
        transaction_date=day,
        category_id=category.id,
        payment_method=payment_method,
        description=description,
        transaction_type=kind,
    )


@bp.get("")
@login_required
def index():
    kind = request.args.get("type", "")
    query = Transaction.query.filter_by(user_id=current_user.id)
    if kind in ("income", "expense"):
        query = query.filter_by(transaction_type=kind)
    category_id = request.args.get("category", type=int)
    if category_id:
        query = query.filter_by(category_id=category_id)
    if request.args.get("payment") in PAYMENT_METHODS:
        query = query.filter_by(payment_method=request.args["payment"])
    if request.args.get("start"):
        try:
            query = query.filter(Transaction.transaction_date >= date.fromisoformat(request.args["start"]))
        except ValueError:
            pass
    if request.args.get("end"):
        try:
            query = query.filter(Transaction.transaction_date <= date.fromisoformat(request.args["end"]))
        except ValueError:
            pass
    term = request.args.get("q", "").strip()
    if term:
        query = query.filter(or_(Transaction.title.ilike(f"%{term}%"), Transaction.description.ilike(f"%{term}%")))
    sort = request.args.get("sort", "date")
    query = query.order_by(
        Transaction.amount.asc()
        if sort == "amount_asc"
        else Transaction.amount.desc()
        if sort == "amount_desc"
        else Transaction.transaction_date.asc()
        if sort == "oldest"
        else Transaction.transaction_date.desc(),
        Transaction.id.desc(),
    )
    page_num = max(request.args.get("page", 1, type=int), 1)
    page = query.paginate(page=page_num, per_page=15, error_out=False)
    pagination_args = {k: v for k, v in request.args.items() if k != "page" and v != ""}
    categories = Category.query.filter_by(user_id=current_user.id).order_by(Category.name).all()
    return render_template("transactions/index.html", page=page, categories=categories, pagination_args=pagination_args)


@bp.route("/new/<kind>", methods=["GET", "POST"])
@login_required
def create(kind):
    if kind not in ("income", "expense"): abort(404)
    categories = Category.query.filter_by(user_id=current_user.id, category_type=kind).order_by(Category.name).all()
    if request.method == "POST":
        try:
            row = Transaction(user_id=current_user.id, **parse_payload(kind))
            db.session.add(row); db.session.flush()
            if kind == "expense": check_budget_alerts(current_user.id, row.category_id, spent_for(current_user.id, row.category_id, row.transaction_date.month, row.transaction_date.year), row.category.name, row.transaction_date.month, row.transaction_date.year)
            db.session.add(Notification(user_id=current_user.id, title="Transaction saved", message=f"{row.title} was added to your {kind}.", notification_type="success"))
            db.session.commit(); flash("Transaction saved.", "success"); return redirect(url_for("transactions.index", type=kind))
        except ValueError as exc: db.session.rollback(); flash(str(exc), "danger")
    return render_template("transactions/form.html", row=None, kind=kind, categories=categories, methods=PAYMENT_METHODS, today=date.today().isoformat())


@bp.route("/<int:transaction_id>/edit", methods=["GET", "POST"])
@login_required
def edit(transaction_id):
    row = owned_transaction(transaction_id); kind = row.transaction_type
    categories = Category.query.filter_by(user_id=current_user.id, category_type=kind).order_by(Category.name).all()
    if request.method == "POST":
        try:
            for key, value in parse_payload(kind).items():
                setattr(row, key, value)
            db.session.flush()
            if kind == "expense":
                category = db.session.get(Category, row.category_id)
                check_budget_alerts(
                    current_user.id,
                    row.category_id,
                    spent_for(current_user.id, row.category_id, row.transaction_date.month, row.transaction_date.year),
                    category.name if category else "Category",
                    row.transaction_date.month,
                    row.transaction_date.year,
                )
            db.session.commit()
            flash("Transaction updated.", "success")
            return redirect(url_for("transactions.index", type=kind))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
    return render_template("transactions/form.html", row=row, kind=kind, categories=categories, methods=PAYMENT_METHODS, today=date.today().isoformat())


@bp.post("/<int:transaction_id>/delete")
@login_required
def delete(transaction_id):
    row = owned_transaction(transaction_id); kind = row.transaction_type
    db.session.delete(row); db.session.commit(); flash("Transaction deleted.", "success")
    return redirect(url_for("transactions.index", type=kind))


@bp.get("/export.csv")
@login_required
def export_csv():
    rows = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.transaction_date.desc()).all()
    output = io.StringIO(); writer = csv.writer(output)
    writer.writerow(["Date", "Type", "Title", "Category", "Payment method", "Amount", "Description"])
    for row in rows: writer.writerow([row.transaction_date.isoformat(), row.transaction_type, row.title, row.category.name, row.payment_method, str(row.amount), row.description])
    return Response("\ufeff" + output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=pennywise-transactions.csv"})

