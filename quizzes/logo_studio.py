import json
import re
import time

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from accounts.models import UserProfile

SAFE_SVG_TAG_RE = re.compile(r"<(script|iframe|object|embed|foreignObject)[^>]*>.*?</\1>", re.I | re.S)
EVENT_ATTR_RE = re.compile(r"\s+on[a-z]+\s*=\s*(['\"]).*?\1", re.I | re.S)
JS_HREF_RE = re.compile(r"(href|xlink:href)\s*=\s*(['\"])\s*javascript:.*?\2", re.I | re.S)


def sanitize_svg(svg_text: str) -> str:
    if not svg_text:
        return ""
    cleaned = SAFE_SVG_TAG_RE.sub("", svg_text.strip())
    cleaned = EVENT_ATTR_RE.sub("", cleaned)
    cleaned = JS_HREF_RE.sub("", cleaned)
    match = re.search(r"<svg[\s\S]*?</svg>", cleaned, re.I)
    if not match:
        return ""
    svg = match.group(0)
    if "viewBox" not in svg:
        svg = svg.replace("<svg", '<svg viewBox="0 0 120 120"', 1)
    return svg


def _build_diverse_logos(prompt: str, batch_index: int, count: int = 10):
    label = (prompt or "QuizMaster").strip()
    short_label = label[:28]

    concepts = [
        ("Rotating Orbit Ring", "#6546f5", "#06b6d4",
         '<circle cx="60" cy="60" r="42" fill="none" stroke="url(#{g})" stroke-width="5" stroke-dasharray="22 12"><animateTransform attributeName="transform" type="rotate" from="0 60 60" to="360 60 60" dur="6s" repeatCount="indefinite"/></circle><circle cx="60" cy="60" r="16" fill="url(#{g})"><animate attributeName="r" values="13;20;13" dur="2.2s" repeatCount="indefinite"/></circle>'),
        ("Lightning Bolt Pulse", "#f59e0b", "#ef4444",
         '<path d="M68 14 L30 66 H58 L50 106 L92 52 H62 Z" fill="url(#{g})"><animateTransform attributeName="transform" type="scale" values="0.95;1.06;0.95" additive="sum" dur="1.8s" repeatCount="indefinite"/></path>'),
        ("Expanding Radar Waves", "#10b981", "#0ea5e9",
         '<circle cx="60" cy="60" r="14" fill="url(#{g})"/><circle cx="60" cy="60" r="26" fill="none" stroke="url(#{g})" stroke-width="4"><animate attributeName="r" values="18;44" dur="2.4s" repeatCount="indefinite"/><animate attributeName="opacity" values="1;0" dur="2.4s" repeatCount="indefinite"/></circle><circle cx="60" cy="60" r="38" fill="none" stroke="url(#{g})" stroke-width="3" opacity="0.5"/>'),
        ("Spinning Starburst", "#ec4899", "#8b5cf6",
         '<g transform="translate(60 60)"><path d="M0-42 L11-13 L42-13 L17 6 L27 36 L0 18 L-27 36 L-17 6 L-42-13 L-11-13 Z" fill="url(#{g})"><animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="11s" repeatCount="indefinite"/></path></g>'),
        ("Floating Book & Flame", "#2563eb", "#38bdf8",
         '<path d="M24 78 Q60 64 96 78 V94 Q60 80 24 94 Z" fill="url(#{g})"/><path d="M60 18 C74 34 76 50 60 64 C44 50 46 34 60 18 Z" fill="url(#{g})"><animateTransform attributeName="transform" type="translate" values="0,0;0,-6;0,0" dur="2s" repeatCount="indefinite"/></path>'),
        ("Morphing Hexagon Core", "#14b8a6", "#6366f1",
         '<polygon points="60,14 99,37 99,83 60,106 21,83 21,37" fill="none" stroke="url(#{g})" stroke-width="7"><animateTransform attributeName="transform" type="rotate" from="360 60 60" to="0 60 60" dur="9s" repeatCount="indefinite"/></polygon><rect x="44" y="44" width="32" height="32" rx="8" fill="url(#{g})"/>'),
        ("Double Pendulum Arcs", "#f97316", "#e11d48",
         '<path d="M20 60 A40 40 0 0 1 100 60" fill="none" stroke="url(#{g})" stroke-width="9" stroke-linecap="round"><animateTransform attributeName="transform" type="rotate" from="-25 60 60" to="25 60 60" dur="2.5s" repeatCount="indefinite"/></path><circle cx="60" cy="78" r="14" fill="url(#{g})"/>'),
        ("Rocket Launch Trail", "#7c3aed", "#f43f5e",
         '<path d="M60 16 C78 36 78 66 60 92 C42 66 42 36 60 16 Z" fill="url(#{g})"><animateTransform attributeName="transform" type="translate" values="0,4;0,-6;0,4" dur="1.7s" repeatCount="indefinite"/></path><circle cx="60" cy="50" r="9" fill="#ffffff"/>'),
        ("Infinity Wave Loop", "#06b6d4", "#22c55e",
         '<path d="M24 60 C24 34 52 34 60 60 C68 86 96 86 96 60 C96 34 68 34 60 60 C52 86 24 86 24 60 Z" fill="none" stroke="url(#{g})" stroke-width="8" stroke-dasharray="160 40"><animate attributeName="stroke-dashoffset" from="0" to="200" dur="3.2s" repeatCount="indefinite"/></path>'),
        ("Crown Check Badge", "#eab308", "#6546f5",
         '<path d="M20 82 L28 34 L48 56 L60 24 L72 56 L92 34 L100 82 Z" fill="url(#{g})"><animate attributeName="opacity" values="0.75;1;0.75" dur="2.1s" repeatCount="indefinite"/></path><rect x="20" y="88" width="80" height="10" rx="5" fill="url(#{g})"/>'),
    ]

    items = []
    for i in range(count):
        base_title, c1, c2, shape_tpl = concepts[(i + batch_index * 3) % len(concepts)]
        # Shift colors slightly on subsequent batches so "More (+10)" feels genuinely fresh
        if batch_index > 0:
            c1, c2 = c2, c1
        gid = f"qm_svg_{batch_index}_{i}_{int(time.time() * 1000) % 10000}"
        inner = shape_tpl.format(g=gid)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" class="qm-anim-logo">'
            f'<defs><linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="100%">'
            f'<stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/>'
            f'</linearGradient></defs>{inner}</svg>'
        )
        items.append({
            "id": f"batch{batch_index}_logo{i+1}",
            "title": f"{base_title} · {short_label}",
            "svg": svg,
        })
    return items


