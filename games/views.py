from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Avg, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import DuelChallenge, FriendRequest
from quizzes.models import Answer, Question, Quiz
from .models import Game, GameAnswer, GamePlayer, GameSticker

User = get_user_model()

RESULT_PAUSE_SECONDS = 10

AVATAR_CATALOG = [
    {"emoji": "🦊", "key": "fox", "label": "Рӯбоҳ", "tier": "free", "accent": "#ff9f43"},
    {"emoji": "🐼", "key": "panda", "label": "Панда", "tier": "free", "accent": "#1f2430"},
    {"emoji": "🐯", "key": "tiger", "label": "Паланг", "tier": "free", "accent": "#fb923c"},
    {"emoji": "🦁", "key": "lion", "label": "Шер", "tier": "free", "accent": "#f59e0b"},
    {"emoji": "🐺", "key": "wolf", "label": "Гург", "tier": "free", "accent": "#64748b"},
    {"emoji": "🐨", "key": "koala", "label": "Коала", "tier": "free", "accent": "#94a3b8"},
    {"emoji": "🐸", "key": "frog", "label": "Қурбоқа", "tier": "free", "accent": "#22c55e"},
    {"emoji": "🐙", "key": "octopus", "label": "Ҳаштпо", "tier": "free", "accent": "#ef4444"},
    {"emoji": "🦄", "key": "unicorn", "label": "Единорог", "tier": "vip", "accent": "#ec4899"},
    {"emoji": "🐉", "key": "dragon", "label": "Аждаҳо", "tier": "vip", "accent": "#7c3aed"},
    {"emoji": "🦉", "key": "owl", "label": "Ҷуғз", "tier": "vip", "accent": "#a16207"},
    {"emoji": "🐧", "key": "penguin", "label": "Пингвин", "tier": "vip", "accent": "#0ea5e9"},
    {"emoji": "🐶", "key": "dog", "label": "Саг", "tier": "vip", "accent": "#b45309"},
    {"emoji": "🐷", "key": "pig", "label": "Хукча", "tier": "vip", "accent": "#f472b6"},
    {"emoji": "🫏", "key": "donkey", "label": "Хар", "tier": "vip", "accent": "#6b7280"},
]

STICKER_CATALOG = [
    {"emoji": "🔥", "label": "Оташ", "category": "reaction", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "😂", "label": "Ханда", "category": "reaction", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "👏", "label": "Қарсак", "category": "reaction", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "🤯", "label": "Ҳайрат", "category": "reaction", "phases": ["playing"], "vip": False},
    {"emoji": "❤️", "label": "Дӯстдорӣ", "category": "reaction", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "😎", "label": "Қаҳрамон", "category": "reaction", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "🎉", "label": "Ҷашн", "category": "reaction", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "💀", "label": "Тамом", "category": "reaction", "phases": ["playing"], "vip": False},
    {"emoji": "⚡", "label": "Суръат", "category": "hype", "phases": ["playing"], "vip": False},
    {"emoji": "🧠", "label": "Дониш", "category": "hype", "phases": ["playing"], "vip": False},
    {"emoji": "👑", "label": "Пешсаф", "category": "vip", "phases": ["lobby", "playing"], "vip": True},
    {"emoji": "🚀", "label": "Парвоз", "category": "vip", "phases": ["lobby", "playing"], "vip": True},
    {"emoji": "💎", "label": "Алмос", "category": "vip", "phases": ["playing"], "vip": True},
    {"emoji": "🤝", "label": "Даста", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "😼", "label": "Газабнок", "category": "social", "phases": ["lobby", "playing"], "vip": True},
    {"emoji": "😹", "label": "Хандаовар", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "🖕🏻", "label": "Бадбахти", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "🤏🏻", "label": "Хурд", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "👋🏻", "label": "Салом", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "🍌", "label": "Банан", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "🍑", "label": "Шафтолу", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "⏳", "label": "Вакт", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "🇹🇯", "label": "Тоҷикистон", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "👊🏻🫷🏻", "label": "Кашидан", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "🤝🏻", "label": "Мусови", "category": "social", "phases": ["lobby", "playing"], "vip": False},
    {"emoji": "👏🏻", "label": "Беҳтарин", "category": "social", "phases": ["lobby", "playing"], "vip": False},
]

AVATARS = [item["emoji"] for item in AVATAR_CATALOG]
STICKERS = [item["emoji"] for item in STICKER_CATALOG]
STICKER_MAP = {item["emoji"]: item for item in STICKER_CATALOG}


def _combo_multiplier(streak):
    return 1.5 if (streak or 0) >= 3 else 1.0


