from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Header, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from domain.models import ReservaRequest
from application.services.servicio_citas import ServicioCitas
from infrastructure.adapters.reserva_adapter import SQLiteReservaAdapter

app = FastAPI(title="MediSync API", version="0.2.0")
BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
adapter = SQLiteReservaAdapter(str(BASE_DIR / "medisync.db"))
servicio = ServicioCitas(adapter)

@app.get("/api/health")
def health():
    return {"status": "ok", "application": "MediSync API"}

@app.get("/api/medicos")
def get_medicos(especialidad: Optional[str] = None):
    return servicio.obtener_medicos(especialidad)

@app.get("/api/citas/disponibilidad")
def get_disponibilidad(medico_id: int = Query(...), fecha: str = Query(...)):
    horarios = servicio.consultar_disponibilidad(medico_id, fecha)
    return {"medico_id": medico_id, "fecha": fecha, "horarios_disponibles": horarios}

@app.post("/api/citas/reservar", status_code=status.HTTP_201_CREATED)
def post_reservar_cita(datos: ReservaRequest):
    try:
        return servicio.agendar_cita(datos)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

@app.get("/api/citas")
def get_citas():
    return servicio.obtener_todas_las_citas()

@app.get("/api/expedientes/{paciente_nombre}")
def get_expediente(paciente_nombre: str, x_rol: str = Header(default="PACIENTE")):
    try:
        return servicio.obtener_expediente(paciente_nombre, x_rol.upper())
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

# En desarrollo Vite sirve el frontend en :5173. Para presentar, FastAPI sirve frontend/dist.
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
else:
    @app.get("/", response_class=HTMLResponse)
    def servir_interfaz():
        legacy = BASE_DIR / "infrastructure" / "web" / "index.html"
        return legacy.read_text(encoding="utf-8")
