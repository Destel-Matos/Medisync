from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Optional
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from domain.models import ReservaRequest, ActualizarCitaRequest
from application.services.servicio_citas import ServicioCitas
from infrastructure.adapters.reserva_adapter import SQLiteReservaAdapter
from infrastructure.auth import authenticate, create_staff_user, get_current_user, init_auth_db, register_patient, require_roles
from infrastructure.auth_models import RegisterRequest, LoginRequest, StaffUserRequest
from infrastructure.admin_models import MedicoCreate, MedicoUpdate, MedicoAccountCreate, ExpedienteUpsert, ConfiguracionUpdate

app = FastAPI(title="MediSync API", version="0.5.0")
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "medisync.db"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
adapter = SQLiteReservaAdapter(str(DB_PATH))
servicio = ServicioCitas(adapter)
init_auth_db()

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_admin_schema():
    with db() as conn:
        columns = {r["name"] for r in conn.execute("PRAGMA table_info(medicos)")}
        if "usuario_id" not in columns:
            conn.execute("ALTER TABLE medicos ADD COLUMN usuario_id INTEGER")
        if "activo" not in columns:
            conn.execute("ALTER TABLE medicos ADD COLUMN activo INTEGER NOT NULL DEFAULT 1")
        if "paciente_email" not in {r["name"] for r in conn.execute("PRAGMA table_info(expedientes)")}:
            conn.execute("ALTER TABLE expedientes ADD COLUMN paciente_email TEXT")
        conn.execute("""CREATE TABLE IF NOT EXISTS configuracion (
            clave TEXT PRIMARY KEY, valor TEXT NOT NULL, actualizado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        defaults = {
            "nombre_clinica": "MediSync Centro Médico",
            "telefono": "",
            "email_contacto": "contacto@medisync.com",
            "direccion": "",
            "duracion_cita_minutos": "30",
            "hora_inicio": "08:00",
            "hora_fin": "17:00"
        }
        for key, value in defaults.items():
            conn.execute("INSERT OR IGNORE INTO configuracion(clave,valor) VALUES(?,?)", (key, value))
        conn.commit()

init_admin_schema()

@app.get("/api/health")
def health():
    medicos_activos = len(servicio.obtener_medicos())
    return {
        "status": "ok",
        "application": "MediSync API",
        "version": app.version,
        "database": "connected",
        "medicos_activos": medicos_activos,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }

@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def auth_register(datos: RegisterRequest):
    user = register_patient(datos.nombre, datos.email, datos.password)
    session = authenticate(datos.email, datos.password)
    return {**session, "user": user}

@app.post("/api/auth/login")
def auth_login(datos: LoginRequest):
    return authenticate(datos.email, datos.password)

@app.get("/api/auth/me")
def auth_me(user: dict = Depends(get_current_user)):
    return user

@app.post("/api/admin/users", status_code=status.HTTP_201_CREATED)
def admin_create_user(datos: StaffUserRequest, admin: dict = Depends(require_roles("ADMIN"))):
    if datos.rol == "MEDICO":
        raise HTTPException(status_code=422, detail="Crea los médicos desde el módulo Médicos para vincular su cuenta profesional.")
    return create_staff_user(datos.nombre, datos.email, datos.password, datos.rol)

@app.get("/api/medicos")
def get_medicos(especialidad: Optional[str] = None, user: dict = Depends(get_current_user)):
    return servicio.obtener_medicos(especialidad)

@app.get("/api/admin/medicos")
def admin_list_medicos(admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        rows = conn.execute("""SELECT m.id,m.nombre,m.especialidad,m.activo,u.email,u.id AS usuario_id
            FROM medicos m LEFT JOIN usuarios u ON u.id=m.usuario_id ORDER BY m.nombre""").fetchall()
        return [dict(r) for r in rows]

@app.post("/api/admin/medicos", status_code=status.HTTP_201_CREATED)
def admin_add_medico(datos: MedicoCreate, admin: dict = Depends(require_roles("ADMIN"))):
    user = create_staff_user(datos.nombre, datos.email, datos.password, "MEDICO")
    try:
        with db() as conn:
            cur = conn.execute("INSERT INTO medicos(nombre,especialidad,usuario_id,activo) VALUES(?,?,?,1)",
                               (datos.nombre.strip(), datos.especialidad.strip(), user["id"]))
            conn.commit()
            return {"id": cur.lastrowid, "nombre": datos.nombre.strip(), "especialidad": datos.especialidad.strip(),
                    "email": user["email"], "usuario_id": user["id"], "activo": 1}
    except Exception:
        with db() as conn:
            conn.execute("DELETE FROM usuarios WHERE id=?", (user["id"],))
            conn.commit()
        raise

@app.post("/api/admin/medicos/{medico_id}/cuenta", status_code=status.HTTP_201_CREATED)
def admin_link_medico_account(medico_id: int, datos: MedicoAccountCreate, admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        doctor = conn.execute("SELECT nombre,usuario_id,activo FROM medicos WHERE id=?", (medico_id,)).fetchone()
    if not doctor:
        raise HTTPException(status_code=404, detail="No se encontró el perfil médico.")
    if doctor["usuario_id"]:
        raise HTTPException(status_code=409, detail="Este médico ya tiene una cuenta vinculada.")
    if not doctor["activo"]:
        raise HTTPException(status_code=409, detail="Activa el perfil médico antes de crear su acceso.")
    user = create_staff_user(doctor["nombre"], datos.email, datos.password, "MEDICO")
    try:
        with db() as conn:
            conn.execute("UPDATE medicos SET usuario_id=? WHERE id=?", (user["id"], medico_id))
            conn.commit()
    except Exception:
        with db() as conn:
            conn.execute("DELETE FROM usuarios WHERE id=?", (user["id"],))
            conn.commit()
        raise
    return {"id":medico_id,"nombre":doctor["nombre"],"email":user["email"],"usuario_id":user["id"],"activo":1}

@app.put("/api/admin/medicos/{medico_id}")
def admin_update_medico(medico_id: int, datos: MedicoUpdate, admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        row = conn.execute("SELECT usuario_id FROM medicos WHERE id=?", (medico_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="No se encontró el médico.")
        conn.execute("UPDATE medicos SET nombre=?,especialidad=? WHERE id=?",
                     (datos.nombre.strip(), datos.especialidad.strip(), medico_id))
        if row["usuario_id"]:
            conn.execute("UPDATE usuarios SET nombre=? WHERE id=?", (datos.nombre.strip(), row["usuario_id"]))
        conn.commit()
    return {"id": medico_id, "nombre": datos.nombre.strip(), "especialidad": datos.especialidad.strip()}

@app.patch("/api/admin/medicos/{medico_id}/estado")
def admin_toggle_medico(medico_id: int, activo: bool = Query(...), admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        row = conn.execute("SELECT usuario_id FROM medicos WHERE id=?", (medico_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="No se encontró el médico.")
        conn.execute("UPDATE medicos SET activo=? WHERE id=?", (int(activo), medico_id))
        if row["usuario_id"]:
            conn.execute("UPDATE usuarios SET activo=? WHERE id=?", (int(activo), row["usuario_id"]))
        conn.commit()
    return {"id": medico_id, "activo": activo}

@app.get("/api/admin/pacientes")
def admin_list_patients(admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        rows = conn.execute("""SELECT u.id,u.nombre,u.email,u.activo,u.creado_en,
            COUNT(c.id) AS total_citas, MAX(c.fecha) AS ultima_cita
            FROM usuarios u LEFT JOIN citas c ON LOWER(c.paciente_email)=LOWER(u.email)
            WHERE u.rol='PACIENTE' GROUP BY u.id ORDER BY u.nombre""").fetchall()
        return [dict(r) for r in rows]


@app.get("/api/medico/pacientes")
def doctor_patients(user: dict = Depends(require_roles("MEDICO"))):
    with db() as conn:
        doctor = conn.execute("SELECT id FROM medicos WHERE usuario_id=? AND activo=1", (user["id"],)).fetchone()
        if not doctor:
            raise HTTPException(status_code=403, detail="Tu cuenta no está vinculada a un perfil médico activo.")
        rows = conn.execute("""SELECT c.paciente_nombre AS nombre,c.paciente_email AS email,
            COUNT(c.id) AS total_citas,MAX(c.fecha) AS ultima_cita
            FROM citas c WHERE c.medico_id=? GROUP BY LOWER(c.paciente_email)
            ORDER BY c.paciente_nombre""", (doctor["id"],)).fetchall()
        return [dict(r) for r in rows]

@app.get("/api/medico/expedientes")
def doctor_records(user: dict = Depends(require_roles("MEDICO"))):
    with db() as conn:
        doctor = conn.execute("SELECT id FROM medicos WHERE usuario_id=? AND activo=1", (user["id"],)).fetchone()
        if not doctor:
            raise HTTPException(status_code=403, detail="Tu cuenta no está vinculada a un perfil médico activo.")
        rows = conn.execute("""SELECT DISTINCT e.* FROM expedientes e
            JOIN citas c ON LOWER(c.paciente_email)=LOWER(e.paciente_email)
            WHERE c.medico_id=? ORDER BY e.paciente_nombre""", (doctor["id"],)).fetchall()
        return [dict(r) for r in rows]

@app.get("/api/admin/expedientes")
def admin_list_records(admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        rows = conn.execute("SELECT * FROM expedientes ORDER BY paciente_nombre").fetchall()
        return [dict(r) for r in rows]

@app.post("/api/admin/expedientes", status_code=status.HTTP_201_CREATED)
def admin_save_record(datos: ExpedienteUpsert, admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        patient = conn.execute("SELECT id FROM usuarios WHERE email=? COLLATE NOCASE AND rol='PACIENTE'",
                               (datos.paciente_email,)).fetchone()
        if not patient:
            raise HTTPException(status_code=404, detail="No existe un paciente registrado con ese correo.")
        conn.execute("""INSERT INTO expedientes(paciente_nombre,paciente_email,tipo_sangre,alergias,antecedentes,ultima_consulta)
            VALUES(?,?,?,?,?,?) ON CONFLICT(paciente_nombre) DO UPDATE SET
            paciente_email=excluded.paciente_email,tipo_sangre=excluded.tipo_sangre,
            alergias=excluded.alergias,antecedentes=excluded.antecedentes,ultima_consulta=excluded.ultima_consulta""",
            (datos.paciente_nombre.strip(), datos.paciente_email.lower(), datos.tipo_sangre,
             datos.alergias, datos.antecedentes, datos.ultima_consulta))
        conn.commit()
        row = conn.execute("SELECT * FROM expedientes WHERE paciente_nombre=?", (datos.paciente_nombre.strip(),)).fetchone()
        return dict(row)

@app.get("/api/admin/configuracion")
def admin_get_settings(admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        return {r["clave"]: r["valor"] for r in conn.execute("SELECT clave,valor FROM configuracion")}

@app.put("/api/admin/configuracion")
def admin_update_settings(datos: ConfiguracionUpdate, admin: dict = Depends(require_roles("ADMIN"))):
    values = datos.model_dump()
    with db() as conn:
        for key, value in values.items():
            conn.execute("""INSERT INTO configuracion(clave,valor,actualizado_en) VALUES(?,?,CURRENT_TIMESTAMP)
                ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor,actualizado_en=CURRENT_TIMESTAMP""",
                (key, str(value)))
        conn.commit()
    return values

@app.get("/api/admin/usuarios")
def admin_list_users(admin: dict = Depends(require_roles("ADMIN"))):
    with db() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT id,nombre,email,rol,activo,creado_en FROM usuarios ORDER BY creado_en DESC")]

@app.patch("/api/admin/usuarios/{user_id}/estado")
def admin_toggle_user(user_id: int, activo: bool = Query(...), admin: dict = Depends(require_roles("ADMIN"))):
    if user_id == admin["id"] and not activo:
        raise HTTPException(status_code=409, detail="No puedes desactivar tu propia cuenta.")
    with db() as conn:
        user = conn.execute("SELECT rol FROM usuarios WHERE id=?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="No se encontró el usuario.")
        conn.execute("UPDATE usuarios SET activo=? WHERE id=?", (int(activo), user_id))
        if user["rol"] == "MEDICO":
            conn.execute("UPDATE medicos SET activo=? WHERE usuario_id=?", (int(activo), user_id))
        conn.commit()
    return {"id": user_id, "activo": activo}

@app.get("/api/citas/disponibilidad")
def get_disponibilidad(medico_id: int = Query(...), fecha: str = Query(...), user: dict = Depends(get_current_user)):
    return {"medico_id": medico_id, "fecha": fecha, "horarios_disponibles": servicio.consultar_disponibilidad(medico_id, fecha)}

@app.post("/api/citas/reservar", status_code=status.HTTP_201_CREATED)
def post_reservar_cita(datos: ReservaRequest, user: dict = Depends(require_roles("PACIENTE"))):
    if datos.paciente_email.lower() != user["email"].lower() or datos.paciente_nombre.strip().lower() != user["nombre"].strip().lower():
        raise HTTPException(status_code=403, detail="Solo puedes reservar citas con los datos de tu cuenta.")
    try:
        return servicio.agendar_cita(datos)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.get("/api/citas")
def get_citas(user: dict = Depends(get_current_user)):
    citas = servicio.obtener_todas_las_citas()
    if user["rol"] == "PACIENTE":
        return [c for c in citas if c["paciente_email"].lower() == user["email"].lower()]
    if user["rol"] == "MEDICO":
        with db() as conn:
            doctor = conn.execute("SELECT id FROM medicos WHERE usuario_id=? AND activo=1", (user["id"],)).fetchone()
        return [c for c in citas if doctor and c["medico_id"] == doctor["id"]]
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
def get_expediente(paciente_nombre: str, user: dict = Depends(require_roles("MEDICO", "ADMIN"))):
    if user["rol"] == "MEDICO":
        with db() as conn:
            doctor = conn.execute("SELECT id FROM medicos WHERE usuario_id=? AND activo=1", (user["id"],)).fetchone()
            row = conn.execute("""SELECT DISTINCT e.* FROM expedientes e
                JOIN citas c ON LOWER(c.paciente_email)=LOWER(e.paciente_email)
                WHERE c.medico_id=? AND LOWER(e.paciente_nombre)=LOWER(?) LIMIT 1""",
                (doctor["id"] if doctor else -1, paciente_nombre.strip())).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="No existe un expediente asociado a un paciente de tu agenda.")
        return dict(row)
    try:
        return servicio.obtener_expediente(paciente_nombre, user["rol"])
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
else:
    @app.get("/", response_class=HTMLResponse)
    def servir_interfaz():
        return (BASE_DIR / "infrastructure" / "web" / "index.html").read_text(encoding="utf-8")
