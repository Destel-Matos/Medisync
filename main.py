from pathlib import Path
from typing import Optional
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from domain.models import ReservaRequest, ActualizarCitaRequest
from application.services.servicio_citas import ServicioCitas
from infrastructure.adapters.reserva_adapter import SQLiteReservaAdapter
from infrastructure.auth import authenticate, create_staff_user, get_current_user, init_auth_db, register_patient, require_roles
from infrastructure.auth_models import RegisterRequest, LoginRequest, StaffUserRequest

app = FastAPI(title="MediSync API", version="0.3.0")
BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
adapter = SQLiteReservaAdapter(str(BASE_DIR / "medisync.db"))
servicio = ServicioCitas(adapter)
init_auth_db()

@app.get("/api/health")
def health():
    return {"status":"ok","application":"MediSync API"}

@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def auth_register(datos: RegisterRequest):
    user = register_patient(datos.nombre, datos.email, datos.password)
    session = authenticate(datos.email, datos.password)
    return {**session, "user":user}

@app.post("/api/auth/login")
def auth_login(datos: LoginRequest):
    return authenticate(datos.email, datos.password)

@app.get("/api/auth/me")
def auth_me(user: dict = Depends(get_current_user)):
    return user

@app.post("/api/admin/users", status_code=status.HTTP_201_CREATED)
def admin_create_user(datos: StaffUserRequest, admin: dict = Depends(require_roles("ADMIN"))):
    return create_staff_user(datos.nombre, datos.email, datos.password, datos.rol)

@app.get("/api/medicos")
def get_medicos(especialidad: Optional[str] = None, user: dict = Depends(get_current_user)):
    return servicio.obtener_medicos(especialidad)

@app.get("/api/citas/disponibilidad")
def get_disponibilidad(medico_id: int = Query(...), fecha: str = Query(...), user: dict = Depends(get_current_user)):
    return {"medico_id":medico_id,"fecha":fecha,"horarios_disponibles":servicio.consultar_disponibilidad(medico_id,fecha)}

@app.post("/api/citas/reservar", status_code=status.HTTP_201_CREATED)
def post_reservar_cita(datos: ReservaRequest, user: dict = Depends(require_roles("PACIENTE"))):
    if datos.paciente_email.lower()!=user["email"].lower() or datos.paciente_nombre.strip().lower()!=user["nombre"].strip().lower():
        raise HTTPException(status_code=403, detail="Solo puedes reservar citas con los datos de tu cuenta.")
    try:
        return servicio.agendar_cita(datos)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.get("/api/citas")
def get_citas(user: dict = Depends(get_current_user)):
    citas=servicio.obtener_todas_las_citas()
    if user["rol"]=="PACIENTE":
        return [c for c in citas if c["paciente_email"].lower()==user["email"].lower()]
    if user["rol"]=="MEDICO":
        return [c for c in citas if c["medico_nombre"].lower()==user["nombre"].lower()]
    return citas

@app.put("/api/citas/{cita_id}")
def put_cita(cita_id: int, datos: ActualizarCitaRequest, user: dict = Depends(get_current_user)):
    cita = servicio.obtener_cita(cita_id)
    if not cita:
        raise HTTPException(status_code=404, detail="No se encontró la cita.")
    if user["rol"] != "ADMIN" and (user["rol"] != "PACIENTE" or cita["paciente_email"].lower() != user["email"].lower()):
        raise HTTPException(status_code=403, detail="No tienes permiso para modificar esta cita.")
    if cita["estado"] != "CONFIRMADA":
        raise HTTPException(status_code=409, detail="Solo se pueden modificar citas confirmadas.")
    if not any(m["id"] == datos.medico_id for m in servicio.obtener_medicos()):
        raise HTTPException(status_code=404, detail="No se encontró el médico seleccionado.")
    try:
        return servicio.actualizar_cita(cita_id, datos.medico_id, datos.fecha, datos.hora)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@app.delete("/api/citas/{cita_id}")
def delete_cita(cita_id: int, user: dict = Depends(get_current_user)):
    cita = servicio.obtener_cita(cita_id)
    if not cita:
        raise HTTPException(status_code=404, detail="No se encontró la cita.")
    if user["rol"] != "ADMIN" and (user["rol"] != "PACIENTE" or cita["paciente_email"].lower() != user["email"].lower()):
        raise HTTPException(status_code=403, detail="No tienes permiso para cancelar esta cita.")
    try:
        return servicio.cancelar_cita(cita_id)
    except LookupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.get("/api/expedientes/{paciente_nombre}")
def get_expediente(paciente_nombre: str, user: dict = Depends(require_roles("MEDICO","ADMIN"))):
    try:
        return servicio.obtener_expediente(paciente_nombre,user["rol"])
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
else:
    @app.get("/", response_class=HTMLResponse)
    def servir_interfaz():
        return (BASE_DIR/"infrastructure"/"web"/"index.html").read_text(encoding="utf-8")
