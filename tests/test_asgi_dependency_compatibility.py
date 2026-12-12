"""Guard the ASGI dependency combination that broke all HTTP requests."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def test_known_incompatible_telemetry_release_is_excluded():
    requirements = Path(__file__).resolve().parents[1] / "requirements.txt"
    parsed = [Requirement(line.split("#", 1)[0].strip())
              for line in requirements.read_text(encoding="utf-8").splitlines()
              if line.split("#", 1)[0].strip()]
    telemetry = [req for req in parsed
                 if canonicalize_name(req.name) == "opentelemetry-api"]
    assert len(telemetry) == 1, "Keep the documented compatibility constraint"
    assert telemetry[0].specifier.contains("1.45.3")
    assert not telemetry[0].specifier.contains("1.46.0")


def test_fastapi_asgi_request_without_application_dependencies():
    # The observed failure happens in FastAPI's ASGI wrapper, before routing.
    # Exercise the actual installed framework rather than mocking telemetry.
    application = FastAPI()

    @application.get("/health")
    def health():
        return {"status": "ok"}

    with TestClient(application) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
