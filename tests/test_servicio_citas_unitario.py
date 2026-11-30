import pytest
from typing import List, Dict, Any, Optional
from application.ports.reserva_port import ReservaPort
from application.services.servicio_citas import ServicioCitas
from domain.models import (
    RegistroRequest, LoginRequest, ReservaRequest,
    ExpedienteRequest, MedicoCreateRequest
)

# ==============================================================================
# 1. ADAPTADOR FAKE EN MEMORIA (Simula la BD para aislar la lógica del servicio)
# ==============================================================================
class FakeReservaAdapter(ReservaPort):
    def __init__(self):
        self.usuarios: Dict[str, Dict[str, Any]] = {}
        self.medicos: List[Dict[str, Any]] = [
            {"id": 1, "nombre": "Dra. Laura Méndez", "especialidad": "Cardiología"},
            {"id": 2, "nombre": "Dr. Carlos Gómez", "especialidad": "Pediatría"},
        ]
        self.citas: List[Dict[str, Any]] = []
        self.expedientes: Dict[str, Dict[str, Any]] = {}
        self.notificaciones: List[Dict[str, Any]] = []

    def buscar_usuario_por_email(self, email: str) -> Optional[Dict[str, Any]]:
        return self.usuarios.get(email.lower())

    def crear_usuario(self, nombre: str, email: str, password_hash: str, rol: str, medico_id: Optional[int] = None) -> Dict[str, Any]:
        user = {"id": len(self.usuarios) + 1, "nombre": nombre, "email": email, "password_hash": password_hash, "rol": rol, "medico_id": medico_id}
        self.usuarios[email] = user
        return user

    def listar_medicos(self, especialidad: Optional[str] = None) -> List[Dict[str, Any]]:
        if especialidad:
            return [m for m in self.medicos if m["especialidad"] == especialidad]
        return self.medicos

    def crear_medico(self, nombre: str, especialidad: str) -> Dict[str, Any]:
        med = {"id": len(self.medicos) + 1, "nombre": nombre, "especialidad": especialidad}
        self.medicos.append(med)
        return med

    def obtener_horarios_ocupados(self, medico_id: int, fecha: str) -> List[str]:
        return [c["hora"] for c in self.citas if c["medico_id"] == medico_id and c["fecha"] == fecha and c["estado"] == "CONFIRMADA"]

    def guardar_cita(self, paciente_nombre: str, paciente_email: str, medico_id: int, fecha: str, hora: str) -> Dict[str, Any]:
        med = next(m for m in self.medicos if m["id"] == medico_id)
        cita = {
            "id": len(self.citas) + 1,
            "paciente_nombre": paciente_nombre,
            "paciente_email": paciente_email,
            "medico_id": medico_id,
            "medico_nombre": med["nombre"],
            "especialidad": med["especialidad"],
            "fecha": fecha,
            "hora": hora,
            "estado": "CONFIRMADA"
        }
        self.citas.append(cita)
        return cita

    def cancelar_cita(self, cita_id: int, usuario_email: str, rol: str) -> Dict[str, Any]:
        cita = next((c for c in self.citas if c["id"] == cita_id), None)
        if not cita:
            raise LookupError("Cita no encontrada")
        if rol == "PACIENTE" and cita["paciente_email"] != usuario_email:
            raise PermissionError("No autorizado")
        cita["estado"] = "CANCELADA"
        return cita

    def listar_citas(self, paciente_email: Optional[str] = None, medico_id: Optional[int] = None) -> List[Dict[str, Any]]:
        if paciente_email:
            return [c for c in self.citas if c["paciente_email"] == paciente_email]
        if medico_id:
            return [c for c in self.citas if c["medico_id"] == medico_id]
        return self.citas

    def consultar_expediente(self, criterio: str) -> Optional[Dict[str, Any]]:
        return self.expedientes.get(criterio.lower())

    def guardar_expediente(self, paciente_email: str, paciente_nombre: str, tipo_sangre: str, alergias: str, antecedentes: str, notas_consulta: str) -> Dict[str, Any]:
        exp = {
            "paciente_email": paciente_email,
            "paciente_nombre": paciente_nombre,
            "tipo_sangre": tipo_sangre,
            "alergias": alergias,
            "antecedentes": antecedentes,
            "notas_consulta": notas_consulta
        }
        self.expedientes[paciente_email.lower()] = exp
        return exp

    def registrar_notificacion(self, usuario_email: str, mensaje: str) -> None:
        self.notificaciones.append({"usuario_email": usuario_email, "mensaje": mensaje})

    def listar_notificaciones(self, usuario_email: str) -> List[Dict[str, Any]]:
        return [n for n in self.notificaciones if n["usuario_email"] == usuario_email]


@pytest.fixture
def servicio():
    """Inyecta un adaptador limpio en memoria antes de cada prueba unitaria."""
    return ServicioCitas(FakeReservaAdapter())


# ==============================================================================
# 2. PRUEBAS UNITARIAS POR CADA SERVICIO / CASO DE USO
# ==============================================================================

