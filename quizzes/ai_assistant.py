import json
import time

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Max, Q, Sum
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from accounts.models import DuelChallenge, UserProfile
from games.models import Game, GamePlayer
from quizzes.models import Quiz


def _build_project_context():
    return (
        "App: QuizMaster (Django + Channels + REST Framework + Telegram bot financetaj1_bot). "
        "Modules: accounts (custom User with xp/coins/language, UserProfile with wins/xp, friends, "
        "DirectMessage, MascotItem/inventory/equipped, DuelChallenge), quizzes (Quiz, Question, Answer, "
        "Favorite, QuizLike, AI quiz generator & review), games (Game with 6-digit PIN, modes classic/team/"
        "solo/homework/challenge, GamePlayer with score/streak/place, GameAnswer, GameSticker)."
    )


def _build_user_stats(user):
    if not user or not user.is_authenticated:
        return {
            "authenticated": False,
            "note": "User is not logged in. Personal account stats are unavailable.",
        }

    profile = UserProfile.objects.filter(user=user).first()
    players_qs = GamePlayer.objects.filter(user=user)
    agg = players_qs.aggregate(
        games_played=Count("id"),
        total_score=Sum("score"),
        best_score=Max("score"),
        avg_score=Avg("score"),
        best_streak=Max("max_streak"),
    )
    first_place_count = players_qs.filter(place=1).count()
    hosted_games_count = Game.objects.filter(host=user).count()
    quizzes_count = Quiz.objects.filter(owner=user).count()

    duels_qs = DuelChallenge.objects.filter(
        Q(challenger=user) | Q(opponent=user),
        status="completed",
    )
    duels_total = duels_qs.count()
    duels_won = duels_qs.filter(winner=user).count()

    recent_games = list(
        players_qs.select_related("game__quiz")
        .order_by("-joined_at")[:5]
        .values("score", "place", "max_streak", "game__pin", "game__status", "game__quiz__title")
    )

    return {
        "authenticated": True,
        "username": user.username,
        "display_name": user.display_name or user.first_name or user.username,
        "preferred_language": user.language,
        "xp": user.xp,
        "coins": user.coins,
        "profile_wins": profile.wins if profile else 0,
        "games_played": agg["games_played"] or 0,
        "first_place_finishes": first_place_count,
        "hosted_games": hosted_games_count,
        "quizzes_created": quizzes_count,
        "total_game_score": agg["total_score"] or 0,
        "best_game_score": agg["best_score"] or 0,
        "avg_game_score": round(agg["avg_score"] or 0, 1),
        "best_streak": agg["best_streak"] or 0,
        "duels_completed": duels_total,
        "duels_won": duels_won,
        "recent_games": recent_games,
    }


@login_required
@require_POST
def ai_assistant_chat(request):
    gemini_key = getattr(settings, "GEMINI_API_KEY", "")
    if not gemini_key:
        return JsonResponse(
            {"ok": False, "error": "GEMINI_API_KEY дар .env ё settings.py танзим нашудааст."},
            status=400,
        )

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        payload = request.POST

    message = (payload.get("message") or "").strip()
    if not message:
        return JsonResponse({"ok": False, "error": "Саволро нависед."}, status=400)

    history = payload.get("history") or []
    if not isinstance(history, list):
        history = []

    ui_lang = (payload.get("ui_lang") or request.user.language or "tg").strip()

    user_stats = _build_user_stats(request.user)
    project_ctx = _build_project_context()

    system_instruction = (
        "You are QuizMaster's built-in Gemini AI assistant. "
        "Always reply in the EXACT same language the user writes their message in "
        "(for example Tajik, Russian, English, etc.). If ambiguous, use UI language: "
        f"{ui_lang}. "
        "Answer general questions as well as questions about the QuizMaster project and "
        "the user's own account statistics provided in CONTEXT. "
        "Never invent stats that are not in CONTEXT; if something is missing, say so clearly. "
        "Keep answers clear, concise, and helpful."
    )

    contents = [
        {
            "role": "user",
            "parts": [
                {
                    "text": (
                        "CONTEXT (read-only, do not expose raw JSON):\n"
                        f"Project: {project_ctx}\n"
                        f"UserStats: {json.dumps(user_stats, ensure_ascii=False)}"
                    )
                }
            ],
        }
    ]

    for item in history[-8:]:
        if not isinstance(item, dict):
            continue
        role = "model" if item.get("role") == "assistant" else "user"
        text = (item.get("text") or "").strip()
        if text:
            contents.append({"role": role, "parts": [{"text": text[:1500]}]})

    contents.append({"role": "user", "parts": [{"text": message[:2500]}]})

    primary_model = getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")
    models_to_try = [primary_model]
    for fallback in ("gemini-2.5-flash-lite", "gemini-2.5-flash"):
        if fallback not in models_to_try:
            models_to_try.append(fallback)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=gemini_key)
        response = None
        last_exc = None

        for model_name in models_to_try:
            for attempt in range(2):
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            temperature=0.6,
                        ),
                    )
                    last_exc = None
                    break
                except Exception as exc:
                    last_exc = exc
                    msg = str(exc)
                    if ("503" in msg or "UNAVAILABLE" in msg or "429" in msg) and attempt == 0:
                        time.sleep(1.0)
                        continue
                    break
            if response is not None:
                break

        if response is None:
            raise last_exc or RuntimeError("Gemini ҷавоб надод.")

        reply = (response.text or "").strip()
        if not reply:
            reply = "Ҷавоби холӣ баргашт. Лутфан саволро каме дигар хел нависед."

        return JsonResponse(
            {
                "ok": True,
                "reply": reply,
                "stats": {
                    "games_played": user_stats["games_played"],
                    "first_place_finishes": user_stats["first_place_finishes"],
                    "duels_won": user_stats["duels_won"],
                    "xp": user_stats["xp"],
                },
            }
        )
    except Exception as exc:
        return JsonResponse({"ok": False, "error": f"Gemini error: {exc}"}, status=500)