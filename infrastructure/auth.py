import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "medisync.db"
SECRET = os.getenv("MEDISYNC_SECRET_KEY", "DEV-ONLY-change-this-secret-before-deployment")
bearer = HTTPBearer(auto_error=False)

def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_auth_db():
    with _connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL,
            rol TEXT NOT NULL CHECK (rol IN ('PACIENTE','MEDICO','ADMIN')),
            activo INTEGER NOT NULL DEFAULT 1, creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        conn.commit()

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return _b64(salt) + "$" + _b64(digest)

def _verify_password(password: str, stored: str) -> bool:
    try:
        salt_s, digest_s = stored.split("$", 1)
        salt = base64.urlsafe_b64decode(salt_s + "=" * (-len(salt_s) % 4))
        expected = base64.urlsafe_b64decode(digest_s + "=" * (-len(digest_s) % 4))
        actual = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False

def _token(user: dict[str, Any]) -> str:
    header = _b64(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
    payload = _b64(json.dumps({"sub":user["id"],"email":user["email"],"rol":user["rol"],
                               "nombre":user["nombre"],"exp":int(time.time())+28800}).encode())
    signing = header + "." + payload
    signature = _b64(hmac.new(SECRET.encode(), signing.encode(), hashlib.sha256).digest())
    return signing + "." + signature

def _decode_token(token: str) -> dict[str, Any]:
    try:
        header, payload, signature = token.split(".")
        signing = header + "." + payload
        expected = _b64(hmac.new(SECRET.encode(), signing.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Firma inválida")
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if data.get("exp", 0) < time.time():
            raise ValueError("Token expirado")
        return data
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Sesión inválida o expirada.") from exc

def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Debes iniciar sesión.")
    data = _decode_token(credentials.credentials)
    with _connect() as conn:
        row = conn.execute("SELECT id,nombre,email,rol,activo FROM usuarios WHERE id=?", (data["sub"],)).fetchone()
    if not row or not row["activo"]:
        raise HTTPException(status_code=401, detail="La cuenta no está disponible.")
    return dict(row)

def require_roles(*roles: str):
    def dependency(user: dict = Depends(get_current_user)):
        if user["rol"] not in roles:
            raise HTTPException(status_code=403, detail="No tienes permisos para realizar esta acción.")
        return user
    return dependency

def register_patient(nombre: str, email: str, password: str):
    if len(nombre.strip()) < 2:
        raise HTTPException(status_code=422, detail="El nombre debe tener al menos 2 caracteres.")
    if len(password) < 8:
        raise HTTPException(status_code=422, detail="La contraseña debe tener al menos 8 caracteres.")
    try:
        with _connect() as conn:
            cur = conn.execute("INSERT INTO usuarios(nombre,email,password_hash,rol) VALUES(?,?,?,'PACIENTE')",
                               (nombre.strip(), email.strip().lower(), _hash_password(password)))
            conn.commit()
            return {"id":cur.lastrowid,"nombre":nombre.strip(),"email":email.strip().lower(),"rol":"PACIENTE"}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Ya existe una cuenta con ese correo electrónico.") from exc

def authenticate(email: str, password: str):
    with _connect() as conn:
        row = conn.execute("SELECT id,nombre,email,rol,password_hash,activo FROM usuarios WHERE email=? COLLATE NOCASE",
                           (email.strip(),)).fetchone()
    if not row or not row["activo"] or not _verify_password(password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Correo electrónico o contraseña incorrectos.")
    user = {k:row[k] for k in ("id","nombre","email","rol")}
    return {"access_token":_token(user),"token_type":"bearer","user":user}

def create_staff_user(nombre: str, email: str, password: str, rol: str):
    if rol not in ("MEDICO","ADMIN"):
        raise HTTPException(status_code=422, detail="El rol debe ser MEDICO o ADMIN.")
    if len(password) < 8:
        raise HTTPException(status_code=422, detail="La contraseña debe tener al menos 8 caracteres.")
    try:
        with _connect() as conn:
            cur = conn.execute("INSERT INTO usuarios(nombre,email,password_hash,rol) VALUES(?,?,?,?)",
                               (nombre.strip(),email.strip().lower(),_hash_password(password),rol))
            conn.commit()
            return {"id":cur.lastrowid,"nombre":nombre.strip(),"email":email.strip().lower(),"rol":rol}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Ya existe una cuenta con ese correo electrónico.") from exc
