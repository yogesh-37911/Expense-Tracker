from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import Budget, Category, Transaction

bp = Blueprint("categories", __name__, url_prefix="/categories")


@bp.get("")
@login_required
def index():
    categories = Category.query.filter_by(user_id=current_user.id).order_by(Category.category_type, Category.name).all()
    return render_template("categories/index.html", categories=categories)


@bp.post("")
@login_required
def create():
    name, kind = request.form.get("name", "").strip(), request.form.get("category_type", "")
    if not name or len(name) > 80 or kind not in ("income", "expense"):
        flash("Enter a name up to 80 characters and choose a category type.", "danger")
    else:
        db.session.add(Category(user_id=current_user.id, name=name, category_type=kind, icon="circle", is_default=False))
        try: db.session.commit(); flash("Category added.", "success")
        except IntegrityError: db.session.rollback(); flash("That category already exists for this type.", "danger")
    return redirect(url_for("categories.index"))


@bp.post("/<int:category_id>/edit")
@login_required
def edit(category_id):
    category = Category.query.filter_by(id=category_id, user_id=current_user.id, is_default=False).first_or_404()
    name = request.form.get("name", "").strip()
    if not name or len(name) > 80: flash("Category name must be between 1 and 80 characters.", "danger")
    else:
        category.name = name
        try: db.session.commit(); flash("Category updated.", "success")
        except IntegrityError: db.session.rollback(); flash("A category with that name already exists.", "danger")
    return redirect(url_for("categories.index"))


@bp.post("/<int:category_id>/delete")
@login_required
def delete(category_id):
    category = Category.query.filter_by(id=category_id, user_id=current_user.id, is_default=False).first_or_404()
    if Transaction.query.filter_by(category_id=category.id).first() or Budget.query.filter_by(category_id=category.id).first():
        flash("This category is in use. Reassign its transactions and budgets before deleting it.", "warning")
    else:
        db.session.delete(category); db.session.commit(); flash("Category deleted.", "success")
    return redirect(url_for("categories.index"))

