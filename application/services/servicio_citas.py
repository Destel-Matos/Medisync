import hashlib
import os
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
import jwt

from application.ports.reserva_port import ReservaPort
from domain.models import (
    RegistroRequest, LoginRequest, ReservaRequest,
    ExpedienteRequest, MedicoCreateRequest
)

SECRET_KEY = "medisync_uapa_secret_key_2026"
ALGORITHM = "HS256"
HORARIOS_BASE = ["08:00", "09:00", "10:30", "11:30", "14:00", "15:30", "16:30"]

def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or os.urandom(16).hex()
    digest = hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()
    return f"{salt}${digest}"

def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, _ = stored_hash.split("$")
        return hash_password(password, salt) == stored_hash
    except ValueError:
        return False

class ServicioCitas:
    def __init__(self, reserva_port: ReservaPort):
        self.reserva_port = reserva_port

    # --- AUTENTICACIÓN Y JWT (RF-02 / RNF-02) ---
    def registrar_paciente(self, datos: RegistroRequest) -> Dict[str, Any]:
        if self.reserva_port.buscar_usuario_por_email(datos.email):
            raise ValueError("El correo electrónico ya se encuentra registrado.")
        pwd_hash = hash_password(datos.password)
        user = self.reserva_port.crear_usuario(datos.nombre, datos.email.lower(), pwd_hash, "PACIENTE")
        return self._generar_respuesta_auth(user)

    def autenticar_usuario(self, datos: LoginRequest) -> Dict[str, Any]:
        user = self.reserva_port.buscar_usuario_por_email(datos.email.lower())
        if not user or not verify_password(datos.password, user["password_hash"]):
            raise PermissionError("Credenciales inválidas. Verifica tu correo y contraseña.")
        return self._generar_respuesta_auth(user)

    def _generar_respuesta_auth(self, user: Dict[str, Any]) -> Dict[str, Any]:
        payload = {
            "sub": user["email"],
            "nombre": user["nombre"],
            "rol": user["rol"],
            "medico_id": user.get("medico_id"),
            "exp": datetime.now(timezone.utc) + timedelta(hours=8)
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        return {
            "access_token": token,
            "token_type": "bearer",
            "usuario": {
                "nombre": user["nombre"],
                "email": user["email"],
                "rol": user["rol"],
                "medico_id": user.get("medico_id")
            }
        }

    def decodificar_token(self, token: str) -> Dict[str, Any]:
        try:
            return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except jwt.PyJWTError:
            raise PermissionError("Sesión expirada o token JWT inválido.")

    # --- MÉDICOS ---
    def obtener_medicos(self, especialidad: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.reserva_port.listar_medicos(especialidad)

    def agregar_medico(self, datos: MedicoCreateRequest, usuario_actual: Dict[str, Any]) -> Dict[str, Any]:
        if usuario_actual["rol"] != "ADMIN":
            raise PermissionError("Solo el Administrador puede registrar nuevos médicos.")
        return self.reserva_port.crear_medico(datos.nombre, datos.especialidad)

    # --- CITAS Y DISPONIBILIDAD (RF-01 / RF-05 / RNF-03) ---
    def consultar_disponibilidad(self, medico_id: int, fecha: str) -> List[str]:
        ocupados = self.reserva_port.obtener_horarios_ocupados(medico_id, fecha)
        return [h for h in HORARIOS_BASE if h not in ocupados]

    def agendar_cita(self, datos: ReservaRequest, usuario_actual: Dict[str, Any]) -> Dict[str, Any]:
        if datos.hora not in HORARIOS_BASE:
            raise ValueError("El horario seleccionado no pertenece a la jornada médica.")

        disponibles = self.consultar_disponibilidad(datos.medico_id, datos.fecha)
        if datos.hora not in disponibles:
            raise ValueError("Conflicto de concurrencia: el horario ya fue reservado por otro paciente.")

        cita = self.reserva_port.guardar_cita(
            paciente_nombre=usuario_actual["nombre"],
            paciente_email=usuario_actual["sub"],
            medico_id=datos.medico_id,
            fecha=datos.fecha,
            hora=datos.hora
        )

        msg = f"Cita #{cita['id']} CONFIRMADA con {cita['medico_nombre']} ({cita['especialidad']}) el {datos.fecha} a las {datos.hora}."
        self.reserva_port.registrar_notificacion(usuario_actual["sub"], msg)
        cita["notificacion_enviada"] = True
        return cita

    def cancelar_cita(self, cita_id: int, usuario_actual: Dict[str, Any]) -> Dict[str, Any]:
        cita = self.reserva_port.cancelar_cita(cita_id, usuario_actual["sub"], usuario_actual["rol"])
        msg = f"Cita #{cita_id} del {cita['fecha']} a las {cita['hora']} fue CANCELADA. El horario ha sido liberado."
        self.reserva_port.registrar_notificacion(cita["paciente_email"], msg)
        return cita

    def listar_citas_por_rol(self, usuario_actual: Dict[str, Any]) -> List[Dict[str, Any]]:
        rol = usuario_actual["rol"]
        if rol == "PACIENTE":
            return self.reserva_port.listar_citas(paciente_email=usuario_actual["sub"])
        elif rol == "MEDICO":
            return self.reserva_port.listar_citas(medico_id=usuario_actual.get("medico_id"))
        return self.reserva_port.listar_citas()

    # --- EXPEDIENTE CLÍNICO DIGITAL (RF-03) ---
    def obtener_expediente(self, criterio: str, usuario_actual: Dict[str, Any]) -> Dict[str, Any]:
        if usuario_actual["rol"] not in ("MEDICO", "ADMIN"):
            raise PermissionError("Acceso denegado: Solo personal médico autorizado puede ver expedientes clínicos.")
        exp = self.reserva_port.consultar_expediente(criterio)
        if not exp:
            raise LookupError(f"No existe expediente registrado para '{criterio}'.")
        return exp

    def actualizar_expediente(self, datos: ExpedienteRequest, usuario_actual: Dict[str, Any]) -> Dict[str, Any]:
        if usuario_actual["rol"] not in ("MEDICO", "ADMIN"):
            raise PermissionError("Acceso denegado: Solo personal médico puede crear o editar expedientes.")
        return self.reserva_port.guardar_expediente(
            paciente_email=datos.paciente_email.lower(),
            paciente_nombre=datos.paciente_nombre,
            tipo_sangre=datos.tipo_sangre,
            alergias=datos.alergias,
            antecedentes=datos.antecedentes,
            notas_consulta=datos.notas_consulta
        )

    def obtener_notificaciones(self, usuario_actual: Dict[str, Any]) -> List[Dict[str, Any]]:
        return self.reserva_port.listar_notificaciones(usuario_actual["sub"])