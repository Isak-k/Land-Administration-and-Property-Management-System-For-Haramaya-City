"""Person, Role and the custom UserAccount model.

Per the approved data model there is intentionally **no** role-specific
inheritance hierarchy (no Applicant/Employee/Manager/RegistrationOfficer/Surveyor
subclasses). A ``UserAccount`` is linked to a ``Person`` where appropriate and
carries a single ``Role``.
"""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.common.models import TimeStampedModel


class Sex(models.TextChoices):
    MALE = "MALE", "Male"
    FEMALE = "FEMALE", "Female"
    OTHER = "OTHER", "Other"
    UNKNOWN = "UNKNOWN", "Unknown"


class Person(TimeStampedModel):
    """Master record of a natural person.

    Used for applicants, joint owners, representatives, staff and any other
    individual referenced by the system.
    """

    first_name = models.CharField(max_length=150)
    middle_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150)
    sex = models.CharField(
        max_length=16,
        choices=Sex.choices,
        blank=True,
        default=Sex.UNKNOWN,
    )
    # National ID is unique when present; NULL/blank rows are allowed (not every
    # person record will have one captured at first contact).
    national_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    class Meta:
        ordering = ["first_name", "last_name"]
        verbose_name = "person"
        verbose_name_plural = "people"
        indexes = [models.Index(fields=["last_name", "first_name"], name="person_name_idx")]

    def __str__(self) -> str:
        return self.full_name

    @property
    def full_name(self) -> str:
        return " ".join(p for p in [self.first_name, self.middle_name, self.last_name] if p)


class Role(TimeStampedModel):
    """Business role assigned to a user account.

    ``is_system`` marks roles seeded by the application (for example the roles
    named in the approved workflow) that should not be deleted through the UI.
    """

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    is_system = models.BooleanField(
        default=False,
        help_text="Seeded role; protected from deletion.",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class UserAccountManager(BaseUserManager):
    """Manager for the custom user model keyed on email."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class UserAccount(AbstractBaseUser, PermissionsMixin):
    """Authenticated account for staff and administrators."""

    email = models.EmailField(unique=True)
    person = models.OneToOneField(
        Person,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="user_account",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="user_accounts",
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(
        default=False,
        help_text="Grants access to the Django administration site.",
    )
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserAccountManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["email"]
        verbose_name = "user account"
        verbose_name_plural = "user accounts"

    def __str__(self) -> str:
        return self.email

    def clean(self) -> None:
        super().clean()
        # Every non-superuser account must carry a business role.
        if self.role_id is None and not self.is_superuser:
            raise ValidationError({"role": "A role is required for non-superuser accounts."})

    @property
    def full_name(self) -> str:
        return self.person.full_name if self.person else ""
