"""Serializers for application reference data."""

from rest_framework import serializers

from apps.applications.models import ApplicationType


class ApplicationTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationType
        fields = ["id", "name", "code", "description", "is_active", "requires_survey"]
