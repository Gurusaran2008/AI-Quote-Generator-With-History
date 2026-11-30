import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user, login_required
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from database import db
from models import User

auth_bp = Blueprint("auth", __name__)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    if request.method == "GET":
        return render_template("register.html")

    email = request.form.get("email", "").strip().casefold()
    password = request.form.get("password", "")
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        flash("Enter a valid email address.", "error")
        return redirect(url_for("auth.register"))
    if len(password) < 8 or len(password) > 128:
        flash("Password must be between 8 and 128 characters.", "error")
        return redirect(url_for("auth.register"))
    if User.query.filter_by(email=email).first():
        flash("An account with that email already exists.", "error")
        return redirect(url_for("auth.register"))

    user = User(email=email, password_hash=generate_password_hash(password))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Could not create the account. Please try again.", "error")
        return redirect(url_for("auth.register"))
    login_user(user)
    flash("Account created. You are now signed in.", "success")
    return redirect(url_for("index"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().casefold()
    password = request.form.get("password", "")
    user = User.query.filter_by(email=email).first()
    if not user or len(password) > 128 or not check_password_hash(user.password_hash, password):
        flash("Email or password is incorrect.", "error")
        return redirect(url_for("auth.login"))
    login_user(user)
    flash("You are now signed in.", "success")
    return redirect(url_for("index"))


@auth_bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))
