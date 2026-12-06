"""Account forms. The built-in User stores the lowercased email as both username and email."""

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.db import IntegrityError, transaction

# User.username holds the email, so an email cannot be longer than that column.
EMAIL_MAX_LENGTH = 150

DUPLICATE_EMAIL = "An account with this email already exists."
PASSWORD_MISMATCH = "The passwords do not match."
INVALID_LOGIN = "The email or password is incorrect."

# templates/form_fields.html gives the block of form-wide errors this id.
FORM_ERRORS_ID = "form-errors"


def normalise_email(value):
    return (value or "").strip().lower()


class DescribedErrorsMixin:
    """Point every input at a form-wide error, as well as at its own, so screen readers announce both.

    Django already sets aria-describedby to "<id>_error" for a field's own errors,
    but it skips the form-wide error a failed login produces.
    """

    def full_clean(self):
        super().full_clean()
        if not self.non_field_errors():
            return
        for name, field in self.fields.items():
            bound = self[name]
            ids = [FORM_ERRORS_ID]
            if bound.errors:
                ids.append(f"{bound.auto_id}_error")
            field.widget.attrs["aria-describedby"] = " ".join(ids)


class SignupForm(DescribedErrorsMixin, forms.Form):
    email = forms.EmailField(label="Email", max_length=EMAIL_MAX_LENGTH)
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_email(self):
        email = normalise_email(self.cleaned_data["email"])
        User = get_user_model()
        if (
            User.objects.filter(username__iexact=email).exists()
            or User.objects.filter(email__iexact=email).exists()
        ):
            raise forms.ValidationError(DUPLICATE_EMAIL, code="duplicate_email")
        return email

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", forms.ValidationError(PASSWORD_MISMATCH, code="password_mismatch"))
        elif password1:
            email = cleaned.get("email", "")
            candidate = get_user_model()(username=email, email=email)
            try:
                password_validation.validate_password(password1, candidate)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned

    def save(self):
        """Create the account, or raise a form error and leave no row behind."""
        email = self.cleaned_data["email"]
        try:
            with transaction.atomic():
                return get_user_model().objects.create_user(
                    username=email, email=email, password=self.cleaned_data["password1"]
                )
        except IntegrityError:
            # Another request created the same email between validation and save.
            self.add_error("email", forms.ValidationError(DUPLICATE_EMAIL, code="duplicate_email"))
            return None


class LoginForm(DescribedErrorsMixin, AuthenticationForm):
    """Email and password. One message for every failed attempt, so it does not reveal which emails exist."""

    username = forms.EmailField(
        label="Email",
        max_length=EMAIL_MAX_LENGTH,
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )
    error_messages = {
        "invalid_login": INVALID_LOGIN,
        "inactive": INVALID_LOGIN,
    }

    def clean_username(self):
        return normalise_email(self.cleaned_data.get("username"))
