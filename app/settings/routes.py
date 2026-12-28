from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import db
from app.models import Notification, User

bp = Blueprint("settings", __name__, url_prefix="/settings")


@bp.route("", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "profile":
            name, email = request.form.get("full_name", "").strip(), request.form.get("email", "").strip().lower()
            try:
                email = validate_email(email, check_deliverability=False).normalized
            except EmailNotValidError:
                email = ""
            duplicate = User.query.filter(User.email == email, User.id != current_user.id).first() if email else None
            if not name or len(name) > 120 or not email or duplicate:
                flash("Enter a valid name and unique email address.", "danger")
            else:
                current_user.full_name, current_user.email = name, email
                current_user.currency = request.form.get("currency", "INR") if request.form.get("currency") in ("INR", "USD", "EUR", "GBP", "CAD", "AUD") else "INR"
                current_user.date_format = request.form.get("date_format", "%d %b %Y") if request.form.get("date_format") in ("%d %b %Y", "%Y-%m-%d", "%m/%d/%Y") else "%d %b %Y"
                db.session.commit(); flash("Settings updated.", "success")
        elif action == "password":
            current, new, confirm = request.form.get("current_password", ""), request.form.get("new_password", ""), request.form.get("confirm_password", "")
            if not current_user.check_password(current): flash("Current password is incorrect.", "danger")
            elif len(new) < 8: flash("New password must have at least 8 characters.", "danger")
            elif new != confirm: flash("New passwords do not match.", "danger")
            else: current_user.set_password(new); db.session.commit(); flash("Password changed.", "success")
        return redirect(url_for("settings.index"))
    notices = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(30).all()
    return render_template("settings/index.html", notices=notices)


@bp.post("/notifications/<int:notification_id>/read")
@login_required
def mark_read(notification_id):
    row = Notification.query.filter_by(id=notification_id, user_id=current_user.id).first_or_404(); row.is_read = True; db.session.commit()
    return redirect(request.referrer or url_for("settings.index"))


@bp.post("/notifications/clear")
@login_required
def clear_notifications():
    Notification.query.filter_by(user_id=current_user.id).delete(); db.session.commit(); flash("Notifications cleared.", "success")
    return redirect(url_for("settings.index"))

