from django.shortcuts import redirect

from .models import Student

EXEMPT_URL_NAMES = {"profile_setup", "logout", "activate"}


class ProfileSetupMiddleware:
    """Пока пользователь не заполнил профиль, пускаем его только на страницу заполнения."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = request.user
        if not user.is_authenticated or user.is_staff:
            return None
        match = request.resolver_match
        if match is None or match.url_name in EXEMPT_URL_NAMES or match.namespace == "admin":
            return None
        if Student.objects.filter(user=user).exists():
            return None
        return redirect("profile_setup")
