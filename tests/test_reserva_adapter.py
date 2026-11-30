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


def test_flujo_reserva_y_prevencion_duplicados():
    resp_disp = client.get(
        "/api/citas/disponibilidad?medico_id=1&fecha=2026-11-20"
    )
    assert resp_disp.status_code == 200
    assert "09:00" in resp_disp.json()["horarios_disponibles"]

    payload = {
        "paciente_nombre": "Carlos Prueba",
        "paciente_email": "carlos@test.com",
        "medico_id": 1,
        "fecha": "2026-11-20",
        "hora": "09:00",
    }

    resp_reserva = client.post("/api/citas/reservar", json=payload)
    assert resp_reserva.status_code == 201
    assert resp_reserva.json()["notificacion_enviada"] is True

    resp_duplicada = client.post("/api/citas/reservar", json=payload)
    assert resp_duplicada.status_code == 409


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
