from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import db
from app.models import Budget, Category
from app.services.budget_service import spent_for, status_for

bp = Blueprint("budgets", __name__, url_prefix="/budgets")


@bp.get("")
@login_required
def index():
    month = request.args.get("month", date.today().month, type=int)
    year = request.args.get("year", date.today().year, type=int)
    if not 1 <= month <= 12 or not 2000 <= year <= 2100: month, year = date.today().month, date.today().year
    budgets = Budget.query.filter_by(user_id=current_user.id, budget_month=month, budget_year=year).all()
    items = []
    for budget in budgets:
        spent = spent_for(current_user.id, budget.category_id, month, year)
        status, percent = status_for(budget, spent)
        items.append({"budget": budget, "spent": spent, "remaining": budget.monthly_limit - spent, "status": status, "percent": percent})
    categories = Category.query.filter_by(user_id=current_user.id, category_type="expense").order_by(Category.name).all()
    return render_template("budgets/index.html", items=items, categories=categories, month=month, year=year)


@bp.post("")
@login_required
def save():
    try:
        category_id = int(request.form.get("category_id", "")); month = int(request.form.get("month", "")); year = int(request.form.get("year", ""))
        amount = Decimal(request.form.get("monthly_limit", "")).quantize(Decimal("0.01"))
    except (ValueError, InvalidOperation):
        flash("Enter a valid category, month, year, and amount.", "danger"); return redirect(url_for("budgets.index"))
    category = Category.query.filter_by(id=category_id, user_id=current_user.id, category_type="expense").first()
    if not category or not 1 <= month <= 12 or not 2000 <= year <= 2100 or not amount.is_finite() or amount <= 0:
        flash("Choose an expense category and a positive budget amount.", "danger"); return redirect(url_for("budgets.index", month=month, year=year))
    budget = Budget.query.filter_by(user_id=current_user.id, category_id=category_id, budget_month=month, budget_year=year).first()
    if budget: budget.monthly_limit = amount
    else: db.session.add(Budget(user_id=current_user.id, category_id=category_id, budget_month=month, budget_year=year, monthly_limit=amount))
    db.session.commit(); flash("Budget saved.", "success"); return redirect(url_for("budgets.index", month=month, year=year))


@bp.post("/<int:budget_id>/delete")
@login_required
def delete(budget_id):
    budget = Budget.query.filter_by(id=budget_id, user_id=current_user.id).first_or_404()
    month, year = budget.budget_month, budget.budget_year
    db.session.delete(budget); db.session.commit(); flash("Budget removed.", "success")
    return redirect(url_for("budgets.index", month=month, year=year))

