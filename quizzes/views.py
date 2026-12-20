import json
import re
import time

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import QuestionForm, QuizForm
from .models import Answer, Favorite, Question, Quiz, QuizLike


def home(request):
    if request.user.is_authenticated:
        quizzes = (
            Quiz.objects.filter(owner=request.user)
            .prefetch_related("questions")
            .annotate(qcount=Count("questions"))
            .order_by("-created_at")[:8]
        )
    else:
        quizzes = Quiz.objects.none()
    return render(request, "home.html", {"quizzes": quizzes})


@login_required
def create_quiz(request):
    if request.method == "POST":
        form = QuizForm(request.POST)
        if form.is_valid():
            quiz = form.save(commit=False)
            quiz.owner = request.user
            quiz.save()
            return redirect("add_question", quiz_id=quiz.id)
    else:
        form = QuizForm()
    return render(request, "quizzes/create.html", {"form": form})


@login_required
def add_question(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, owner=request.user)
    if request.method == "POST":
        form = QuestionForm(request.POST, request.FILES)
        if form.is_valid():
            q = form.save(commit=False)
            q.quiz = quiz
            q.order = quiz.questions.count()
            q.save()
            vals = [form.cleaned_data.get(f"answer_{x}") for x in "abcd"]
            correct = int(form.cleaned_data["correct"])
            for i, val in enumerate(vals):
                if val and val.strip():
                    Answer.objects.create(
                        question=q,
                        text=val.strip(),
                        is_correct=(i == correct),
                        order=i,
                    )
            return redirect("add_question", quiz_id=quiz.id)
    else:
        form = QuestionForm()
    return render(request, "quizzes/add_question.html", {"quiz": quiz, "form": form})


def detail(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)
    if not quiz.is_public and quiz.owner_id != getattr(request.user, "id", None):
        return redirect("home")
    return render(request, "quizzes/detail.html", {"quiz": quiz})


@login_required
@require_POST
def favorite(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)
    obj, created = Favorite.objects.get_or_create(user=request.user, quiz=quiz)
    if not created:
        obj.delete()
    return redirect("quiz_detail", quiz_id=quiz.id)


@login_required
@require_POST
def toggle_like(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)
    obj, created = QuizLike.objects.get_or_create(user=request.user, quiz=quiz)
    if not created:
        obj.delete()
    return JsonResponse({"liked": created, "count": quiz.likes.count()})


@login_required
def ai_generate(request):
    error = None
    if request.method == "POST":
        topic = request.POST.get("topic", "").strip()
        language = request.POST.get("language", "tg")
        raw_count = request.POST.get("count") or "5"
        try:
            count = max(1, min(20, int(raw_count)))
        except ValueError:
            count = 5
        difficulty = request.POST.get("difficulty", "medium")

        gemini_key = getattr(settings, "GEMINI_API_KEY", "")
        primary_model = getattr(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite")
        models_to_try = [primary_model]
        if "gemini-2.5-flash-lite" not in models_to_try:
            models_to_try.append("gemini-2.5-flash-lite")

        if not topic:
            error = "Мавзӯъро навис."
        elif not gemini_key:
            error = "AI ҳоло фаъол нест. Дар файли .env калиди GEMINI_API_KEY илова кун."
        else:
            try:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=gemini_key)
                prompt = (
                    f"Create {count} {difficulty} quiz questions "
                    f"in language {language} about: {topic}. "
                    'Return a JSON object with a key "questions" containing an array. '
                    "Each item: question, options (4 strings), "
                    "correct_index (0-3), explanation. "
                    "Do NOT put checkmarks (✓), answers, or hints inside question or options text."
                )

                response = None
                last_exc = None
                for model_name in models_to_try:
                    for attempt in range(3):
                        try:
                            response = client.models.generate_content(
                                model=model_name,
                                contents=prompt,
                                config=types.GenerateContentConfig(
                                    system_instruction="You create accurate educational quizzes. Return valid JSON only.",
                                    response_mime_type="application/json",
                                ),
                            )
                            last_exc = None
                            break
                        except Exception as exc:
                            last_exc = exc
                            msg = str(exc)
                            if ("503" in msg or "UNAVAILABLE" in msg) and attempt < 2:
                                time.sleep(1.5 * (attempt + 1))
                                continue
                            break
                    if response is not None:
                        break

                if response is None:
                    raise last_exc or RuntimeError("AI ҷавоб надод.")

                raw = (response.text or "{}").strip()
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE)
                data = json.loads(raw)
                generated = data.get("questions", data if isinstance(data, list) else [])
                if not generated:
                    raise ValueError("AI савол барнагардонд.")
                request.session["ai_quiz_draft"] = generated
                request.session["ai_quiz_meta"] = {
                    "topic": topic,
                    "language": language,
                    "difficulty": difficulty,
                }
                return redirect("ai_review")
            except Exception as exc:
                error = f"AI generation failed: {exc}"
    return render(request, "quizzes/ai_generate.html", {"error": error})


@login_required
def ai_review(request):
    questions = request.session.get("ai_quiz_draft")
    meta = request.session.get("ai_quiz_meta", {})
    if not questions:
        return redirect("ai_generate")
    if request.method == "POST":
        quiz = Quiz.objects.create(
            owner=request.user,
            title=(request.POST.get("title") or "").strip() or meta.get("topic", "AI Quiz"),
            language=meta.get("language", "tg"),
            difficulty=meta.get("difficulty", "medium"),
        )
        for i, item in enumerate(questions):
            q = Question.objects.create(
                quiz=quiz,
                text=item.get("question", ""),
                order=i,
                explanation=item.get("explanation", ""),
            )
            correct_idx = int(item.get("correct_index") or 0)
            for j, opt in enumerate(item.get("options", [])[:4]):
                Answer.objects.create(
                    question=q,
                    text=str(opt),
                    is_correct=(j == correct_idx),
                    order=j,
                )
        request.session.pop("ai_quiz_draft", None)
        request.session.pop("ai_quiz_meta", None)
        return redirect("quiz_detail", quiz_id=quiz.id)

    preview_questions = [
        {
            "question": item.get("question", ""),
            "options": [str(opt) for opt in item.get("options", [])[:4]],
        }
        for item in questions
    ]
    return render(
        request,
        "quizzes/ai_review.html",
        {"questions": preview_questions, "meta": meta},
    )