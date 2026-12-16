"""Shared DRF pagination."""

from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    """Page-number pagination with an optional, capped ``page_size`` query param.

    Defaults to ``PAGE_SIZE`` from settings; callers may request a smaller or
    larger page up to ``max_page_size``.
    """

    page_size_query_param = "page_size"
    max_page_size = 100
