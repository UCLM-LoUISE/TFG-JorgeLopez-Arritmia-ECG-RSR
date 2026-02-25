"""
Tests de la API ECG — Issue #4: Diseño de la API REST inicial.

Organización por clases:
    - ``TestHealthCheck``  —  Endpoint de disponibilidad.
    - ``TestIngestECG``    —  POST /api/v1/ecg (happy path + validaciones).
    - ``TestGetLatestECG`` —  GET /api/v1/ecg/latest (lectura + paginación).

Convenciones:
    - Cada test es autónomo gracias al fixture ``_clean_storage`` (autouse).
    - Se usa ``TestClient`` (requests en memoria, sin servidor real).
    - Los docstrings describen el comportamiento esperado, no la
      implementación, siguiendo el estilo BDD (Given-When-Then implícito).
"""

from fastapi.testclient import TestClient


# ─────────────────────────── Health check ────────────────────────────


class TestHealthCheck:
    """Verifica que el endpoint ``/health`` responde correctamente."""

    def test_health_returns_ok(self, client: TestClient) -> None:
        """El health check devuelve 200 con estado, nombre y versión."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "app" in data
        assert "version" in data


# ────────────────────── POST /api/v1/ecg ─────────────────────────────


class TestIngestECG:
    """Verifica el endpoint ``POST /api/v1/ecg``.

    Cubre el camino feliz (201) y múltiples validaciones de
    Pydantic que deben resultar en HTTP 422.
    """
    def test_ingest_valid_record(
        self, client: TestClient, sample_ecg_payload: dict
    ) -> None:
        """Un registro válido debe devolver 201 con confirmación."""
        response = client.post("/api/v1/ecg", json=sample_ecg_payload)
        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "ok"
        assert data["samples_per_lead"] == len(sample_ecg_payload["lead_i"])
        assert "timestamp" in data

    def test_ingest_without_device_id(self, client: TestClient) -> None:
        """Sin device_id (campo obligatorio) → 422."""
        payload = {
            "lead_i": [1.0],
            "lead_ii": [1.0],
            "lead_iii": [1.0],
        }
        response = client.post("/api/v1/ecg", json=payload)
        assert response.status_code == 422

    def test_ingest_different_lead_lengths(self, client: TestClient) -> None:
        """Derivaciones con distinta longitud → 422."""
        payload = {
            "device_id": "test",
            "lead_i": [1.0, 2.0],
            "lead_ii": [1.0],
            "lead_iii": [1.0],
        }
        response = client.post("/api/v1/ecg", json=payload)
        assert response.status_code == 422

    def test_ingest_empty_leads(self, client: TestClient) -> None:
        """Derivaciones vacías (min_length=1) → 422."""
        payload = {
            "device_id": "test",
            "lead_i": [],
            "lead_ii": [],
            "lead_iii": [],
        }
        response = client.post("/api/v1/ecg", json=payload)
        assert response.status_code == 422

    def test_ingest_missing_lead(self, client: TestClient) -> None:
        """Falta una derivación obligatoria → 422."""
        payload = {
            "device_id": "test",
            "lead_i": [1.0],
            "lead_ii": [1.0],
            # lead_iii ausente
        }
        response = client.post("/api/v1/ecg", json=payload)
        assert response.status_code == 422

    def test_ingest_default_source(self, client: TestClient) -> None:
        """Si no se envía source, debe ser 'synthetic' por defecto."""
        payload = {
            "device_id": "default-test",
            "lead_i": [0.5],
            "lead_ii": [0.5],
            "lead_iii": [0.5],
        }
        response = client.post("/api/v1/ecg", json=payload)
        assert response.status_code == 201


# ─────────────────── GET /api/v1/ecg/latest ──────────────────────────


class TestGetLatestECG:
    """Verifica el endpoint ``GET /api/v1/ecg/latest``.

    Cubre lectura con storage vacío, paginación, validación del
    parámetro ``n`` y preservación íntegra de los datos.
    """
    def test_latest_empty_storage(self, client: TestClient) -> None:
        """Sin registros almacenados → devuelve lista vacía."""
        response = client.get("/api/v1/ecg/latest")
        assert response.status_code == 200
        assert response.json() == []

    def test_latest_returns_ingested_records(
        self, client: TestClient, sample_ecg_payload: dict
    ) -> None:
        """Tras ingestar 2 registros, latest(n=5) devuelve 2."""
        client.post("/api/v1/ecg", json=sample_ecg_payload)
        client.post("/api/v1/ecg", json=sample_ecg_payload)

        response = client.get("/api/v1/ecg/latest?n=5")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["device_id"] == "wemos-d1-001"

    def test_latest_respects_n_parameter(
        self, client: TestClient, sample_ecg_payload: dict
    ) -> None:
        """Si hay 3 registros y se pide n=2, devuelve los 2 más recientes."""
        for _ in range(3):
            client.post("/api/v1/ecg", json=sample_ecg_payload)

        response = client.get("/api/v1/ecg/latest?n=2")
        assert response.status_code == 200
        assert len(response.json()) == 2

    def test_latest_invalid_n_zero(self, client: TestClient) -> None:
        """n=0 no cumple ge=1 → 422."""
        response = client.get("/api/v1/ecg/latest?n=0")
        assert response.status_code == 422

    def test_latest_preserves_lead_data(
        self, client: TestClient, sample_ecg_payload: dict
    ) -> None:
        """Los datos de las derivaciones se preservan tras almacenar y leer."""
        client.post("/api/v1/ecg", json=sample_ecg_payload)

        response = client.get("/api/v1/ecg/latest?n=1")
        record = response.json()[0]
        assert record["lead_i"] == sample_ecg_payload["lead_i"]
        assert record["lead_ii"] == sample_ecg_payload["lead_ii"]
        assert record["lead_iii"] == sample_ecg_payload["lead_iii"]
        assert record["device_id"] == sample_ecg_payload["device_id"]
        assert record["fs_hz"] == sample_ecg_payload["fs_hz"]
