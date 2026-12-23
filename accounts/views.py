from django.apps import apps
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from games.models import Game, GamePlayer
from quizzes.models import Quiz
from .forms import (
    CustomPasswordChangeForm,
    EmailLoginForm,
    ProfileUpdateForm,
    SignUpForm,
)
from .models import (
    DirectMessage,
    DuelChallenge,
    FriendRequest,
    GameInvite,
    MascotItem,
    UserMascotEquipped,
    UserMascotInventory,
    UserProfile,
)

User = get_user_model()


def _oauth_enabled(provider: str) -> bool:
    if not apps.is_installed("allauth.socialaccount"):
        return False
    SocialApp = apps.get_model("socialaccount", "SocialApp")
    return SocialApp.objects.filter(provider=provider).exists()


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        raw_login = (request.POST.get("username") or "").strip()
        if "@" in raw_login:
            matched = User.objects.filter(email__iexact=raw_login, is_deleted=False).first()
            if matched:
                post_data = request.POST.copy()
                post_data["username"] = matched.username
                form = EmailLoginForm(request, data=post_data)
            else:
                form = EmailLoginForm(request, data=request.POST)
        else:
            form = EmailLoginForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            if user.is_deleted:
                messages.error(request, "Ин аккаунт бо Soft Delete хомӯш шудааст. Барои барқарорсозӣ бо админ тамос гиред.")
                return redirect("login")
            login(request, user)
            if not form.cleaned_data.get("remember_me"):
                request.session.set_expiry(0)
            return redirect(request.POST.get("next") or "dashboard")
    else:
        form = EmailLoginForm(request)

    return render(
        request,
        "accounts/login.html",
        {
            "form": form,
            "next": request.GET.get("next", ""),
            "oauth": {
                "google": _oauth_enabled("google"),
                "facebook": _oauth_enabled("facebook"),
                "github": _oauth_enabled("github"),
            },
        },
    )


def signup(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, f"Хуш омадед! Username шумо: @{user.username}")
            return redirect("dashboard")
    else:
        form = SignUpForm()

    return render(
        request,
        "accounts/signup.html",
        {
            "form": form,
            "oauth": {
                "google": _oauth_enabled("google"),
                "facebook": _oauth_enabled("facebook"),
                "github": _oauth_enabled("github"),
            },
        },
    )


@login_required
@require_POST
def soft_delete_account(request):
    user = request.user
    logout(request)
    user.soft_delete(actor=user)
    messages.info(request, "Аккаунти шумо ба таври муваққат (Soft Delete) пӯшида шуд.")
    return redirect("login")


@login_required
@require_POST
def hard_delete_account(request):
    user = request.user
    confirm = (request.POST.get("confirm_word") or "").strip().upper()
    if confirm != "DELETE":
        messages.error(request, "Барои пурра нест кардан (Hard Delete) калимаи DELETE-ро нависед.")
        return redirect("profile")
    logout(request)
    user.delete()
    messages.warning(request, "Аккаунти шумо пурра (Hard Delete) аз база нест карда шуд.")
    return redirect("signup")


@user_passes_test(lambda u: u.is_superuser)
@require_POST
def restore_user_account(request, user_id):
    target = get_object_or_404(User, id=user_id)
    target.restore()
    messages.success(request, f"Аккаунти @{target.username} барқарор шуд.")
    return redirect("staff_panel")


@login_required
def dashboard(request):
    return render(
        request,
        "accounts/dashboard.html",
        {
            "my_quizzes": Quiz.objects.filter(owner=request.user).order_by("-created_at")[:6],
            "wins": GamePlayer.objects.filter(user=request.user, place=1).count(),
            "players": User.objects.filter(is_deleted=False).exclude(pk=request.user.pk).order_by("-xp")[:8],
        },
    )


@user_passes_test(lambda u: u.is_superuser)
def staff_panel(request):
    users = User.objects.order_by("is_deleted", "-is_superuser", "username")
    return render(
        request,
        "accounts/staff_panel.html",
        {
            "users": users,
            "quizzes_count": Quiz.objects.count(),
            "games_count": Game.objects.count(),
        },
    )


@user_passes_test(lambda u: u.is_superuser)
@require_POST
def toggle_superuser(request, user_id):
    target = get_object_or_404(User, id=user_id)
    if target.id != request.user.id:
        target.is_superuser = not target.is_superuser
        target.is_staff = target.is_superuser
        target.save(update_fields=["is_superuser", "is_staff"])
    return redirect("staff_panel")


