from typing import List, Dict, Any, Optional
from application.ports.reserva_port import ReservaPort
from application.services.generador_horarios import GeneradorHorarios
from domain.models import ReservaRequest
from domain.validators import validar_fecha_no_pasada

class ServicioCitas:
    def __init__(
        self,
        reserva_port: ReservaPort,
        generador_horarios: Optional[GeneradorHorarios] = None,
    ):
        self.reserva_port = reserva_port
        self.generador_horarios = generador_horarios or GeneradorHorarios()

    def obtener_medicos(self, especialidad: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.reserva_port.listar_medicos(especialidad)

    def _horarios_configurados(self) -> List[str]:
        return self.generador_horarios.obtener_horarios(self.reserva_port)

    def consultar_disponibilidad(self, medico_id: int, fecha: str) -> List[str]:
        ocupados = self.reserva_port.obtener_horarios_ocupados(medico_id, fecha)
        return [h for h in self._horarios_configurados() if h not in ocupados]

    def agendar_cita(self, datos: ReservaRequest) -> Dict[str, Any]:
        validar_fecha_no_pasada(datos.fecha)
        if datos.hora not in self._horarios_configurados():
            raise ValueError("El horario seleccionado no pertenece a la jornada médica.")

        disponibles = self.consultar_disponibilidad(datos.medico_id, datos.fecha)
        if datos.hora not in disponibles:
            raise ValueError("Conflicto de concurrencia: el horario ya no está disponible.")

        cita = self.reserva_port.guardar_cita(
            paciente_nombre=datos.paciente_nombre,
            paciente_email=datos.paciente_email,
            medico_id=datos.medico_id,
            fecha=datos.fecha,
            hora=datos.hora
        )

        # Contingencia R-01: Registro de notificación automática (Mock Service)
        print(f"[NOTIFICACIÓN EMAIL -> {datos.paciente_email}] Cita #{cita['id']} confirmada con {cita['medico_nombre']} el {datos.fecha} a las {datos.hora}.")
        cita["notificacion_enviada"] = True
        return cita

    def obtener_todas_las_citas(self) -> List[Dict[str, Any]]:
        return self.reserva_port.listar_citas()

    def obtener_cita(self, cita_id: int) -> Optional[Dict[str, Any]]:
        return self.reserva_port.obtener_cita(cita_id)

    def actualizar_cita(self, cita_id: int, medico_id: int, fecha: str, hora: str) -> Dict[str, Any]:
        validar_fecha_no_pasada(fecha)
        if hora not in self._horarios_configurados():
            raise ValueError("El horario seleccionado no pertenece a la jornada médica.")
        cita = self.reserva_port.actualizar_cita(cita_id, medico_id, fecha, hora)
        if not cita:
            raise LookupError("No se encontró una cita activa para actualizar.")
        return cita

    def cancelar_cita(self, cita_id: int) -> Dict[str, Any]:
        cita = self.reserva_port.cancelar_cita(cita_id)
        if not cita:
            raise LookupError("No se encontró una cita activa para cancelar.")
        return cita

    def obtener_expediente(self, paciente_nombre: str, rol: str) -> Dict[str, Any]:
        if rol not in ("MEDICO", "ADMIN"):
            raise PermissionError("Acceso denegado (RF-02/RF-03): Solo personal médico autorizado puede consultar expedientes clínicos.")
        
        expediente = self.reserva_port.consultar_expediente(paciente_nombre)
        if not expediente:
            raise LookupError(f"No se encontró expediente clínico para '{paciente_nombre}'.")
        return expediente