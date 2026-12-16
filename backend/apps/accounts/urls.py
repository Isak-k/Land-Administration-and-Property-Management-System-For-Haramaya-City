"""URL wiring for authentication and personnel APIs (mounted under ``/api/``)."""

from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.accounts.views import (
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
    MyProfileView,
    PasswordChangeView,
    PersonViewSet,
    RoleViewSet,
    UserAccountViewSet,
)

router = SimpleRouter()
router.register("accounts/users", UserAccountViewSet, basename="user-account")
router.register("people", PersonViewSet, basename="person")
router.register("roles", RoleViewSet, basename="role")

urlpatterns = [
    path("auth/csrf/", CsrfView.as_view(), name="auth-csrf"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/password/change/", PasswordChangeView.as_view(), name="auth-password-change"),
    path("accounts/me/", MyProfileView.as_view(), name="account-me"),
] + router.urls
