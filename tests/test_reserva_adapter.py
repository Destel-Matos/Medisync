from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import main
from infrastructure.auth import get_current_user
from infrastructure.adapters.reserva_adapter import SQLiteReservaAdapter
from application.services.servicio_citas import ServicioCitas


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path):
    db_file = tmp_path / "test_medisync.db"
    test_adapter = SQLiteReservaAdapter(str(db_file))

    main.adapter = test_adapter
    main.servicio = ServicioCitas(test_adapter)

    main.app.dependency_overrides[get_current_user] = lambda: {
        "id": 999,
        "nombre": "Carlos Prueba",
        "email": "carlos@test.com",
        "rol": "PACIENTE",
        "activo": 1,
    }

    yield

    main.app.dependency_overrides.clear()


client = TestClient(main.app)


def _fecha_relativa(dias: int) -> str:
    return (date.today() + timedelta(days=dias)).isoformat()


def test_flujo_reserva_y_prevencion_duplicados():
    fecha_futura = _fecha_relativa(7)
    resp_disp = client.get(
        f"/api/citas/disponibilidad?medico_id=1&fecha={fecha_futura}"
    )
    assert resp_disp.status_code == 200
    assert "09:00" in resp_disp.json()["horarios_disponibles"]

    payload = {
        "paciente_nombre": "Carlos Prueba",
        "paciente_email": "carlos@test.com",
        "medico_id": 1,
        "fecha": fecha_futura,
        "hora": "09:00",
    }

    resp_reserva = client.post("/api/citas/reservar", json=payload)
    assert resp_reserva.status_code == 201
    assert resp_reserva.json()["notificacion_enviada"] is True

    resp_duplicada = client.post("/api/citas/reservar", json=payload)
    assert resp_duplicada.status_code == 409


def test_rechazar_reserva_en_fecha_pasada():
    payload = {
        "paciente_nombre": "Carlos Prueba",
        "paciente_email": "carlos@test.com",
        "medico_id": 1,
        "fecha": _fecha_relativa(-1),
        "hora": "09:00",
    }

    resp = client.post("/api/citas/reservar", json=payload)
    assert resp.status_code == 409
    assert "fechas pasadas" in resp.json()["detail"].lower()


def test_rechazar_reprogramacion_a_fecha_pasada_y_permitir_futura():
    fecha_inicial = _fecha_relativa(5)
    fecha_nueva = _fecha_relativa(10)
    payload = {
        "paciente_nombre": "Carlos Prueba",
        "paciente_email": "carlos@test.com",
        "medico_id": 1,
        "fecha": fecha_inicial,
        "hora": "10:00",
    }

    creada = client.post("/api/citas/reservar", json=payload)
    assert creada.status_code == 201
    cita_id = creada.json()["id"]

    resp_pasada = client.put(
        f"/api/citas/{cita_id}",
        json={"medico_id": 1, "fecha": _fecha_relativa(-2), "hora": "11:00"},
    )
    assert resp_pasada.status_code == 409
    assert "fechas pasadas" in resp_pasada.json()["detail"].lower()

    resp_futura = client.put(
        f"/api/citas/{cita_id}",
        json={"medico_id": 1, "fecha": fecha_nueva, "hora": "11:00"},
    )
    assert resp_futura.status_code == 200
    assert resp_futura.json()["fecha"] == fecha_nueva
    assert resp_futura.json()["hora"] == "11:00"


def test_health_endpoint_retorna_estado_operativo():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["application"] == "MediSync API"
    assert body["version"] == "0.5.0"
    assert body["database"] == "connected"
    assert body["medicos_activos"] >= 1
    datetime.fromisoformat(body["timestamp_utc"])


def test_control_acceso_expediente_por_rol():
    # Un paciente no puede consultar expedientes.
    resp_paciente = client.get("/api/expedientes/Juan Pérez")
    assert resp_paciente.status_code == 403

    # Un administrador sí puede consultar el expediente.
    main.app.dependency_overrides[get_current_user] = lambda: {
        "id": 1000,
        "nombre": "Administrador de pruebas",
        "email": "admin@test.com",
        "rol": "ADMIN",
        "activo": 1,
    }

    resp_admin = client.get("/api/expedientes/Juan Pérez")
    assert resp_admin.status_code == 200
    assert resp_admin.json()["tipo_sangre"] == "O+"
