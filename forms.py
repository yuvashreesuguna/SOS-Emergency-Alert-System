import re

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, PasswordField, StringField, SubmitField
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)


def validate_phone(form, field):
    normalized = re.sub(r"[\s().-]", "", field.data or "")
    if not re.fullmatch(r"\+[1-9]\d{7,14}", normalized):
        raise ValidationError("Enter a valid phone number in international format.")
    field.data = normalized


def validate_password_bytes(form, field):
    if len(field.data.encode("utf-8")) > 72:
        raise ValidationError("Password must be no more than 72 UTF-8 bytes.")


class RegistrationForm(FlaskForm):
    full_name = StringField("Full name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=254)])
    phone = StringField("Mobile number", validators=[DataRequired(), validate_phone])
    password = PasswordField(
        "Password", validators=[DataRequired(), Length(min=10), validate_password_bytes]
    )
    confirm_password = PasswordField(
        "Confirm password", validators=[DataRequired(), EqualTo("password")]
    )
    submit = SubmitField("Create account")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=254)])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Remember me")
    submit = SubmitField("Sign in")


class ContactForm(FlaskForm):
    contact_name = StringField("Contact name", validators=[DataRequired(), Length(max=120)])
    relationship = StringField("Relationship", validators=[DataRequired(), Length(max=80)])
    phone = StringField("Mobile number", validators=[DataRequired(), validate_phone])
    email = StringField("Email (optional)", validators=[Optional(), Email(), Length(max=254)])
    priority = IntegerField(
        "Priority", validators=[DataRequired(), NumberRange(min=1, max=10)], default=1
    )
    submit = SubmitField("Save contact")
