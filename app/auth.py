from urllib.parse import urljoin, urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user

from app import db
from app.forms import LoginForm, RegistrationForm
from app.models import User, seed_categories

auth_bp = Blueprint("auth", __name__)


def _is_safe_redirect(target):
    if not target:
        return False
    base = urlsplit(request.host_url)
    candidate = urlsplit(urljoin(request.host_url, target))
    return (
        candidate.scheme in {"http", "https"}
        and candidate.netloc == base.netloc
        and (base.scheme != "https" or candidate.scheme == "https")
    )


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.execute(
            db.select(User).where(User.email == email)
        ).scalar_one_or_none()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Welcome back.", "success")
            next_url = request.args.get("next")
            if _is_safe_redirect(next_url):
                return redirect(next_url)
            return redirect(url_for("main.dashboard"))
        flash("The email or password you entered is incorrect.", "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegistrationForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        existing_user = db.session.execute(
            db.select(User).where(User.email == email)
        ).scalar_one_or_none()
        if existing_user:
            form.email.errors.append("An account with that email already exists.")
        else:
            user = User(name=form.name.data.strip(), email=email)
            user.set_password(form.password.data)
            seed_categories(user)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Your account is ready. Welcome to your tracker.", "success")
            return redirect(url_for("main.dashboard"))

    return render_template("auth/register.html", form=form)


@auth_bp.post("/logout")
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
