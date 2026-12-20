from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/", views.profile_view, name="profile"),
    path("mascot-shop/", views.mascot_shop, name="mascot_shop"),
    path("friends/", views.friends_view, name="friends"),
    path("friends/chat/<str:username>/", views.chat_view, name="friend_chat"),
    path("friends/chat/<str:username>/poll/", views.chat_messages_json, name="friend_chat_poll"),
    path("friends/request/<int:user_id>/", views.send_friend_request, name="send_friend_request"),
    path("friends/respond/<int:req_id>/<str:action>/", views.respond_friend_request, name="respond_friend_request"),
    path("duel/send/<str:username>/", views.send_duel_challenge, name="send_duel_challenge"),
    path("duel/<int:duel_id>/<str:action>/", views.respond_duel_challenge, name="respond_duel_challenge"),
    path("u/<str:username>/", views.public_profile, name="public_profile"),
    path("invite/<str:pin>/<int:user_id>/", views.invite_friend_to_game, name="invite_friend_to_game"),
]