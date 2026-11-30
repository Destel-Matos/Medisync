import sqlite3
from datetime import datetime
from typing import List, Dict, Any, Optional
from application.ports.reserva_port import ReservaPort
from application.services.servicio_citas import hash_password

class SQLiteReservaAdapter(ReservaPort):
    def __init__(self, db_path: str = "medisync.db"):
        self.db_path = db_path
        self._inicializar_bd()

    def _conectar(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _inicializar_bd(self):
        with self._conectar() as conn:
            cursor = conn.cursor()
            cursor.executescript("""
                CREATE TABLE IF NOT EXISTS medicos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT NOT NULL,
                    especialidad TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS usuarios (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    rol TEXT NOT NULL,
                    medico_id INTEGER NULL
                );

                CREATE TABLE IF NOT EXISTS citas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    paciente_nombre TEXT NOT NULL,
                    paciente_email TEXT NOT NULL,
                    medico_id INTEGER NOT NULL,
                    fecha TEXT NOT NULL,
                    hora TEXT NOT NULL,
                    estado TEXT DEFAULT 'CONFIRMADA',
                    FOREIGN KEY (medico_id) REFERENCES medicos(id)
                );

                CREATE UNIQUE INDEX IF NOT EXISTS idx_cita_activa_unica
                ON citas(medico_id, fecha, hora)
                WHERE estado = 'CONFIRMADA';

                CREATE TABLE IF NOT EXISTS expedientes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    paciente_email TEXT UNIQUE NOT NULL,
                    paciente_nombre TEXT NOT NULL,
                    tipo_sangre TEXT NOT NULL,
                    alergias TEXT NOT NULL,
                    antecedentes TEXT NOT NULL,
                    notas_consulta TEXT NOT NULL,
                    actualizado_en TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS notificaciones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    usuario_email TEXT NOT NULL,
                    mensaje TEXT NOT NULL,
                    fecha_envio TEXT NOT NULL
                );
            """)

            if cursor.execute("SELECT COUNT(*) FROM medicos").fetchone()[0] == 0:
                cursor.executemany(
                    "INSERT INTO medicos (nombre, especialidad) VALUES (?, ?)",
                    [
                        ("Dra. Laura Méndez", "Cardiología"),
                        ("Dr. Carlos Gómez", "Pediatría"),
                        ("Dra. Ana Sofía Reyes", "Medicina General"),
                        ("Dr. Roberto Santana", "Dermatología")
                    ]
                )

            if cursor.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0:
                pwd_demo = hash_password("1234")
                cursor.executemany(
                    "INSERT INTO usuarios (nombre, email, password_hash, rol, medico_id) VALUES (?, ?, ?, ?, ?)",
                    [
                        ("Juan Pérez", "paciente@medisync.com", pwd_demo, "PACIENTE", None),
                        ("Dra. Ana Sofía Reyes", "medico@medisync.com", pwd_demo, "MEDICO", 3),
                        ("Admin Institucional", "admin@medisync.com", pwd_demo, "ADMIN", None)
                    ]
                )

            if cursor.execute("SELECT COUNT(*) FROM expedientes").fetchone()[0] == 0:
                cursor.execute(
                    """INSERT INTO expedientes (paciente_email, paciente_nombre, tipo_sangre, alergias, antecedentes, notas_consulta, actualizado_en)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    ("paciente@medisync.com", "Juan Pérez", "O+", "Penicilina", "Hipertensión leve controlada", "Paciente estable, continuar monitoreo.", "2026-10-15 10:00")
                )
            conn.commit()

    def buscar_usuario_por_email(self, email: str) -> Optional[Dict[str, Any]]:
        with self._conectar() as conn:
            row = conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
            return dict(row) if row else None

    def crear_usuario(self, nombre: str, email: str, password_hash: str, rol: str, medico_id: Optional[int] = None) -> Dict[str, Any]:
        with self._conectar() as conn:
            cursor = conn.execute(
                "INSERT INTO usuarios (nombre, email, password_hash, rol, medico_id) VALUES (?, ?, ?, ?, ?)",
                (nombre, email, password_hash, rol, medico_id)
            )
            conn.commit()
            row = conn.execute("SELECT * FROM usuarios WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def listar_medicos(self, especialidad: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._conectar() as conn:
            if especialidad:
                rows = conn.execute("SELECT * FROM medicos WHERE especialidad = ?", (especialidad,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM medicos").fetchall()
            return [dict(r) for r in rows]

    def crear_medico(self, nombre: str, especialidad: str) -> Dict[str, Any]:
        with self._conectar() as conn:
            cursor = conn.execute("INSERT INTO medicos (nombre, especialidad) VALUES (?, ?)", (nombre, especialidad))
            conn.commit()
            row = conn.execute("SELECT * FROM medicos WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def obtener_horarios_ocupados(self, medico_id: int, fecha: str) -> List[str]:
        with self._conectar() as conn:
            rows = conn.execute(
                "SELECT hora FROM citas WHERE medico_id = ? AND fecha = ? AND estado = 'CONFIRMADA'",
                (medico_id, fecha)
            ).fetchall()
            return [r["hora"] for r in rows]

    def guardar_cita(self, paciente_nombre: str, paciente_email: str, medico_id: int, fecha: str, hora: str) -> Dict[str, Any]:
        with self._conectar() as conn:
            try:
                cursor = conn.execute(
                    "INSERT INTO citas (paciente_nombre, paciente_email, medico_id, fecha, hora) VALUES (?, ?, ?, ?, ?)",
                    (paciente_nombre, paciente_email, medico_id, fecha, hora)
                )
                cita_id = cursor.lastrowid
                conn.commit()
                row = conn.execute(
                    """SELECT c.id, c.paciente_nombre, c.paciente_email, c.medico_id,
                              m.nombre AS medico_nombre, m.especialidad, c.fecha, c.hora, c.estado
                       FROM citas c JOIN medicos m ON c.medico_id = m.id WHERE c.id = ?""",
                    (cita_id,)
                ).fetchone()
                return dict(row)
            except sqlite3.IntegrityError:
                raise ValueError("Error de integridad (RNF-03): El horario acaba de ser ocupado.")

    def cancelar_cita(self, cita_id: int, usuario_email: str, rol: str) -> Dict[str, Any]:
        with self._conectar() as conn:
            row = conn.execute("SELECT * FROM citas WHERE id = ?", (cita_id,)).fetchone()
            if not row:
                raise LookupError("La cita especificada no existe.")
            cita = dict(row)
            if rol == "PACIENTE" and cita["paciente_email"] != usuario_email:
                raise PermissionError("No tienes permiso para cancelar citas de otro paciente.")
            conn.execute("UPDATE citas SET estado = 'CANCELADA' WHERE id = ?", (cita_id,))
            conn.commit()
            cita["estado"] = "CANCELADA"
            return cita

    def listar_citas(self, paciente_email: Optional[str] = None, medico_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._conectar() as conn:
            query = """SELECT c.id, c.paciente_nombre, c.paciente_email, c.medico_id,
                              m.nombre AS medico_nombre, m.especialidad, c.fecha, c.hora, c.estado
                       FROM citas c JOIN medicos m ON c.medico_id = m.id"""
            params: list = []
            if paciente_email:
                query += " WHERE c.paciente_email = ?"
                params.append(paciente_email)
            elif medico_id:
                query += " WHERE c.medico_id = ?"
                params.append(medico_id)
            query += " ORDER BY c.fecha DESC, c.hora ASC"
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def consultar_expediente(self, criterio: str) -> Optional[Dict[str, Any]]:
        with self._conectar() as conn:
            c = criterio.strip()
            row = conn.execute(
                "SELECT * FROM expedientes WHERE LOWER(paciente_email) = LOWER(?) OR LOWER(paciente_nombre) LIKE LOWER(?)",
                (c, f"%{c}%")
            ).fetchone()
            return dict(row) if row else None

    def guardar_expediente(self, paciente_email: str, paciente_nombre: str, tipo_sangre: str, alergias: str, antecedentes: str, notas_consulta: str) -> Dict[str, Any]:
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
        with self._conectar() as conn:
            conn.execute(
                """INSERT INTO expedientes (paciente_email, paciente_nombre, tipo_sangre, alergias, antecedentes, notas_consulta, actualizado_en)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(paciente_email) DO UPDATE SET
                     paciente_nombre = excluded.paciente_nombre,
                     tipo_sangre = excluded.tipo_sangre,
                     alergias = excluded.alergias,
                     antecedentes = excluded.antecedentes,
                     notas_consulta = excluded.notas_consulta,
                     actualizado_en = excluded.actualizado_en""",
                (paciente_email, paciente_nombre, tipo_sangre, alergias, antecedentes, notas_consulta, ahora)
            )
            conn.commit()
            row = conn.execute("SELECT * FROM expedientes WHERE paciente_email = ?", (paciente_email,)).fetchone()
            return dict(row)

    def registrar_notificacion(self, usuario_email: str, mensaje: str) -> None:
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
        with self._conectar() as conn:
            conn.execute(
                "INSERT INTO notificaciones (usuario_email, mensaje, fecha_envio) VALUES (?, ?, ?)",
                (usuario_email, mensaje, ahora)
            )
            conn.commit()

    def listar_notificaciones(self, usuario_email: str) -> List[Dict[str, Any]]:
        with self._conectar() as conn:
            rows = conn.execute(
                "SELECT * FROM notificaciones WHERE usuario_email = ? ORDER BY id DESC LIMIT 10",
                (usuario_email,)
            ).fetchall()
            return [dict(r) for r in rows]