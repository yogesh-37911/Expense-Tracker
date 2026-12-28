from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from email_validator import EmailNotValidError, validate_email

from app import db
from app.models import Category, User

bp = Blueprint("auth", __name__, url_prefix="/auth")
EXPENSE_CATEGORIES = ["Food & Dining", "Transportation", "Shopping", "Housing", "Education", "Healthcare", "Entertainment", "Bills & Utilities", "Travel", "Personal Care", "Other"]
INCOME_CATEGORIES = ["Salary", "Freelancing", "Business", "Investments", "Allowance", "Other"]


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        name, email = request.form.get("full_name", "").strip(), request.form.get("email", "").strip().lower()
        password, confirm = request.form.get("password", ""), request.form.get("confirm_password", "")
        try:
            email = validate_email(email, check_deliverability=False).normalized
        except EmailNotValidError:
            email = ""
        if not name or len(name) > 120 or not email:
            flash("Enter your name and a valid email address.", "danger")
        elif len(password) < 8:
            flash("Choose a password with at least 8 characters.", "danger")
        elif password != confirm:
            flash("The passwords do not match.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "danger")
        else:
            user = User(full_name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.flush()
            db.session.add_all([Category(user_id=user.id, name=n, category_type=t, is_default=True) for t, names in (("expense", EXPENSE_CATEGORIES), ("income", INCOME_CATEGORIES)) for n in names])
            db.session.commit()
            login_user(user)
            flash("Welcome to PennyWise. Your account is ready.", "success")
            return redirect(url_for("main.dashboard"))
    return render_template("auth/register.html")


def _is_safe_redirect_url(target):
    if not target or not target.startswith("/") or target.startswith("//"):
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        user = User.query.filter_by(email=request.form.get("email", "").strip().lower()).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user, remember=bool(request.form.get("remember")))
            next_url = request.args.get("next", "")
            return redirect(next_url if _is_safe_redirect_url(next_url) else url_for("main.dashboard"))
        flash("Email or password was not recognized.", "danger")
    return render_template("auth/login.html")


@bp.post("/logout")
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))

