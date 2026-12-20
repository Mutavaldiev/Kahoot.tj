from django import forms
from .models import Question, Quiz


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = [
            "title",
            "description",
            "language",
            "difficulty",
            "is_public",
            "is_draft",
        ]


class QuestionForm(forms.ModelForm):
    answer_a = forms.CharField(max_length=300, required=True)
    answer_b = forms.CharField(max_length=300, required=True)
    answer_c = forms.CharField(max_length=300, required=False)
    answer_d = forms.CharField(max_length=300, required=False)
    correct = forms.ChoiceField(
        choices=[("0", "A"), ("1", "B"), ("2", "C"), ("3", "D")],
        initial="0",
    )

    class Meta:
        model = Question
        fields = [
            "text",
            "time_limit",
            "explanation",
            "image",
            "points_enabled",
        ]