# --- SERVICIO DE AUTENTICACIÓN Y JWT (RF-02) ---
def test_registro_y_login_exitoso(servicio: ServicioCitas):
    resp = servicio.registrar_paciente(RegistroRequest(nombre="Ana López", email="ana@test.com", password="clave123"))
    assert resp["usuario"]["rol"] == "PACIENTE"
    assert "access_token" in resp

    login = servicio.autenticar_usuario(LoginRequest(email="ana@test.com", password="clave123"))
    payload = servicio.decodificar_token(login["access_token"])
    assert payload["sub"] == "ana@test.com"

def test_login_credenciales_invalidas(servicio: ServicioCitas):
    servicio.registrar_paciente(RegistroRequest(nombre="Ana López", email="ana@test.com", password="clave123"))
    with pytest.raises(PermissionError):
        servicio.autenticar_usuario(LoginRequest(email="ana@test.com", password="incorrecta"))

def test_registro_correo_duplicado(servicio: ServicioCitas):
    servicio.registrar_paciente(RegistroRequest(nombre="Ana", email="ana@test.com", password="1234"))
    with pytest.raises(ValueError):
        servicio.registrar_paciente(RegistroRequest(nombre="Otra Ana", email="ana@test.com", password="5678"))


# --- SERVICIO DE MÉDICOS ---
def test_agregar_medico_solo_admin(servicio: ServicioCitas):
    admin = {"sub": "admin@test.com", "rol": "ADMIN"}
    paciente = {"sub": "pac@test.com", "rol": "PACIENTE"}

    nuevo = servicio.agregar_medico(MedicoCreateRequest(nombre="Dr. House", especialidad="Diagnóstico"), admin)
    assert nuevo["nombre"] == "Dr. House"

    with pytest.raises(PermissionError):
        servicio.agregar_medico(MedicoCreateRequest(nombre="Dr. Fake", especialidad="General"), paciente)


# --- SERVICIO DE DISPONIBILIDAD Y RESERVA DE CITAS (RF-01 / RF-05 / RNF-03) ---
def test_consultar_disponibilidad_y_agendar(servicio: ServicioCitas):
    paciente = {"sub": "juan@test.com", "nombre": "Juan", "rol": "PACIENTE"}

    # Horario inicial disponible
    libres_antes = servicio.consultar_disponibilidad(medico_id=1, fecha="2026-12-01")
    assert "09:00" in libres_antes

    # Reservar cita
    cita = servicio.agendar_cita(ReservaRequest(medico_id=1, fecha="2026-12-01", hora="09:00"), paciente)
    assert cita["estado"] == "CONFIRMADA"
    assert cita["notificacion_enviada"] is True

    # Ya no debe aparecer en disponibles
    libres_despues = servicio.consultar_disponibilidad(medico_id=1, fecha="2026-12-01")
    assert "09:00" not in libres_despues

def test_rechazar_doble_reserva_y_horario_invalido(servicio: ServicioCitas):
    paciente = {"sub": "juan@test.com", "nombre": "Juan", "rol": "PACIENTE"}

    # Horario fuera de jornada
    with pytest.raises(ValueError):
        servicio.agendar_cita(ReservaRequest(medico_id=1, fecha="2026-12-01", hora="23:00"), paciente)

    # Doble reserva en mismo cupo
    servicio.agendar_cita(ReservaRequest(medico_id=1, fecha="2026-12-01", hora="10:30"), paciente)
    with pytest.raises(ValueError):
        servicio.agendar_cita(ReservaRequest(medico_id=1, fecha="2026-12-01", hora="10:30"), paciente)

def test_cancelar_cita_libera_horario_y_notifica(servicio: ServicioCitas):
    paciente = {"sub": "juan@test.com", "nombre": "Juan", "rol": "PACIENTE"}
    cita = servicio.agendar_cita(ReservaRequest(medico_id=1, fecha="2026-12-01", hora="14:00"), paciente)

    cancelada = servicio.cancelar_cita(cita["id"], paciente)
    assert cancelada["estado"] == "CANCELADA"
    assert "14:00" in servicio.consultar_disponibilidad(medico_id=1, fecha="2026-12-01")
    assert len(servicio.obtener_notificaciones(paciente)) == 2  # Confirmación + Cancelación


# --- SERVICIO DE EXPEDIENTE CLÍNICO (RF-03) ---
def test_expediente_clinico_permisos_y_crud(servicio: ServicioCitas):
    medico = {"sub": "med@test.com", "rol": "MEDICO"}
    paciente = {"sub": "juan@test.com", "rol": "PACIENTE"}

    # Paciente no puede guardar ni consultar expedientes
    with pytest.raises(PermissionError):
        servicio.actualizar_expediente(
            ExpedienteRequest(paciente_email="juan@test.com", paciente_nombre="Juan", tipo_sangre="O+", alergias="Ninguna", antecedentes="Sano", notas_consulta="Ok"),
            paciente
        )

    # Médico registra expediente y luego lo consulta
    servicio.actualizar_expediente(
        ExpedienteRequest(paciente_email="juan@test.com", paciente_nombre="Juan", tipo_sangre="O+", alergias="Polvo", antecedentes="Rinitis", notas_consulta="Control anual"),
        medico
    )
    exp = servicio.obtener_expediente("juan@test.com", medico)
    assert exp["tipo_sangre"] == "O+"
    assert exp["alergias"] == "Polvo"