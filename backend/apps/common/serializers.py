"""Serializers for shared reference data."""

from rest_framework import serializers

from apps.common.models import Category


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "category_type", "code", "name", "description", "is_active"]
