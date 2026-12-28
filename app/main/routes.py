from datetime import date
from sqlalchemy import func
from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.models import Category, Transaction
from app.services.finance_service import month_bounds, totals

bp = Blueprint("main", __name__)


@bp.get("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("landing.html")


@bp.get("/dashboard")
@login_required
def dashboard():
    today = date.today()
    start, end = month_bounds()
    if request.args.get("start") and request.args.get("end"):
        try:
            start, end = date.fromisoformat(request.args["start"]), date.fromisoformat(request.args["end"])
            if end < start: raise ValueError
        except ValueError:
            start, end = month_bounds()
    summary = totals(current_user.id, start, end)
    alltime = totals(current_user.id)
    recent = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.transaction_date.desc(), Transaction.id.desc()).limit(6).all()
    spending = (Transaction.query.join(Category).filter(Transaction.user_id == current_user.id, Transaction.transaction_type == "expense", Transaction.transaction_date >= start, Transaction.transaction_date <= end).with_entities(Category.name, func.sum(Transaction.amount)).group_by(Category.name).order_by(func.sum(Transaction.amount).desc()).all())
    labels, incomes, expenses = [], [], []
    base_month_index = today.year * 12 + (today.month - 1)
    for offset in range(5, -1, -1):
        year, month_zero = divmod(base_month_index - offset, 12)
        month_date = date(year, month_zero + 1, 1)
        mstart, mend = month_bounds(month_date.year, month_date.month)
        vals = totals(current_user.id, mstart, mend)
        labels.append(month_date.strftime("%b %Y")); incomes.append(float(vals["income"])); expenses.append(float(vals["expenses"]))
    return render_template("dashboard/index.html", summary=summary, alltime=alltime, recent=recent, spending=spending, chart_labels=labels, chart_income=incomes, chart_expenses=expenses, start=start.isoformat(), end=end.isoformat(), top_category=spending[0] if spending else None)