@login_required
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    equipped, _ = UserMascotEquipped.objects.get_or_create(user=request.user)

    profile_form = ProfileUpdateForm(instance=profile, user=request.user)
    password_form = CustomPasswordChangeForm(user=request.user)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "profile":
            profile_form = ProfileUpdateForm(
                request.POST, request.FILES, instance=profile, user=request.user
            )
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, "Профил бомуваффақият навсозӣ шуд.")
                return redirect("profile")
        elif action == "password":
            password_form = CustomPasswordChangeForm(user=request.user, data=request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Парол бомуваффақият иваз шуд.")
                return redirect("profile")

    best_games = (
        GamePlayer.objects.filter(user=request.user)
        .select_related("game", "game__quiz")
        .order_by("-score", "-game__created_at")[:10]
    )

    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile,
            "equipped": equipped,
            "profile_form": profile_form,
            "password_form": password_form,
            "best_games": best_games,
        },
    )


def _get_friends_list(user):
    accepted = FriendRequest.objects.filter(
        Q(from_user=user) | Q(to_user=user),
        status="accepted",
    ).select_related("from_user", "to_user")
    return [
        fr.to_user if fr.from_user_id == user.id else fr.from_user
        for fr in accepted
    ]


def _are_friends(user_a, user_b):
    if user_a.id == user_b.id:
        return False
    return FriendRequest.objects.filter(
        Q(from_user=user_a, to_user=user_b, status="accepted")
        | Q(from_user=user_b, to_user=user_a, status="accepted")
    ).exists()


@login_required
def friends_view(request):
    q = request.GET.get("q", "").strip()
    search_results = []
    if q:
        search_results = list(
            User.objects.filter(is_deleted=False)
            .filter(Q(username__icontains=q) | Q(first_name__icontains=q))
            .exclude(id=request.user.id)
            .select_related("profile")[:20]
        )

    incoming = FriendRequest.objects.filter(to_user=request.user, status="pending").select_related("from_user", "from_user__profile")
    outgoing = FriendRequest.objects.filter(from_user=request.user, status="pending").select_related("to_user", "to_user__profile")
    friends = [u for u in _get_friends_list(request.user) if not u.is_deleted]
    friend_ids = {u.id for u in friends}
    sent_ids = {fr.to_user_id for fr in outgoing}
    received_ids = {fr.from_user_id for fr in incoming}

    game_invites = GameInvite.objects.filter(
        to_user=request.user, accepted=False, game__status__in=["lobby", "playing"]
    ).select_related("game", "game__quiz", "from_user")

    return render(
        request,
        "accounts/friends.html",
        {
            "q": q,
            "search_results": search_results,
            "incoming": incoming,
            "outgoing": outgoing,
            "friends": friends,
            "friend_ids": friend_ids,
            "sent_ids": sent_ids,
            "received_ids": received_ids,
            "game_invites": game_invites,
        },
    )


@login_required
def chat_view(request, username):
    partner = get_object_or_404(User, username=username, is_deleted=False)
    if partner.id == request.user.id:
        messages.error(request, "Бо худатон чат кушода намешавад.")
        return redirect("friends")
    if not _are_friends(request.user, partner):
        messages.error(request, "Танҳо бо дӯстон чат кардан мумкин аст.")
        return redirect("public_profile", username=partner.username)

    if request.method == "POST":
        body = (request.POST.get("body") or "").strip()
        if not body:
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"ok": False, "error": "Паём холӣ аст."}, status=400)
            messages.error(request, "Паём холӣ аст.")
            return redirect("friend_chat", username=partner.username)
        msg = DirectMessage.objects.create(sender=request.user, recipient=partner, body=body)
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {
                    "ok": True,
                    "message": {
                        "id": msg.id,
                        "sender_id": msg.sender_id,
                        "body": msg.body,
                        "created_at": msg.created_at.strftime("%H:%M"),
                    },
                }
            )
        return redirect("friend_chat", username=partner.username)

    thread = DirectMessage.objects.filter(
        Q(sender=request.user, recipient=partner) | Q(sender=partner, recipient=request.user)
    ).select_related("sender", "recipient")
    thread.filter(sender=partner, recipient=request.user, is_read=False).update(is_read=True)

    return render(
        request,
        "accounts/friend_chat.html",
        {"partner": partner, "thread": thread, "friends": _get_friends_list(request.user)},
    )


