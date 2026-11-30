from pydantic import BaseModel, Field, field_validator

from domain.validators import validar_fecha_iso, validar_hora_hhmm


class ReservaRequest(BaseModel):
    paciente_nombre: str = Field(..., min_length=2)
    paciente_email: str = Field(..., min_length=5)
    medico_id: int
    fecha: str
    hora: str

    @field_validator("fecha")
    @classmethod
    def validar_fecha(cls, value: str) -> str:
        return validar_fecha_iso(value)

    @field_validator("hora")
    @classmethod
    def validar_hora(cls, value: str) -> str:
        return validar_hora_hhmm(value)


class CitaResponse(BaseModel):
    id: int
    paciente_nombre: str
    paciente_email: str
    medico_id: int
    medico_nombre: str
    especialidad: str
    fecha: str
    hora: str
    estado: str
    notificacion_enviada: bool


class ExpedienteClinico(BaseModel):
    paciente_nombre: str
    tipo_sangre: str
    alergias: str
    antecedentes: str
    ultima_consulta: str


class ActualizarCitaRequest(BaseModel):
    medico_id: int
    fecha: str
    hora: str

    @field_validator("fecha")
    @classmethod
    def validar_fecha_actualizacion(cls, value: str) -> str:
        return validar_fecha_iso(value)

    @field_validator("hora")
    @classmethod
    def validar_hora_actualizacion(cls, value: str) -> str:
        return validar_hora_hhmm(value)
