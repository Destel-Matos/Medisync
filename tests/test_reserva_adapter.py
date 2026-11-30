import pytest
from fastapi.testclient import TestClient
from infrastructure.adapters.reserva_adapter import SQLiteReservaAdapter
from application.services.servicio_citas import ServicioCitas
import main

@pytest.fixture(autouse=True)
def setup_test_db(tmp_path):
    db_file = tmp_path / "test_medisync_v2.db"
    test_adapter = SQLiteReservaAdapter(str(db_file))
    main.adapter = test_adapter
    main.servicio = ServicioCitas(test_adapter)

client = TestClient(main.app)

def obtener_token(email: str, password: str = "1234") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]

def test_autenticacion_y_flujo_completo_citas():
    token_paciente = obtener_token("paciente@medisync.com")
    headers = {"Authorization": f"Bearer {token_paciente}"}

    # Reservar cita -> 201 Created
    payload = {"medico_id": 1, "fecha": "2026-11-25", "hora": "10:30"}
    resp = client.post("/api/citas/reservar", json=payload, headers=headers)
    assert resp.status_code == 201
    cita_id = resp.json()["id"]

    # Doble reserva en mismo horario -> 409 Conflict
    resp_dup = client.post("/api/citas/reservar", json=payload, headers=headers)
    assert resp_dup.status_code == 409

    # Cancelar cita -> libera cupo
    resp_cancel = client.patch(f"/api/citas/{cita_id}/cancelar", headers=headers)
    assert resp_cancel.status_code == 200
    assert resp_cancel.json()["estado"] == "CANCELADA"

    # Ahora el horario vuelve a estar disponible
    disp = client.get("/api/citas/disponibilidad?medico_id=1&fecha=2026-11-25")
    assert "10:30" in disp.json()["horarios_disponibles"]

def test_seguridad_jwt_y_control_roles_expediente():
    token_paciente = obtener_token("paciente@medisync.com")
    token_medico = obtener_token("medico@medisync.com")

    # Paciente intenta leer expediente -> 403 Forbidden
    r_pac = client.get("/api/expedientes/Juan Pérez", headers={"Authorization": f"Bearer {token_paciente}"})
    assert r_pac.status_code == 403

    # Médico lee expediente -> 200 OK
    r_med = client.get("/api/expedientes/Juan Pérez", headers={"Authorization": f"Bearer {token_medico}"})
    assert r_med.status_code == 200
    assert r_med.json()["tipo_sangre"] == "O+"