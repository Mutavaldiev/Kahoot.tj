### 2. `games/urls.py`
from django.urls import path
from . import views

urlpatterns = [
    path("join/", views.join_game, name="join_game"),
    path("host/<int:quiz_id>/", views.host_game, name="host_game"),
    path("leaderboard/", views.global_leaderboard, name="global_leaderboard"),
    path("<str:pin>/", views.game_lobby, name="game_lobby"),
    path("<str:pin>/start/", views.start_game, name="start_game"),
    path("<str:pin>/play/", views.play_game, name="play_game"),
    path("<str:pin>/answer/", views.submit_answer, name="submit_answer"),
    path("<str:pin>/state/", views.game_state, name="game_state"),
    path("<str:pin>/sticker/", views.send_sticker, name="send_sticker"),
]