from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

class ReservaPort(ABC):
    # Usuarios y Autenticación
    @abstractmethod
    def buscar_usuario_por_email(self, email: str) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    def crear_usuario(self, nombre: str, email: str, password_hash: str, rol: str, medico_id: Optional[int] = None) -> Dict[str, Any]:
        pass

    # Médicos
    @abstractmethod
    def listar_medicos(self, especialidad: Optional[str] = None) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    def crear_medico(self, nombre: str, especialidad: str) -> Dict[str, Any]:
        pass

    # Citas y Disponibilidad
    @abstractmethod
    def obtener_horarios_ocupados(self, medico_id: int, fecha: str) -> List[str]:
        pass

    @abstractmethod
    def guardar_cita(self, paciente_nombre: str, paciente_email: str, medico_id: int, fecha: str, hora: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    def cancelar_cita(self, cita_id: int, usuario_email: str, rol: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    def listar_citas(self, paciente_email: Optional[str] = None, medico_id: Optional[int] = None) -> List[Dict[str, Any]]:
        pass

    # Expediente Clínico
    @abstractmethod
    def consultar_expediente(self, criterio: str) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    def guardar_expediente(self, paciente_email: str, paciente_nombre: str, tipo_sangre: str, alergias: str, antecedentes: str, notas_consulta: str) -> Dict[str, Any]:
        pass

    # Notificaciones
    @abstractmethod
    def registrar_notificacion(self, usuario_email: str, mensaje: str) -> None:
        pass

    @abstractmethod
    def listar_notificaciones(self, usuario_email: str) -> List[Dict[str, Any]]:
        pass