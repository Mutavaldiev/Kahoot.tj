import secrets
import string
from django.conf import settings
from django.db import models
from quizzes.models import Answer, Question, Quiz


def make_pin():
    return "".join(secrets.choice(string.digits) for _ in range(6))


class Game(models.Model):
    MODES = [
        ("classic", "Classic"),
        ("team", "Team"),
        ("solo", "Solo"),
        ("homework", "Homework"),
        ("challenge", "Challenge"),
    ]
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="games")
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hosted_games"
    )
    pin = models.CharField(max_length=6, unique=True, default=make_pin)
    mode = models.CharField(max_length=12, choices=MODES, default="classic")
    status = models.CharField(max_length=12, default="lobby")  # lobby | playing | finished
    current_question_index = models.PositiveIntegerField(default=0)
    question_started_at = models.DateTimeField(null=True, blank=True)
    rewards_given = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.pin


class GamePlayer(models.Model):
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="players")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    nickname = models.CharField(max_length=40)
    avatar = models.CharField(max_length=20, default="🦊")
    score = models.PositiveIntegerField(default=0)
    current_streak = models.PositiveSmallIntegerField(default=0)
    max_streak = models.PositiveSmallIntegerField(default=0)
    place = models.PositiveSmallIntegerField(default=0)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("game", "nickname")


class GameAnswer(models.Model):
    player = models.ForeignKey(GamePlayer, on_delete=models.CASCADE, related_name="responses")
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    answer = models.ForeignKey(Answer, on_delete=models.SET_NULL, null=True, blank=True)
    text_answer = models.CharField(max_length=300, blank=True)
    is_correct = models.BooleanField(default=False)
    points = models.PositiveIntegerField(default=0)
    response_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("player", "question")


class GameSticker(models.Model):
    PHASE_CHOICES = [
        ("lobby", "Lobby"),
        ("playing", "Playing"),
    ]
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="stickers")
    player = models.ForeignKey(
        GamePlayer, on_delete=models.SET_NULL, null=True, blank=True, related_name="stickers"
    )
    sender_label = models.CharField(max_length=50)
    emoji = models.CharField(max_length=16)
    phase = models.CharField(max_length=10, choices=PHASE_CHOICES, default="playing")
    question_index = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.game.pin} {self.emoji} ({self.sender_label})"