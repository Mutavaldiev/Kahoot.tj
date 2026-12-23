from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone


class User(AbstractUser):
    display_name = models.CharField(max_length=60, blank=True)
    avatar = models.CharField(max_length=30, default="🦊")
    language = models.CharField(
        max_length=2,
        choices=[("tg", "Тоҷикӣ"), ("ru", "Русский"), ("en", "English")],
        default="tg",
    )
    xp = models.PositiveIntegerField(default=0)
    coins = models.PositiveIntegerField(default=0)
    bio = models.CharField(max_length=180, blank=True)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="deleted_users",
    )

    def soft_delete(self, actor=None):
        self.is_deleted = True
        self.is_active = False
        self.deleted_at = timezone.now()
        self.deleted_by = actor
        self.save(update_fields=["is_deleted", "is_active", "deleted_at", "deleted_by"])

    def restore(self):
        self.is_deleted = False
        self.is_active = True
        self.deleted_at = None
        self.deleted_by = None
        self.save(update_fields=["is_deleted", "is_active", "deleted_at", "deleted_by"])

    def __str__(self):
        return self.username


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)
    bio = models.CharField(max_length=200, blank=True)
    xp = models.PositiveIntegerField(default=0)
    wins = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"Profile({self.user_id})"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile_on_signup(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.get_or_create(user=instance)


class FriendRequest(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("declined", "Declined"),
    ]
    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_friend_requests",
    )
    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_friend_requests",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("from_user", "to_user")

    def __str__(self):
        return f"{self.from_user_id} -> {self.to_user_id} ({self.status})"


class GameInvite(models.Model):
    game = models.ForeignKey(
        "games.Game",
        on_delete=models.CASCADE,
        related_name="invites",
    )
    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_game_invites",
    )
    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_game_invites",
    )
    accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("game", "to_user")

    def __str__(self):
        return f"Invite {self.game_id} -> {self.to_user_id}"


class DirectMessage(models.Model):
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_direct_messages",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_direct_messages",
    )
    body = models.TextField(max_length=1500)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.sender_id} -> {self.recipient_id}: {self.body[:25]}"


class MascotItem(models.Model):
    CATEGORY_CHOICES = [
        ("animal", "Animal"),
        ("hat", "Hat"),
        ("outfit", "Outfit"),
        ("glasses", "Glasses"),
        ("hair", "Hair"),
    ]
    key = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    category = models.CharField(max_length=16, choices=CATEGORY_CHOICES)
    svg_part = models.TextField(blank=True)
    xp_price = models.PositiveIntegerField(default=0)
    is_premium = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.xp_price} XP)"


class UserMascotInventory(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mascot_items",
    )
    item = models.ForeignKey(MascotItem, on_delete=models.CASCADE)
    bought_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "item")

    def __str__(self):
        return f"{self.user_id} - {self.item_id}"


class UserMascotEquipped(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mascot_equipped",
    )
    animal = models.ForeignKey(
        MascotItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    hat = models.ForeignKey(
        MascotItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    outfit = models.ForeignKey(
        MascotItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    glasses = models.ForeignKey(
        MascotItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    hair = models.ForeignKey(
        MascotItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    def __str__(self):
        return f"Equipped({self.user_id})"


class DuelChallenge(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("declined", "Declined"),
        ("completed", "Completed"),
    ]
    challenger = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_duels",
    )
    opponent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_duels",
    )
    quiz = models.ForeignKey(
        "quizzes.Quiz",
        on_delete=models.CASCADE,
        related_name="duels",
    )
    game = models.OneToOneField(
        "games.Game",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="duel_challenge",
    )
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="won_duels",
    )
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Duel #{self.id}: {self.challenger_id} vs {self.opponent_id} ({self.status})"