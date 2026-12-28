from datetime import date
from decimal import Decimal

from sqlalchemy import func

from app.models import Transaction

ZERO = Decimal("0.00")


def totals(user_id, start=None, end=None):
    query = Transaction.query.filter_by(user_id=user_id)
    if start:
        query = query.filter(Transaction.transaction_date >= start)
    if end:
        query = query.filter(Transaction.transaction_date <= end)
    rows = query.with_entities(Transaction.transaction_type, func.sum(Transaction.amount)).group_by(Transaction.transaction_type).all()
    values = {kind: amount or ZERO for kind, amount in rows}
    income, expense = values.get("income", ZERO), values.get("expense", ZERO)
    return {"income": income, "expenses": expense, "savings": income - expense}


def month_bounds(year=None, month=None):
    today = date.today()
    year, month = year or today.year, month or today.month
    start = date(year, month, 1)
    end = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    return start, date.fromordinal(end.toordinal() - 1)


def category_spend(user_id, start, end):
    return (Transaction.query.join(Transaction.category)
            .filter(Transaction.user_id == user_id, Transaction.transaction_type == "expense", Transaction.transaction_date >= start, Transaction.transaction_date <= end)
            .with_entities(Transaction.category_id, func.sum(Transaction.amount)).group_by(Transaction.category_id).all())

