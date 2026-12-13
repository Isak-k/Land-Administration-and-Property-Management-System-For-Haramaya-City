"""Authentication, current-user, personnel and reference-role API views.

Authorization is enforced here on the server. Every write to an account,
person or reference value is recorded in the immutable ``ActivityLog``.
"""

from __future__ import annotations

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import filters, generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import Person, Role, UserAccount
from apps.accounts.permissions import IsAdministrator, PersonPermission, get_role_code
from apps.accounts.roles import RoleCode
from apps.accounts.serializers import (
    LoginSerializer,
    PasswordChangeSerializer,
    PersonSelfUpdateSerializer,
    PersonSerializer,
    RoleSerializer,
    SetPasswordSerializer,
    UserAccountSerializer,
    UserCreateSerializer,
    UserProfileSerializer,
    UserUpdateSerializer,
)
from apps.audit.services import log_activity


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Ensure the ``csrftoken`` cookie is set so the SPA can echo it back."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(APIView):
    """Session login. Sets the ``sessionid`` cookie on success."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    # ScopedRateThrottle honors ``throttle_scope``; the rate for the "login"
    # scope is defined in settings. AnonRateThrottle would ignore the scope and
    # look up a (nonexistent) "anon" rate instead.
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        user = authenticate(request, username=email, password=password)
        if user is None:
            # Covers wrong password, unknown email and inactive accounts alike,
            # so the response never reveals which case occurred.
            log_activity(None, "login_failed", "UserAccount", details={"email": email})
            return Response(
                {"detail": "Invalid credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        login(request._request, user)
        log_activity(user, "login", "UserAccount", entity_id=user.pk)
        return Response(UserProfileSerializer(user).data)


class LogoutView(APIView):
    """End the current session."""

    def post(self, request):
        log_activity(request.user, "logout", "UserAccount", entity_id=request.user.pk)
        logout(request._request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """Return the current user's profile."""

    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)


class MyProfileView(generics.RetrieveUpdateAPIView):
    """``/api/accounts/me/`` — read the profile or update own contact details."""

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        if self.request.method in SAFE_METHODS:
            return UserProfileSerializer
        return PersonSelfUpdateSerializer

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        person = user.person
        if person is None:
            return Response(
                {"detail": "No personal record is linked to this account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = PersonSelfUpdateSerializer(person, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_activity(user, "profile_contact_update", "Person", entity_id=person.pk)
        return Response(UserProfileSerializer(user).data)


class PasswordChangeView(APIView):
    """Change the current user's own password (session is preserved)."""

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        update_session_auth_hash(request._request, user)
        log_activity(user, "password_change", "UserAccount", entity_id=user.pk)
        return Response({"detail": "Password updated."})


class UserAccountViewSet(viewsets.ModelViewSet):
    """Administrator-only employee account management."""

    queryset = UserAccount.objects.select_related("role", "person").all()
    permission_classes = [IsAdministrator]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["email", "person__first_name", "person__last_name"]
    ordering_fields = ["email", "date_joined", "is_active"]
    ordering = ["email"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        if self.action in {"update", "partial_update"}:
            return UserUpdateSerializer
        return UserAccountSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        log_activity(
            request.user,
            "account_created",
            "UserAccount",
            entity_id=user.pk,
            details={"email": user.email, "role": getattr(user.role, "code", None)},
        )
        return Response(UserAccountSerializer(user).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        # ``UserUpdateSerializer`` only carries the writable fields, so return
        # the full account representation (same shape as ``create``) instead of
        # echoing the partial input back.
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(UserAccountSerializer(instance).data)

    def perform_update(self, serializer):
        role_before = getattr(serializer.instance.role, "code", None)
        user = serializer.save()
        log_activity(
            self.request.user,
            "account_updated",
            "UserAccount",
            entity_id=user.pk,
            details={
                "email": user.email,
                "role_before": role_before,
                "role_after": getattr(user.role, "code", None),
            },
        )

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        user = self.get_object()
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])
            log_activity(request.user, "account_activated", "UserAccount", entity_id=user.pk)
        return Response(UserAccountSerializer(user).data)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        user = self.get_object()
        if user.pk == request.user.pk:
            return Response(
                {"detail": "You cannot deactivate your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if self._is_last_active_administrator(user):
            return Response(
                {"detail": "The last active administrator cannot be deactivated."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if user.is_active:
            user.is_active = False
            user.save(update_fields=["is_active"])
            log_activity(request.user, "account_deactivated", "UserAccount", entity_id=user.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="set-password")
    def set_password(self, request, pk=None):
        user = self.get_object()
        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        log_activity(request.user, "account_password_set", "UserAccount", entity_id=user.pk)
        return Response({"detail": "Password updated."})

    @staticmethod
    def _is_last_active_administrator(user: UserAccount) -> bool:
        if not user.is_active or getattr(user.role, "code", None) != RoleCode.ADMINISTRATOR:
            return False
        others = UserAccount.objects.filter(
            is_active=True, role__code=RoleCode.ADMINISTRATOR
        ).exclude(pk=user.pk)
        return not others.exists()


class PersonViewSet(viewsets.ModelViewSet):
    """Person records. Applicants are restricted to their own record."""

    permission_classes = [PersonPermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["first_name", "middle_name", "last_name", "national_id", "phone", "email"]
    ordering_fields = ["first_name", "last_name", "created_at"]
    ordering = ["last_name", "first_name"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if get_role_code(user) == RoleCode.APPLICANT:
            person_id = getattr(user, "person_id", None)
            return Person.objects.filter(pk=person_id) if person_id else Person.objects.none()
        return Person.objects.all()

    def get_serializer_class(self):
        user = self.request.user
        if self.action in {"update", "partial_update"} and get_role_code(user) == RoleCode.APPLICANT:
            return PersonSelfUpdateSerializer
        return PersonSerializer

    def perform_create(self, serializer):
        person = serializer.save()
        log_activity(self.request.user, "person_created", "Person", entity_id=person.pk)

    def perform_update(self, serializer):
        person = serializer.save()
        log_activity(self.request.user, "person_updated", "Person", entity_id=person.pk)


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only list of the seeded roles (administrator only)."""

    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsAdministrator]
