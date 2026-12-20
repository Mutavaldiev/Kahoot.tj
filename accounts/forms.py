from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from .models import UserProfile

User = get_user_model()


class SignUpForm(UserCreationForm):
    email = forms.EmailField()

    class Meta:
        model = User
        fields = ("username", "display_name", "email", "language", "password1", "password2")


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