@login_required
def logo_studio_page(request):
    profile = UserProfile.objects.filter(user=request.user).first()
    active_svg = request.session.get("active_logo_svg", "")
    return render(
        request,
        "quizzes/logo_studio.html",
        {
            "active_logo_svg": active_svg,
            "profile_wins": profile.wins if profile else 0,
        },
    )


@login_required
@require_POST
def logo_studio_generate(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        payload = request.POST

    prompt = (payload.get("prompt") or "QuizMaster").strip()[:220]
    style_hint = (payload.get("style") or "diverse animated vector").strip()[:80]
    batch_index = max(0, int(payload.get("batch_index") or 0))
    exclude_titles = payload.get("exclude_titles") or []

    gemini_key = getattr(settings, "GEMINI_API_KEY", "")
    primary_model = getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")

    logos = []
    used_fallback = False

    if gemini_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=gemini_key)
            ai_prompt = (
                f"Generate 10 COMPLETELY DIFFERENT animated SVG logos for a quiz/learning platform named QuizMaster. "
                f"User input: {prompt}. Style hint: {style_hint}. Batch: {batch_index + 1}. "
                f"CRITICAL DIVERSITY RULES: Every single one of the 10 logos MUST have a totally different silhouette/concept "
                f"(e.g., orbit ring, lightning bolt, radar wave, starburst, book+flame, hexagon, pendulum, rocket, infinity loop, crown/badge). "
                f"Do NOT put all 10 inside dark rounded squares with the same letter M! "
                f"Do NOT repeat: {', '.join(str(x) for x in exclude_titles[:15])}. "
                "Each SVG must have viewBox='0 0 120 120', gradients, and SMIL animations (<animateTransform> or <animate>). "
                "No <script>, no external images. "
                'Return JSON: {"logos":[{"title":"...","svg":"<svg ...>...</svg>"}]}'
            )
            response = None
            for model_name in [primary_model, "gemini-2.5-flash-lite"]:
                for attempt in range(2):
                    try:
                        response = client.models.generate_content(
                            model=model_name,
                            contents=ai_prompt,
                            config=types.GenerateContentConfig(
                                system_instruction="You design 10 visually distinct animated SVG logos. Return valid JSON only.",
                                response_mime_type="application/json",
                            ),
                        )
                        break
                    except Exception as exc:
                        if ("503" in str(exc) or "429" in str(exc)) and attempt == 0:
                            time.sleep(1.0)
                            continue
                        response = None
                        break
                if response is not None:
                    break

            if response and response.text:
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", response.text.strip(), flags=re.MULTILINE)
                data = json.loads(raw)
                for idx, item in enumerate(data.get("logos", [])[:10]):
                    safe = sanitize_svg(str(item.get("svg", "")))
                    if safe:
                        logos.append({
                            "id": f"ai_{batch_index}_{idx+1}",
                            "title": str(item.get("title") or f"AI Logo #{batch_index*10+idx+1}")[:50],
                            "svg": safe,
                        })
        except Exception:
            logos = []

    if len(logos) < 10:
        used_fallback = True
        fallback = _build_diverse_logos(prompt, batch_index, 10)
        existing_ids = {x["id"] for x in logos}
        for fb in fallback:
            if len(logos) >= 10:
                break
            if fb["id"] not in existing_ids:
                logos.append(fb)

    return JsonResponse({"ok": True, "logos": logos[:10], "batch_index": batch_index, "fallback": used_fallback})


@login_required
@require_POST
def logo_studio_select(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        payload = request.POST

    svg = sanitize_svg(str(payload.get("svg") or ""))
    if not svg:
        return JsonResponse({"ok": False, "error": "SVG нодуруст аст."}, status=400)

    request.session["active_logo_svg"] = svg
    return JsonResponse({"ok": True, "svg": svg})