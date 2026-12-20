# QuizMaster

A Kahoot-inspired Django starter project with:
- Manual quiz creation and multiple-choice questions
- Optional AI quiz generation workflow (requires an API key)
- Tajik, Russian and English quiz language settings
- Accounts, dashboard, quiz library, favorites model
- Game PIN lobby, player nicknames and speed-based scoring
- Classic/team/solo/homework/challenge game mode fields
- Responsive Kahoot-inspired UI
- Django admin and SQLite for easy local setup

## Requirements
Python 3.10+ recommended.

## Fedora setup

```bash
sudo dnf install python3 python3-pip
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py makemigrations accounts quizzes games
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/

## AI setup (optional)
Install the OpenAI SDK:
```bash
pip install openai
```
Set `OPENAI_API_KEY` and optionally `OPENAI_MODEL` in `.env`, then restart Django.
Never commit `.env` or expose your API key in browser code.

## Important current scope
This is a runnable starter/MVP, not a finished commercial Kahoot clone. Live multiplayer currently uses standard Django requests and a lobby page; real-time synchronized gameplay needs a production ASGI deployment, Redis-backed Channels layer, WebSocket consumers, reconnection handling and load testing. Team mode, homework scheduling, challenges, polls/word clouds/sliders, PDF/XLSX report exports, social follows/chat, QR generation, media moderation and anti-cheat are represented as planned data/product extensions and are not all fully implemented in this first ZIP. External AI generation requires a paid or otherwise provisioned provider account/API key. Do not deploy publicly without security review, HTTPS, production secrets, database backups, rate limits and privacy controls.

## Notes
- SQLite is configured by default to make first run simple.
- Switch to PostgreSQL before production.
- For migrations after model changes, run `python manage.py makemigrations` and `python manage.py migrate`.
