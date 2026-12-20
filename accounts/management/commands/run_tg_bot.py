import time
import urllib.parse
import urllib.request
import json

from django.conf import settings
from django.core.management.base import BaseCommand

from accounts.models import DuelChallenge
from games.models import Game


class Command(BaseCommand):
    help = "Run Telegram bot polling for QuizMaster"

    def api(self, method, payload=None):
        token = settings.TELEGRAM_BOT_TOKEN
        url = f"https://api.telegram.org/bot{token}/{method}"
        if payload is None:
            with urllib.request.urlopen(url, timeout=35) as resp:
                return json.loads(resp.read().decode())
        data = urllib.parse.urlencode(payload).encode()
        req = urllib.request.Request(url, data=data)
        with urllib.request.urlopen(req, timeout=35) as resp:
            return json.loads(resp.read().decode())

    def handle(self, *args, **options):
        if not settings.TELEGRAM_BOT_TOKEN:
            self.stderr.write("TELEGRAM_BOT_TOKEN дар settings.py / .env холӣ аст.")
            return

        offset = None
        self.stdout.write("QuizMaster Telegram bot started...")

        while True:
            try:
                params = {"timeout": 25}
                if offset is not None:
                    params["offset"] = offset
                query = urllib.parse.urlencode(params)
                res = self.api(f"getUpdates?{query}")
                for upd in res.get("result", []):
                    offset = upd["update_id"] + 1
                    msg = upd.get("message") or {}
                    chat_id = (msg.get("chat") or {}).get("id")
                    text = (msg.get("text") or "").strip()
                    if not chat_id or not text:
                        continue

                    if text.startswith("/start"):
                        parts = text.split(maxsplit=1)
                        base = settings.SITE_BASE_URL.rstrip("/")
                        if len(parts) == 2 and parts[1].startswith("pin_"):
                            pin = parts[1].replace("pin_", "")
                            link = f"{base}/games/join/?pin={pin}"
                            reply = f"🎮 Ворид шудан ба бозии PIN {pin}:\n{link}"
                        else:
                            reply = (
                                "⚡ Хуш омадед ба QuizMaster!\n"
                                "/lobby <PIN> — санҷидани ҳолати лоббӣ\n"
                                "/duels — дуэлҳои фаъол"
                            )
                        self.api("sendMessage", {"chat_id": chat_id, "text": reply})

                    elif text.startswith("/lobby"):
                        parts = text.split()
                        if len(parts) < 2:
                            self.api("sendMessage", {"chat_id": chat_id, "text": "Истифода: /lobby 559255"})
                            continue
                        pin = parts[1].strip()
                        game = Game.objects.filter(pin=pin).first()
                        if not game:
                            self.api("sendMessage", {"chat_id": chat_id, "text": "Бозӣ бо ин PIN ёфт нашуд."})
                            continue
                        count = game.players.count()
                        link = f"{settings.SITE_BASE_URL.rstrip('/')}/games/join/?pin={pin}"
                        self.api(
                            "sendMessage",
                            {
                                "chat_id": chat_id,
                                "text": f"Lobby #{pin} ({game.status}) · Бозигарон: {count}\n{link}",
                            },
                        )

                    elif text.startswith("/duels"):
                        duels = DuelChallenge.objects.filter(status__in=["pending", "accepted"])[:5]
                        if not duels:
                            reply = "Ҳоло дуэли фаъол нест."
                        else:
                            lines = [
                                f"⚔️ #{d.id}: {d.challenger.username} vs {d.opponent.username} ({d.status})"
                                for d in duels
                            ]
                            reply = "\n".join(lines)
                        self.api("sendMessage", {"chat_id": chat_id, "text": reply})

            except Exception as exc:
                self.stderr.write(f"Bot error: {exc}")
                time.sleep(3)