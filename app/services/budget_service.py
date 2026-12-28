from decimal import Decimal
from sqlalchemy import func

from app import db
from app.models import Budget, Notification, Transaction
from app.services.finance_service import month_bounds


def spent_for(user_id, category_id, month, year):
    start, end = month_bounds(year, month)
    return (db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id, Transaction.category_id == category_id,
        Transaction.transaction_type == "expense", Transaction.transaction_date >= start,
        Transaction.transaction_date <= end).scalar() or Decimal("0.00"))


def status_for(budget, spent):
    ratio = float(spent / budget.monthly_limit * 100) if budget.monthly_limit else 0
    return ("Exceeded" if ratio >= 100 else "Near Limit" if ratio >= 80 else "Within Budget", min(ratio, 100))


def check_budget_alerts(user_id, category_id, spent, title, month, year):
    budget = Budget.query.filter_by(user_id=user_id, category_id=category_id, budget_month=month, budget_year=year).first()
    if not budget:
        return
    status, _ = status_for(budget, spent)
    if status == "Within Budget":
        return
    marker = f"{budget.budget_year}-{budget.budget_month:02d}"
    alert_title = f"{title} budget {status.lower()}"
    message = f"{title}: {spent:,.2f} spent against the {budget.monthly_limit:,.2f} limit ({marker})."
    exists = Notification.query.filter_by(user_id=user_id, title=alert_title).filter(Notification.message.contains(marker)).first()
    if not exists:
        db.session.add(Notification(user_id=user_id, title=alert_title, message=message, notification_type="warning" if status == "Near Limit" else "danger"))

