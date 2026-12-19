from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("register/verify-sent/", views.verify_sent, name="verify_sent"),
    path("activate/<uidb64>/<token>/", views.activate, name="activate"),
    path("login/", auth_views.LoginView.as_view(
        authentication_form=LoginForm, redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("top/", views.leaderboard, name="leaderboard"),
    path("profile/setup/", views.profile_setup, name="profile_setup"),
    path("profile/", views.profile, name="profile"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("matches/", views.my_matches, name="my_matches"),
    path("students/", views.student_list, name="student_list"),
    path("students/<int:pk>/", views.student_profile, name="student_profile"),
    path("students/<int:pk>/matches/", views.student_matches, name="student_matches"),
    path("requests/", views.request_list, name="request_list"),
    path("chats/", views.chat_list, name="chat_list"),
    path("requests/new/<int:pk>/", views.request_create, name="request_create"),
    path("requests/<int:pk>/review/", views.review_create, name="review_create"),
    path("requests/<int:pk>/chat/", views.chat, name="chat"),
    path("requests/<int:pk>/<str:action>/", views.request_action, name="request_action"),
]
