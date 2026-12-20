from django.urls import path
from . import views
<<<<<<< HEAD
=======
from . import logo_studio
from . import views, ai_assistant
>>>>>>> 1a8efa4 (first commit)

urlpatterns = [
    path("create/", views.create_quiz, name="create_quiz"),
    path("<int:quiz_id>/", views.detail, name="quiz_detail"),
    path("<int:quiz_id>/question/", views.add_question, name="add_question"),
    path("<int:quiz_id>/favorite/", views.favorite, name="favorite"),
    path("<int:quiz_id>/like/", views.toggle_like, name="toggle_like"),
    path("ai/generate/", views.ai_generate, name="ai_generate"),
    path("ai/review/", views.ai_review, name="ai_review"),
<<<<<<< HEAD
=======
    path("ai/assistant/", ai_assistant.ai_assistant_chat, name="ai_assistant_chat"),
    path("ai/logo-studio/", logo_studio.logo_studio_page, name="logo_studio"),
    path("ai/logo-studio/generate/", logo_studio.logo_studio_generate, name="logo_studio_generate"),
    path("ai/logo-studio/select/", logo_studio.logo_studio_select, name="logo_studio_select"),
>>>>>>> 1a8efa4 (first commit)
]