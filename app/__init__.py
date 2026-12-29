from pathlib import Path

from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please sign in to continue."
login_manager.login_message_category = "info"


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:"):
        Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.models import User
    from app.auth.routes import bp as auth_bp
    from app.main.routes import bp as main_bp
    from app.transactions.routes import bp as transactions_bp
    from app.budgets.routes import bp as budgets_bp
    from app.categories.routes import bp as categories_bp
    from app.reports.routes import bp as reports_bp
    from app.settings.routes import bp as settings_bp

    for blueprint in (auth_bp, main_bp, transactions_bp, budgets_bp, categories_bp, reports_bp, settings_bp):
        app.register_blueprint(blueprint)

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @app.context_processor
    def inject_globals():
        from datetime import datetime
        from flask_login import current_user
        from app.models import Notification
        import re

        unread = []
        if current_user.is_authenticated:
            unread = (
                Notification.query.filter_by(user_id=current_user.id, is_read=False)
                .order_by(Notification.created_at.desc())
                .limit(5)
                .all()
            )
        symbols = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£", "CAD": "CA$", "AUD": "A$"}

        def currency_symbol(code):
            return symbols.get(code, code)

        def category_icon(category_or_name, category_type=None):
            """Return a friendly, presentation-only emoji for a category."""
            name = getattr(category_or_name, "name", category_or_name)
            kind = category_type or getattr(category_or_name, "category_type", "expense")
            label = re.sub(r"\s+", " ", str(name or "").strip().lower())
            exact = {
                "bills & utilities": "🧾",
                "education": "📚",
                "entertainment": "🎬",
                "food & dining": "🍓",
                "healthcare": "🩺",
                "housing": "🏠",
                "other": "🪙" if kind == "income" else "✨",
                "personal care": "🧴",
                "shopping": "🛍️",
                "transportation": "🚗",
                "travel": "✈️",
                "salary": "💵",
                "freelancing": "💻",
                "business": "🏪",
                "investments": "📈",
                "allowance": "🪙",
            }
            if label in exact:
                return exact[label]
            for words, icon in (
                (("bill", "utility", "electric", "water", "internet", "phone"), "🧾"),
                (("food", "dining", "grocery", "groceries", "restaurant", "snack"), "🍓"),
                (("movie", "entertainment", "concert", "cinema"), "🎬"),
                (("music", "audio", "podcast"), "🎧"),
                (("education", "school", "study", "book", "course", "tuition"), "📚"),
                (("health", "medical", "doctor", "medicine", "clinic"), "🩺"),
                (("home", "house", "housing", "rent", "hostel"), "🏠"),
                (("personal", "care", "beauty", "grooming", "salon"), "🧴"),
                (("shop", "shopping", "retail"), "🛍️"),
                (("transport", "commute", "car", "fuel", "bus", "metro"), "🚗"),
                (("travel", "trip", "flight", "holiday"), "✈️"),
                (("salary", "payroll", "wage"), "💵"),
                (("freelance", "contract", "side gig"), "💻"),
                (("business", "sales", "trade"), "🏪"),
                (("invest", "dividend", "interest"), "📈"),
                (("allowance", "pocket money", "gift"), "🪙"),
                (("pet", "animal", "vet"), "🐾"),
            ):
                if any(word in label for word in words):
                    return icon
            return "🌱" if kind == "income" else "✨"

        def money(value, decimals=2, currency=None):
            value = float(value or 0)
            sign = "−" if value < 0 else ""
            formatted = f"{abs(value):.{decimals}f}"
            whole, fraction = formatted.split(".") if decimals else (formatted, "")
            active_currency = currency or (current_user.currency if current_user.is_authenticated else "INR")
            if active_currency == "INR":
                if len(whole) > 3:
                    last = whole[-3:]
                    rest = whole[:-3]
                    groups = []
                    while rest:
                        groups.insert(0, rest[-2:])
                        rest = rest[:-2]
                    whole = ",".join(groups + [last])
            else:
                whole = f"{int(whole):,}"
            return f"{sign}{whole}.{fraction}" if decimals else f"{sign}{whole}"

        return {
            "nav_notifications": unread,
            "now": datetime.now,
            "currency_symbol": currency_symbol,
            "category_icon": category_icon,
            "money": money,
        }

    with app.app_context():
        from app import models  # noqa: F401
        db.create_all()

    return app

