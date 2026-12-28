from datetime import date
from decimal import Decimal

from app import db
from app.models import Budget, Category, Notification, Transaction, User
from app.services.budget_service import status_for
from app.services.finance_service import totals
from tests.conftest import login, register


def test_registration_login_and_duplicate_email(client):
    response = register(client)
    assert response.status_code == 200
    assert b"Your account is ready" in response.data
    client.post("/auth/logout")
    duplicate = client.post("/auth/register", data={"full_name": "Second", "email": "alex@example.com", "password": "another-password", "confirm_password": "another-password"}, follow_redirects=True)
    assert b"already exists" in duplicate.data
    assert b"Sign in to pick up" in client.get("/auth/login").data
    assert b"Overview" in login(client).data


def test_transaction_crud_calculation_and_user_isolation(app, client):
    register(client)
    category_id = Category.query.filter_by(name="Salary", category_type="income").first().id
    response = client.post("/transactions/new/income", data={"title": "Pay", "amount": "1000.50", "category_id": category_id, "transaction_date": "2025-01-10", "payment_method": "Bank Transfer"}, follow_redirects=True)
    assert response.status_code == 200 and b"Pay" in response.data
    row = Transaction.query.filter_by(title="Pay").first()
    assert row.amount == Decimal("1000.50")
    assert totals(row.user_id, date(2025, 1, 1), date(2025, 1, 31))["income"] == Decimal("1000.50")
    edited = client.post(f"/transactions/{row.id}/edit", data={"title": "January pay", "amount": "1200", "category_id": category_id, "transaction_date": "2025-01-10", "payment_method": "Bank Transfer"}, follow_redirects=True)
    assert b"January pay" in edited.data
    client.post("/auth/logout")
    register(client, "Other User", "other@example.com")
    assert client.get(f"/transactions/{row.id}/edit").status_code == 404
    client.post("/auth/logout")
    login(client)
    assert client.post(f"/transactions/{row.id}/delete", follow_redirects=True).status_code == 200
    assert db.session.get(Transaction, row.id) is None


def test_expense_budget_and_invalid_amount(app, client):
    register(client)
    category = Category.query.filter_by(name="Food & Dining", category_type="expense").first()
    assert client.post("/transactions/new/expense", data={"title": "Groceries", "amount": "-15", "category_id": category.id, "transaction_date": "2025-01-10", "payment_method": "Cash"}, follow_redirects=True).data.find(b"greater than zero") >= 0
    client.post("/budgets", data={"category_id": category.id, "monthly_limit": "100", "month": "1", "year": "2025"})
    budget = Budget.query.filter_by(category_id=category.id).first()
    assert budget.monthly_limit == Decimal("100.00")
    assert status_for(budget, Decimal("85.00"))[0] == "Near Limit"
    assert status_for(budget, Decimal("110.00"))[0] == "Exceeded"
    client.post("/transactions/new/expense", data={"title": "Groceries", "amount": "25.25", "category_id": category.id, "transaction_date": "2025-01-10", "payment_method": "Cash"})
    assert totals(User.query.first().id, date(2025, 1, 1), date(2025, 1, 31))["expenses"] == Decimal("25.25")


def test_reports_csv_pdf_and_protected_pages(client):
    assert client.get("/dashboard").status_code == 302
    register(client)
    assert client.get("/reports/export.csv").status_code == 200
    pdf = client.get("/reports/export.pdf")
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"


