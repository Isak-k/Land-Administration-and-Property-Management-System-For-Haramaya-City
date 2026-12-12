import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_health_endpoint_does_not_leak_settings(client):
    response = client.get(reverse("health"))
    assert response.status_code == 200
    body = response.json()
    assert body == {"status": "ok"}
    assert "SECRET_KEY" not in response.content.decode()
    assert "DATABASE" not in response.content.decode()


@pytest.mark.django_db
def test_readiness_endpoint_reports_database(client):
    response = client.get(reverse("readiness"))
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