@login_required
def chat_messages_json(request, username):
    partner = get_object_or_404(User, username=username, is_deleted=False)
    if not _are_friends(request.user, partner):
        return JsonResponse({"ok": False, "messages": []}, status=403)
    after_id = int(request.GET.get("after_id", "0") or 0)
    qs = DirectMessage.objects.filter(
        Q(sender=request.user, recipient=partner) | Q(sender=partner, recipient=request.user),
        id__gt=after_id,
    )
    qs.filter(sender=partner, recipient=request.user, is_read=False).update(is_read=True)
    return JsonResponse(
        {
            "ok": True,
            "messages": [
                {
                    "id": m.id,
                    "sender_id": m.sender_id,
                    "is_mine": m.sender_id == request.user.id,
                    "body": m.body,
                    "created_at": m.created_at.strftime("%H:%M"),
                }
                for m in qs
            ],
        }
    )


@login_required
@require_POST
def send_friend_request(request, user_id):
    target = get_object_or_404(User, id=user_id, is_deleted=False)
    if target.id == request.user.id:
        return redirect("friends")
    existing = FriendRequest.objects.filter(
        Q(from_user=request.user, to_user=target) | Q(from_user=target, to_user=request.user)
    ).first()
    if not existing:
        FriendRequest.objects.create(from_user=request.user, to_user=target, status="pending")
        messages.success(request, f"Friend request sent to {target.username}.")
    elif existing.status == "declined":
        existing.from_user = request.user
        existing.to_user = target
        existing.status = "pending"
        existing.save(update_fields=["from_user", "to_user", "status"])
        messages.success(request, f"Friend request sent again to {target.username}.")
    return redirect(request.META.get("HTTP_REFERER", "friends"))


@login_required
@require_POST
def respond_friend_request(request, req_id, action):
    fr = get_object_or_404(FriendRequest, id=req_id, to_user=request.user, status="pending")
    if action == "accept":
        fr.status = "accepted"
        fr.save(update_fields=["status"])
        messages.success(request, f"You and {fr.from_user.username} are now friends!")
    elif action == "decline":
        fr.status = "declined"
        fr.save(update_fields=["status"])
        messages.info(request, f"Request from {fr.from_user.username} declined.")
    return redirect("friends")


@login_required
def public_profile(request, username):
    target = get_object_or_404(User, username=username, is_deleted=False)
    profile, _ = UserProfile.objects.get_or_create(user=target)
    equipped, _ = UserMascotEquipped.objects.get_or_create(user=target)
    best_games = (
        GamePlayer.objects.filter(user=target)
        .select_related("game", "game__quiz")
        .order_by("-score", "-game__created_at")[:10]
    )
    relation = None
    if target.id != request.user.id:
        relation = FriendRequest.objects.filter(
            Q(from_user=request.user, to_user=target) | Q(from_user=target, to_user=request.user)
        ).first()
    return render(
        request,
        "accounts/public_profile.html",
        {"target": target, "profile": profile, "equipped": equipped, "best_games": best_games, "relation": relation},
    )


@login_required
@require_POST
def invite_friend_to_game(request, pin, user_id):
    game = get_object_or_404(Game, pin=pin)
    target = get_object_or_404(User, id=user_id, is_deleted=False)
    GameInvite.objects.update_or_create(
        game=game, to_user=target, defaults={"from_user": request.user, "accepted": False}
    )
    messages.success(request, f"Invited {target.username} to game #{game.pin}!")
    return redirect("game_lobby", pin=pin)


