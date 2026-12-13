from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from extensions import bcrypt, db
from forms import LoginForm, RegistrationForm
from models import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = RegistrationForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if db.session.scalar(db.select(User.id).where(User.email == email)):
            form.email.errors.append("An account with this email already exists.")
        else:
            user = User(
                full_name=form.full_name.data.strip(),
                email=email,
                phone=form.phone.data,
                password_hash=bcrypt.generate_password_hash(form.password.data).decode("utf-8"),
            )
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                form.email.errors.append("An account with this email already exists.")
            else:
                flash("Your account is ready. Sign in to continue.", "success")
                return redirect(url_for("auth.login"))
    return render_template("register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.scalar(db.select(User).where(User.email == email))
        if user and user.is_active and bcrypt.check_password_hash(
            user.password_hash, form.password.data
        ):
            login_user(user, remember=form.remember.data, fresh=True)
            return redirect(url_for("main.dashboard"))
        flash("The email or password was not recognized.", "danger")
    return render_template("login.html", form=form)


@auth_bp.post("/logout")
def logout():
    if current_user.is_authenticated:
        logout_user()
    return redirect(url_for("main.index"))
