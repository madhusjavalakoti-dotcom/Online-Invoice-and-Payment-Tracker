from flask_wtf import FlaskForm
from wtforms import (
    DateField,
    DecimalField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional, EqualTo


class LoginForm(FlaskForm):
    email = StringField("Email address", validators=[DataRequired(), Email(), Length(max=255)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign in")


class RegistrationForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField("Email address", validators=[DataRequired(), Email(), Length(max=255)])
    password = PasswordField(
        "Password", validators=[DataRequired(), Length(min=8, max=128)]
    )
    confirm_password = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create account")


class TransactionForm(FlaskForm):
    kind = SelectField(
        "Transaction type",
        choices=[
            ("payment", "Payment"),
            ("expense", "Expense"),
            ("income", "Income"),
        ],
        validators=[DataRequired()],
    )
    amount = DecimalField(
        "Amount",
        places=2,
        validators=[DataRequired(), NumberRange(min=0.01, max=9999999999.99)],
    )
    description = StringField("Description", validators=[DataRequired(), Length(max=200)])
    category_id = SelectField("Category", coerce=int, validators=[DataRequired()])
    occurred_at = DateField("Date", validators=[DataRequired()])
    due_date = DateField("Due date", validators=[Optional()])
    status = SelectField(
        "Status",
        choices=[
            ("paid", "Paid"),
            ("pending", "Pending"),
            ("failed", "Failed"),
        ],
        validators=[DataRequired()],
    )
    reference = StringField("Reference (optional)", validators=[Optional(), Length(max=100)])
    submit = SubmitField("Save transaction")


class ProfileForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField("Email address", validators=[DataRequired(), Email(), Length(max=255)])
    submit = SubmitField("Save profile")
