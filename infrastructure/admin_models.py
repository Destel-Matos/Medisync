from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

class MedicoCreate(BaseModel):
    nombre: str = Field(min_length=3, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    especialidad: str = Field(min_length=3, max_length=100)

class MedicoUpdate(BaseModel):
    nombre: str = Field(min_length=3, max_length=120)
    especialidad: str = Field(min_length=3, max_length=100)

class ExpedienteUpsert(BaseModel):
    paciente_nombre: str = Field(min_length=2, max_length=120)
    paciente_email: EmailStr
    tipo_sangre: str = Field(default="No especificado", max_length=20)
    alergias: str = Field(default="No registradas", max_length=2000)
    antecedentes: str = Field(default="No registrados", max_length=4000)
    ultima_consulta: str = Field(default="Sin consultas registradas", max_length=500)

class ConfiguracionUpdate(BaseModel):
    nombre_clinica: str = Field(min_length=2, max_length=120)
    telefono: str = Field(default="", max_length=40)
    email_contacto: EmailStr
    direccion: str = Field(default="", max_length=250)
    duracion_cita_minutos: int = Field(default=30, ge=10, le=120)
    hora_inicio: str = Field(default="08:00", min_length=5, max_length=5)
    hora_fin: str = Field(default="17:00", min_length=5, max_length=5)

    @field_validator("hora_inicio", "hora_fin")
    @classmethod
    def validar_hora(cls, value: str) -> str:
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError("La hora debe tener el formato HH:MM de 24 horas.") from exc
        return value

    @model_validator(mode="after")
    def validar_jornada(self):
        inicio = datetime.strptime(self.hora_inicio, "%H:%M")
        fin = datetime.strptime(self.hora_fin, "%H:%M")
        if fin <= inicio:
            raise ValueError("La hora de cierre debe ser posterior a la hora de apertura.")
        return self

class MedicoAccountCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
