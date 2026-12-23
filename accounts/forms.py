import re
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from .models import UserProfile

User = get_user_model()


def build_unique_username(email: str) -> str:
    base = (email.split("@")[0] if "@" in email else email).lower()
    base = re.sub(r"[^a-z0-9_]+", "_", base).strip("_") or "user"
    base = base[:24]
    candidate = base
    counter = 1
    while User.objects.filter(username__iexact=candidate).exists():
        suffix = str(counter)
        candidate = f"{base[: 30 - len(suffix)]}{suffix}"
        counter += 1
    return candidate


class EmailLoginForm(AuthenticationForm):
    username = forms.CharField(label="Email ё Username")
    remember_me = forms.BooleanField(required=False, initial=True, label="Маро дар хотир дор")


class SignUpForm(forms.ModelForm):
    email = forms.EmailField(required=True, label="Email")
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        min_length=6,
        label="Парол",
    )

    class Meta:
        model = User
        fields = ("email", "password")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email, is_deleted=False).exists():
            raise forms.ValidationError("Ин email аллакай бақайд гирифта шудааст.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        email = self.cleaned_data["email"].strip().lower()
        username = build_unique_username(email)
        user.email = email
        user.username = username
        user.display_name = email.split("@")[0]
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class ProfileUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=False, label="Ном")
    username = forms.CharField(max_length=150, required=True, label="Username")

    class Meta:
        model = UserProfile
        fields = ["avatar", "bio"]
        labels = {
            "avatar": "Сурати профил",
            "bio": "Дар бораи худ",
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user")
        super().__init__(*args, **kwargs)
        self.fields["first_name"].initial = self.user.first_name
        self.fields["username"].initial = self.user.username

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username=username).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError("Ин username аллакай банд аст.")
        return username

    def save(self, commit=True):
        profile = super().save(commit=False)
        self.user.first_name = self.cleaned_data["first_name"].strip()
        self.user.username = self.cleaned_data["username"].strip()
        if commit:
            self.user.save(update_fields=["first_name", "username"])
            profile.save()
        return profile


class CustomPasswordChangeForm(PasswordChangeForm):
    pass