def test_login_open_redirect_blocked(client):
    register(client)
    client.post("/auth/logout")
    resp = client.post(
        "/auth/login?next=https://evil.example.com",
        data={"email": "alex@example.com", "password": "correct-horse-123"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/dashboard")

    resp2 = client.post(
        "/auth/logout",
    )
    assert resp2.status_code == 302
    resp3 = client.post(
        "/auth/login?next=//evil.example.com",
        data={"email": "alex@example.com", "password": "correct-horse-123"},
        follow_redirects=False,
    )
    assert resp3.status_code == 302
    assert resp3.headers["Location"].endswith("/dashboard")


def test_transactions_pagination_filters_and_invalid_payment(app, client):
    register(client)
    cat = Category.query.filter_by(name="Food & Dining", category_type="expense").first()
    # Invalid payment method is rejected
    bad = client.post(
        "/transactions/new/expense",
        data={
            "title": "Coffee",
            "amount": "10.00",
            "category_id": cat.id,
            "transaction_date": "2025-02-01",
            "payment_method": "Bitcoin",
        },
        follow_redirects=True,
    )
    assert b"valid payment method" in bad.data

    # Create 17 transactions to trigger page 2
    for i in range(17):
        db.session.add(
            Transaction(
                user_id=cat.user_id,
                category_id=cat.id,
                title=f"Item {i:02d}",
                amount=Decimal("10.00"),
                transaction_type="expense",
                transaction_date=date(2025, 2, 1 + (i % 20)),
                payment_method="Cash",
            )
        )
    db.session.commit()

    page1 = client.get("/transactions?type=expense")
    assert page1.status_code == 200
    assert b"Next" in page1.data

    page2 = client.get("/transactions?type=expense&page=2")
    assert page2.status_code == 200
    assert b"Previous" in page2.data

    # Non-numeric category query param should not crash
    bad_cat = client.get("/transactions?category=abc")
    assert bad_cat.status_code == 200


def test_budget_alert_on_edit_and_delete_budget(app, client):
    register(client)
    cat = Category.query.filter_by(name="Shopping", category_type="expense").first()
    client.post("/budgets", data={"category_id": cat.id, "monthly_limit": "100.00", "month": "3", "year": "2025"})
    client.post(
        "/transactions/new/expense",
        data={
            "title": "Shoes",
            "amount": "50.00",
            "category_id": cat.id,
            "transaction_date": "2025-03-10",
            "payment_method": "UPI",
        },
    )
    assert Notification.query.filter(Notification.title.contains("budget")).count() == 0

    tx = Transaction.query.filter_by(title="Shoes").first()
    client.post(
        f"/transactions/{tx.id}/edit",
        data={
            "title": "Shoes",
            "amount": "120.00",
            "category_id": cat.id,
            "transaction_date": "2025-03-10",
            "payment_method": "UPI",
        },
    )
    alert = Notification.query.filter(Notification.title.contains("budget exceeded")).first()
    assert alert is not None

    budget = Budget.query.filter_by(category_id=cat.id).first()
    del_resp = client.post(f"/budgets/{budget.id}/delete", follow_redirects=True)
    assert del_resp.status_code == 200
    assert db.session.get(Budget, budget.id) is None


def test_categories_settings_and_reports_with_special_chars(app, client):
    register(client, name="Alex & Co", email="alex@example.com")
    # Create, edit, and delete custom category
    res = client.post("/categories", data={"name": "Pets", "category_type": "expense"}, follow_redirects=True)
    assert b"Category added" in res.data
    pets = Category.query.filter_by(name="Pets").first()
    assert pets is not None

    edit_res = client.post(f"/categories/{pets.id}/edit", data={"name": "Pet Care"}, follow_redirects=True)
    assert b"Category updated" in edit_res.data

    # Add transaction in Pet Care -> deletion should be blocked
    client.post(
        "/transactions/new/expense",
        data={
            "title": "Vet & Food",
            "amount": "45.00",
            "category_id": pets.id,
            "transaction_date": "2025-04-05",
            "payment_method": "Cash",
        },
    )
    blocked = client.post(f"/categories/{pets.id}/delete", follow_redirects=True)
    assert b"in use" in blocked.data

    # Reports with custom date range and special characters in user name / title
    rep = client.get("/reports?start=2025-04-01&end=2025-04-30")
    assert rep.status_code == 200
    assert b"start=2025-04-01" in rep.data

    pdf = client.get("/reports/export.pdf?start=2025-04-01&end=2025-04-30")
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"

    csv_resp = client.get("/reports/export.csv?start=2025-04-01&end=2025-04-30")
    assert csv_resp.status_code == 200
    assert b"Vet & Food" in csv_resp.data

    # Settings profile & password update
    prof = client.post(
        "/settings",
        data={
            "action": "profile",
            "full_name": "Alex Updated",
            "email": "alex.new@example.com",
            "currency": "USD",
            "date_format": "%Y-%m-%d",
        },
        follow_redirects=True,
    )
    assert b"Settings updated" in prof.data

    bad_email = client.post(
        "/settings",
        data={
            "action": "profile",
            "full_name": "Alex Updated",
            "email": "not-an-email",
            "currency": "USD",
            "date_format": "%Y-%m-%d",
        },
        follow_redirects=True,
    )
    assert b"Enter a valid name and unique email address" in bad_email.data

    pw = client.post(
        "/settings",
        data={
            "action": "password",
            "current_password": "correct-horse-123",
            "new_password": "new-secure-password-1",
            "confirm_password": "new-secure-password-1",
        },
        follow_redirects=True,
    )
    assert b"Password changed" in pw.data
    assert client.get("/dashboard").status_code == 200