@login_required
def mascot_shop(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    equipped, _ = UserMascotEquipped.objects.get_or_create(user=request.user)
    items = MascotItem.objects.filter(is_active=True).order_by("category", "xp_price")
    owned_ids = set(UserMascotInventory.objects.filter(user=request.user).values_list("item_id", flat=True))

    if request.method == "POST":
        action = request.POST.get("action")
        item = get_object_or_404(MascotItem, id=request.POST.get("item_id"), is_active=True)
        if action == "buy":
            if item.id in owned_ids:
                messages.info(request, "Ин предмет аллакай дар шумо ҳаст.")
            else:
                with transaction.atomic():
                    if item.xp_price > 0:
                        updated_user = User.objects.filter(pk=request.user.pk, xp__gte=item.xp_price).update(
                            xp=F("xp") - item.xp_price
                        )
                        if not updated_user:
                            messages.error(request, "XP кофӣ нест.")
                            return redirect("mascot_shop")
                        UserProfile.objects.filter(pk=profile.pk, xp__gte=item.xp_price).update(
                            xp=F("xp") - item.xp_price
                        )
                    UserMascotInventory.objects.get_or_create(user=request.user, item=item)
                setattr(equipped, item.category, item)
                equipped.save()
                messages.success(request, f"{item.name} харида ва пӯшида шуд!")
        elif action == "equip":
            if item.id in owned_ids or item.xp_price == 0:
                setattr(equipped, item.category, item)
                equipped.save()
                messages.success(request, f"{item.name} пӯшида шуд.")
            else:
                messages.error(request, "Аввал бо XP харед.")
        elif action == "unequip":
            if item.category != "animal":
                setattr(equipped, item.category, None)
                equipped.save()
                messages.info(request, f"{item.name} гирифта шуд.")
        return redirect("mascot_shop")

    return render(
        request,
        "accounts/mascot_shop.html",
        {"profile": profile, "items": items, "owned_ids": owned_ids, "equipped": equipped},
    )


def _pick_duel_quiz(user):
    quiz = Quiz.objects.filter(owner=user).prefetch_related("questions").order_by("-created_at").first()
    if not quiz:
        quiz = Quiz.objects.filter(is_public=True).order_by("-plays", "-created_at").first()
    return quiz


@login_required
@require_POST
def send_duel_challenge(request, username):
    opponent = get_object_or_404(User, username=username, is_deleted=False)
    if opponent.id == request.user.id:
        messages.error(request, "Бо худатон дуэл карда намешавад.")
        return redirect("friends")
    if not _are_friends(request.user, opponent):
        messages.error(request, "Танҳо бо дӯстон дуэл фиристодан мумкин аст.")
        return redirect("public_profile", username=opponent.username)
    quiz = get_object_or_404(Quiz, id=request.POST.get("quiz_id")) if request.POST.get("quiz_id") else _pick_duel_quiz(request.user)
    if not quiz or not quiz.questions.exists():
        messages.error(request, "Барои дуэл квизи дорои савол лозим аст.")
        return redirect("friends")

    DuelChallenge.objects.create(challenger=request.user, opponent=opponent, quiz=quiz, status="pending")
    DirectMessage.objects.create(
        sender=request.user,
        recipient=opponent,
        body=f"⚔️ Дуэл 1 ба 1 барои квизи «{quiz.title}»! Дар саҳифаи Friends қабул кунед.",
    )
    messages.success(request, f"Даъвати дуэл ба @{opponent.username} фиристода шуд!")
    return redirect("friends")


@login_required
@require_POST
def respond_duel_challenge(request, duel_id, action):
    duel = get_object_or_404(
        DuelChallenge.objects.select_related("challenger", "opponent", "quiz", "game"),
        id=duel_id,
    )
    if request.user.id not in (duel.challenger_id, duel.opponent_id):
        return redirect("friends")
    if action == "decline" and request.user.id == duel.opponent_id and duel.status == "pending":
        duel.status = "declined"
        duel.save(update_fields=["status"])
        messages.info(request, "Дуэл рад карда шуд.")
        return redirect("friends")
    if action == "accept" and request.user.id == duel.opponent_id and duel.status == "pending":
        with transaction.atomic():
            now = timezone.now()
            game = Game.objects.create(
                quiz=duel.quiz,
                host=duel.challenger,
                mode="challenge",
                status="playing",
                started_at=now,
                current_question_index=0,
                question_started_at=now,
            )
            GamePlayer.objects.create(game=game, user=duel.challenger, nickname=duel.challenger.username, avatar=duel.challenger.avatar or "🦊")
            p2 = GamePlayer.objects.create(game=game, user=duel.opponent, nickname=duel.opponent.username, avatar=duel.opponent.avatar or "🐯")
            duel.game = game
            duel.status = "accepted"
            duel.save(update_fields=["game", "status"])
        request.session["player_id"] = p2.id
        return redirect("play_game", pin=game.pin)
    if action == "enter" and duel.game_id:
        player = GamePlayer.objects.filter(game=duel.game, user=request.user).first()
        if player:
            request.session["player_id"] = player.id
        return redirect("play_game", pin=duel.game.pin)
    return redirect("friends")