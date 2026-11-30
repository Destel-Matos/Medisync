from pydantic import BaseModel, Field

class RegistroRequest(BaseModel):
    nombre: str = Field(..., min_length=2)
    email: str = Field(..., min_length=5)
    password: str = Field(..., min_length=4)

class LoginRequest(BaseModel):
    email: str
    password: str

class ReservaRequest(BaseModel):
    medico_id: int
    fecha: str       # YYYY-MM-DD
    hora: str        # HH:MM

class ExpedienteRequest(BaseModel):
    paciente_email: str
    paciente_nombre: str
    tipo_sangre: str
    alergias: str
    antecedentes: str
    notas_consulta: str

class MedicoCreateRequest(BaseModel):
    nombre: str = Field(..., min_length=3)
    especialidad: str = Field(..., min_length=3)