def _is_vip_user(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser or user.is_staff:
        return True
    xp = getattr(user, "xp", 0) or 0
    profile = getattr(user, "profile", None)
    profile_xp = getattr(profile, "xp", 0) or 0
    return max(xp, profile_xp) >= 500


def _available_stickers(request, phase):
    is_vip = _is_vip_user(request.user)
    result = []
    for item in STICKER_CATALOG:
        if phase not in item["phases"]:
            continue
        if item["vip"] and not is_vip:
            continue
        result.append(item)
    return result


def _questions(game):
    return list(game.quiz.questions.prefetch_related("answers").order_by("order"))


def _get_or_create_host_player(request, game):
    if not request.user.is_authenticated or request.user != game.host:
        return None
    session_key = f"player_id_{game.pin}"
    player = GamePlayer.objects.filter(id=request.session.get(session_key), game=game).first()
    if not player:
        player = GamePlayer.objects.filter(id=request.session.get("player_id"), game=game).first()
    if not player:
        player = GamePlayer.objects.filter(game=game, user=request.user).order_by("-id").first()
    if not player:
        nickname = (getattr(request.user, "display_name", "") or request.user.username or "Host")[:40]
        player, _ = GamePlayer.objects.get_or_create(
            game=game,
            nickname=nickname,
            defaults={"user": request.user, "avatar": "👑"},
        )
        if not player.user_id:
            player.user = request.user
            player.save(update_fields=["user"])
    request.session[session_key] = player.id
    request.session["player_id"] = player.id
    return player


def _get_session_player(request, game):
    session_key = f"player_id_{game.pin}"
    player = GamePlayer.objects.filter(id=request.session.get(session_key), game=game).first()
    if not player:
        player = GamePlayer.objects.filter(id=request.session.get("player_id"), game=game).first()
    if not player and request.user.is_authenticated:
        player = GamePlayer.objects.filter(game=game, user=request.user).order_by("-id").first()
    if player:
        request.session[session_key] = player.id
        request.session["player_id"] = player.id
    return player


def _finalize_rewards(game):
    with transaction.atomic():
        g = Game.objects.select_for_update().get(pk=game.pk)
        if g.status != "finished" or g.rewards_given:
            return
        players = list(g.players.order_by("-score", "joined_at"))
        if not players:
            g.rewards_given = True
            g.save(update_fields=["rewards_given"])
            return

        for idx, p in enumerate(players, start=1):
            p.place = idx
            p.save(update_fields=["place"])

        if g.mode == "challenge" and len(players) >= 2:
            def _avg_ms(p):
                val = p.responses.filter(is_correct=True).aggregate(avg=Avg("response_ms"))["avg"]
                return val if val is not None else 999999999

            p_a, p_b = players[0], players[1]
            if p_a.score == p_b.score:
                winner_player = p_a if _avg_ms(p_a) <= _avg_ms(p_b) else p_b
            else:
                winner_player = p_a

            duel = DuelChallenge.objects.filter(game=g).first()
            if duel and winner_player.user_id:
                duel.winner = winner_player.user
                duel.status = "completed"
                duel.save(update_fields=["winner", "status"])

            if winner_player.user_id:
                u = winner_player.user
                profile = getattr(u, "profile", None)
                if profile is not None:
                    profile.xp = (profile.xp or 0) + 25
                    profile.wins = (profile.wins or 0) + 1
                    profile.save(update_fields=["xp", "wins"])
                elif hasattr(u, "xp"):
                    u.xp = (u.xp or 0) + 25
                    u.save(update_fields=["xp"])

            g.rewards_given = True
            g.save(update_fields=["rewards_given"])
            return

        winner = players[0]
        xp_gain = 10 if len(players) >= 3 else 5

        if winner.user_id:
            u = winner.user
            profile = getattr(u, "profile", None)
            if profile is not None:
                profile.xp = (profile.xp or 0) + xp_gain
                profile.wins = (profile.wins or 0) + 1
                profile.save(update_fields=["xp", "wins"])
            elif hasattr(u, "xp"):
                u.xp = (u.xp or 0) + xp_gain
                if hasattr(u, "wins"):
                    u.wins = (u.wins or 0) + 1
                    u.save(update_fields=["xp", "wins"])
                else:
                    u.save(update_fields=["xp"])

        g.rewards_given = True
        g.save(update_fields=["rewards_given"])


def _sync_clock(game):
    if game.status != "playing":
        if game.status == "finished":
            _finalize_rewards(game)
        return game, []

    questions = _questions(game)
    if not questions:
        game.status = "finished"
        game.save(update_fields=["status"])
        _finalize_rewards(game)
        return game, questions

    if game.question_started_at is None:
        game.question_started_at = timezone.now()
        game.save(update_fields=["question_started_at"])

    changed = False
    while game.status == "playing" and game.current_question_index < len(questions):
        q = questions[game.current_question_index]
        limit = max(5, int(q.time_limit or 20))
        elapsed = (timezone.now() - game.question_started_at).total_seconds()
        if elapsed >= limit + RESULT_PAUSE_SECONDS:
            if game.current_question_index + 1 < len(questions):
                game.current_question_index += 1
                game.question_started_at = timezone.now()
                changed = True
            else:
                game.status = "finished"
                changed = True
                break
        else:
            break

    if changed:
        game.save(update_fields=["status", "current_question_index", "question_started_at"])
    if game.status == "finished":
        _finalize_rewards(game)
    return game, questions


def _breakdown(question):
    answers = list(question.answers.order_by("order"))[:4]
    all_ans = list(GameAnswer.objects.filter(question=question).select_related("answer"))
    return [
        {
            "slot": i,
            "id": a.id,
            "text": a.text,
            "is_correct": a.is_correct,
            "count": sum(1 for x in all_ans if x.answer_id == a.id),
        }
        for i, a in enumerate(answers)
    ]


@login_required
def host_game(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)
    game = Game.objects.create(
        quiz=quiz,
        host=request.user,
        mode=request.POST.get("mode", "classic"),
        status="lobby",
    )
    quiz.plays = F("plays") + 1
    quiz.save(update_fields=["plays"])
    _get_or_create_host_player(request, game)
    return redirect("game_lobby", pin=game.pin)


def join_game(request):
    error = None
    prefill_pin = request.GET.get("pin", "").strip()
    if request.method == "POST":
        pin = request.POST.get("pin", "").strip()
        nickname = request.POST.get("nickname", "").strip()[:40]
        avatar = request.POST.get("avatar", "🦊").strip()[:20]
        if avatar not in AVATARS:
            avatar = "🦊"
        game = Game.objects.filter(pin=pin, status__in=["lobby", "playing"]).first()
        if game and nickname:
            player, created = GamePlayer.objects.get_or_create(
                game=game,
                nickname=nickname,
                defaults={
                    "user": request.user if request.user.is_authenticated else None,
                    "avatar": avatar,
                },
            )
            if not created:
                player.avatar = avatar
                if request.user.is_authenticated and not player.user_id:
                    player.user = request.user
                player.save(update_fields=["avatar", "user"])
            request.session[f"player_id_{game.pin}"] = player.id
            request.session["player_id"] = player.id
            return redirect("play_game" if game.status == "playing" else "game_lobby", pin=pin)
        error = "PIN ё ном нодуруст аст ё бозӣ тамом шудааст."
    return render(
        request,
        "games/join.html",
        {"error": error, "avatars": AVATARS, "avatar_catalog": AVATAR_CATALOG, "prefill_pin": prefill_pin},
    )


def game_lobby(request, pin):
    game = get_object_or_404(Game, pin=pin)
    is_host = request.user.is_authenticated and request.user == game.host
    player = _get_or_create_host_player(request, game) if is_host else _get_session_player(request, game)
    join_url = request.build_absolute_uri(f"/games/join/?pin={game.pin}")

    friends = []
    if request.user.is_authenticated:
        accepted = FriendRequest.objects.filter(
            Q(from_user=request.user) | Q(to_user=request.user),
            status="accepted",
        ).select_related("from_user", "to_user")
        friends = [
            fr.to_user if fr.from_user_id == request.user.id else fr.from_user
            for fr in accepted
        ]

    last_sticker = game.stickers.filter(phase="lobby").order_by("-id").first()
    return render(
        request,
        "games/lobby.html",
        {
            "game": game,
            "is_host": is_host,
            "player": player,
            "players": game.players.order_by("joined_at"),
            "join_url": join_url,
            "friends": friends,
            "stickers": _available_stickers(request, "lobby"),
            "last_sticker_id": last_sticker.id if last_sticker else 0,
        },
    )


@login_required
@require_POST
def start_game(request, pin):
    game = get_object_or_404(Game, pin=pin, host=request.user)
    _get_or_create_host_player(request, game)
    now = timezone.now()
    game.status = "playing"
    game.started_at = now
    game.current_question_index = 0
    game.question_started_at = now
    game.rewards_given = False
    game.save(
        update_fields=[
            "status",
            "started_at",
            "current_question_index",
            "question_started_at",
            "rewards_given",
        ]
    )
    game.players.update(current_streak=0, max_streak=0)
    return redirect("play_game", pin=pin)


def play_game(request, pin):
    game = get_object_or_404(Game, pin=pin)
    game, questions = _sync_clock(game)

    is_host = request.user.is_authenticated and request.user == game.host
    player = _get_or_create_host_player(request, game) if is_host else _get_session_player(request, game)
    if not player:
        return redirect(f"/games/join/?pin={game.pin}")

    index = min(game.current_question_index, max(len(questions) - 1, 0))
    question = questions[index] if questions else None

    limit = max(5, int(question.time_limit or 20)) if question else 20
    elapsed = (
        max(0.0, (timezone.now() - game.question_started_at).total_seconds())
        if (game.status == "playing" and game.question_started_at)
        else 0.0
    )
    remaining = max(0, int(limit - elapsed))
    in_results = game.status == "playing" and elapsed >= limit
    results_remaining = (
        max(0, int((limit + RESULT_PAUSE_SECONDS) - elapsed)) if in_results else 0
    )

    existing = GameAnswer.objects.filter(player=player, question=question).first() if question else None
    answers = list(question.answers.order_by("order"))[:4] if question else []
    leaderboard = list(game.players.order_by("-score", "joined_at"))
    for p in leaderboard:
        p.combo_active = (p.current_streak or 0) >= 3
    last_sticker = game.stickers.order_by("-id").first()

    return render(
        request,
        "games/play.html",
        {
            "game": game,
            "is_host": is_host,
            "player": player,
            "player_combo_active": bool((player.current_streak or 0) >= 3),
            "question": question,
            "answers": answers,
            "existing_answer": existing,
            "index": index,
            "total": len(questions),
            "remaining": remaining,
            "in_results_phase": in_results,
            "results_remaining": results_remaining,
            "leaderboard": leaderboard,
            "stickers": _available_stickers(request, "playing"),
            "last_sticker_id": last_sticker.id if last_sticker else 0,
        },
    )


@require_POST
def submit_answer(request, pin):
    game = get_object_or_404(Game, pin=pin, status="playing")
    game, questions = _sync_clock(game)

    is_host = request.user.is_authenticated and request.user == game.host
    player = _get_or_create_host_player(request, game) if is_host else _get_session_player(request, game)
    if not player or not questions:
        return JsonResponse({"error": "forbidden"}, status=403)

    q = questions[min(game.current_question_index, len(questions) - 1)]
    limit = max(5, int(q.time_limit or 20))
    elapsed_sec = (
        max(0.0, (timezone.now() - game.question_started_at).total_seconds())
        if game.question_started_at
        else 0.0
    )

    if GameAnswer.objects.filter(player=player, question=q).exists():
        return JsonResponse({
            "ok": True,
            "locked": True,
            "score": player.score,
            "streak": player.current_streak,
            "combo_active": player.current_streak >= 3,
        })

    timeout_flag = request.POST.get("timeout") == "1" or elapsed_sec >= limit
    answer = None
    correct = False
    base_points = 0
    penalty = 0

    if timeout_flag or not request.POST.get("answer"):
        penalty = 250 if getattr(q, "points_enabled", True) else 0
    else:
        answer = get_object_or_404(Answer, id=request.POST.get("answer"), question=q)
        correct = answer.is_correct
        if correct:
            speed = max(0.0, 1.0 - min(elapsed_sec / limit, 1.0))
            base_points = (
                min(1000, round(500 + 500 * speed))
                if getattr(q, "points_enabled", True)
                else 500
            )

    with transaction.atomic():
        p = GamePlayer.objects.select_for_update().get(pk=player.pk)
        next_streak = (p.current_streak + 1) if correct else 0
        multiplier = _combo_multiplier(next_streak) if correct else 1.0
        final_points = round(base_points * multiplier) if correct else 0

        resp, created = GameAnswer.objects.get_or_create(
            player=p,
            question=q,
            defaults={
                "answer": answer,
                "text_answer": "TIMEOUT" if timeout_flag else "",
                "is_correct": correct,
                "points": final_points,
                "response_ms": int(elapsed_sec * 1000),
            },
        )
        if created:
            p.current_streak = next_streak
            p.max_streak = max(p.max_streak, next_streak)
            p.score = max(0, p.score + resp.points - penalty)
            p.save(update_fields=["current_streak", "max_streak", "score"])
        player = p

    return JsonResponse({
        "ok": True,
        "locked": True,
        "score": player.score,
        "streak": player.current_streak,
        "combo_active": player.current_streak >= 3,
    })


@require_POST
def send_sticker(request, pin):
    game = get_object_or_404(Game, pin=pin)
    is_host = request.user.is_authenticated and request.user == game.host
    player = _get_or_create_host_player(request, game) if is_host else _get_session_player(request, game)
    if not is_host and not player:
        return JsonResponse({"ok": False, "error": "forbidden"}, status=403)

    emoji = (request.POST.get("emoji") or "").strip()[:16]
    meta = STICKER_MAP.get(emoji)
    phase = "lobby" if game.status == "lobby" else "playing"
    if not meta or phase not in meta["phases"]:
        return JsonResponse({"ok": False, "error": "invalid_sticker"}, status=400)
    if meta["vip"] and not _is_vip_user(request.user):
        return JsonResponse({"ok": False, "error": "vip_required"}, status=403)

    q_index = int(request.POST.get("question_index", game.current_question_index) or 0)
    sender_label = (
        f"{player.avatar} {player.nickname}"
        if player
        else f"👑 {request.user.username}"
    )

    sticker = GameSticker.objects.create(
        game=game,
        player=player,
        sender_label=sender_label[:50],
        emoji=emoji,
        phase=phase,
        question_index=max(0, q_index),
    )
    return JsonResponse(
        {
            "ok": True,
            "sticker": {
                "id": sticker.id,
                "emoji": sticker.emoji,
                "sender": sticker.sender_label,
                "phase": sticker.phase,
                "question_index": sticker.question_index,
            },
        }
    )


def game_state(request, pin):
    game = get_object_or_404(Game, pin=pin)
    game, questions = _sync_clock(game)
    q = (
        questions[game.current_question_index]
        if (questions and game.status == "playing")
        else None
    )
    limit = max(5, int(q.time_limit or 20)) if q else 20
    elapsed = (
        max(0.0, (timezone.now() - game.question_started_at).total_seconds())
        if (game.status == "playing" and game.question_started_at)
        else 0.0
    )
    show_breakdown = game.status == "playing" and q is not None and elapsed >= limit

    after_sticker = int(request.GET.get("after_sticker", "0") or 0)
    sticker_qs = game.stickers.filter(id__gt=after_sticker)
    if game.status == "lobby":
        sticker_qs = sticker_qs.filter(phase="lobby")
    elif game.status == "playing":
        sticker_qs = sticker_qs.filter(
            phase="playing", question_index=game.current_question_index
        )

    stickers_data = [
        {
            "id": s.id,
            "emoji": s.emoji,
            "sender": s.sender_label,
            "phase": s.phase,
            "question_index": s.question_index,
        }
        for s in sticker_qs[:20]
    ]

    return JsonResponse({
        "status": game.status,
        "index": game.current_question_index,
        "total": len(questions),
        "remaining": max(0, int(limit - elapsed)),
        "show_breakdown": show_breakdown,
        "next_in": max(0, int((limit + RESULT_PAUSE_SECONDS) - elapsed)) if show_breakdown else 0,
        "breakdown": _breakdown(q) if show_breakdown else [],
        "players": [
            {
                "nickname": p.nickname,
                "avatar": p.avatar,
                "score": p.score,
                "streak": p.current_streak,
                "combo_active": p.current_streak >= 3,
            }
            for p in game.players.order_by("-score", "joined_at")
        ],
        "stickers": stickers_data,
    })


def global_leaderboard(request):
    all_players = list(
        GamePlayer.objects.select_related("game", "user").order_by(
            "-game__created_at", "-joined_at", "-id"
        )
    )

    latest_by_player = {}
    for p in all_players:
        if p.user_id:
            key = ("user", p.user_id)
        else:
            key = ("nick", (p.nickname or "").strip().lower())
        if key not in latest_by_player:
            latest_by_player[key] = p

    top_players = sorted(
        latest_by_player.values(),
        key=lambda p: (
            -p.score,
            -(p.game.created_at.timestamp() if p.game and p.game.created_at else 0),
            -p.id,
        ),
    )[:30]

    rows = []
    for idx, p in enumerate(top_players, start=1):
        prof = getattr(p.user, "profile", None) if p.user_id else None
        xp = getattr(prof, "xp", getattr(p.user, "xp", p.score)) if p.user_id else p.score
        wins = (
            getattr(prof, "wins", getattr(p.user, "wins", 1 if p.place == 1 else 0))
            if p.user_id
            else (1 if p.place == 1 else 0)
        )
        rows.append({
            "rank": idx,
            "avatar": p.avatar,
            "nickname": p.user.username if p.user_id else p.nickname,
            "score": p.score,
            "xp": xp,
            "wins": wins,
            "pin": p.game.pin,
        })

    return render(request, "games/leaderboard.html", {"rows": rows})


