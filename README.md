# MediSync — Sistema de Gestión de Citas Médicas

MediSync es un proyecto académico para la gestión y coordinación de servicios médicos. Conserva el backend Python/FastAPI y SQLite e incorpora un frontend React + TypeScript + Vite.

## Tecnologías
- Frontend: React 18, TypeScript, Vite y Lucide React.
- Backend: Python, FastAPI y Pydantic.
- Persistencia: SQLite.
- Arquitectura: separación por capas con puertos y adaptadores para reservas.
- Pruebas backend: pytest.

## Estructura
- `domain/`: modelos y validaciones.
- `application/`: puertos y servicios/casos de uso.
- `infrastructure/adapters/`: adaptador SQLite.
- `frontend/src/`: interfaz React, estilos y cliente API.
- `tests/`: pruebas del backend.

## Requisitos
- Python 3.10 o superior.
- Node.js 20 LTS o superior y npm.

## Ejecutar en desarrollo

Terminal 1 — API:

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Terminal 2 — interfaz:

```bash
cd frontend
npm install
npm run dev
```

Abrir http://localhost:5173. Vite redirige las solicitudes `/api` al backend en http://127.0.0.1:8000. La documentación de la API está en http://127.0.0.1:8000/docs.

## Construir para presentación

```bash
cd frontend
npm run build
cd ..
uvicorn main:app --host 0.0.0.0 --port 8000
```

Si existe `frontend/dist`, FastAPI sirve el frontend compilado en la ruta raíz. SQLite crea `medisync.db` al iniciar.

## Verificaciones

```bash
pytest -v
cd frontend
npm run build
```

## Alcance y seguridad

La aplicación incluye autenticación por roles, reserva/edición/cancelación de citas, directorio de médicos, gestión administrativa de médicos y cuentas, consulta de pacientes, gestión de expedientes y configuración general del centro. Las cuentas médicas creadas desde el panel quedan vinculadas a su perfil profesional. Las notificaciones siguen siendo simuladas por consola; no se envían correos. La configuración general se persiste y los parámetros de hora de apertura, cierre y duración de cita gobiernan los horarios disponibles y la validación de reservas. Los expedientes iniciales son datos demostrativos y deben sustituirse por información autorizada antes de cualquier piloto.

## Autenticación y roles

- El registro público crea exclusivamente cuentas de **PACIENTE**.
- Los endpoints de citas y expedientes requieren sesión autenticada y validan el rol en el backend.
- Las contraseñas se almacenan con hash scrypt y sal aleatoria; nunca se guardan en texto plano.
- Los tokens de acceso expiran en 8 horas. El frontend mantiene la sesión en `sessionStorage`.
- Las cuentas médicas deben crearse desde el módulo **Médicos** para vincularlas a su perfil y agenda.\n- El administrador puede crear/desactivar médicos, consultar pacientes, administrar usuarios, registrar/actualizar expedientes y editar los datos generales del centro.\n- Los médicos solo consultan pacientes y expedientes asociados a citas de su propia agenda mediante endpoints de alcance restringido.

### Crear el primer administrador

En el entorno del proyecto, define variables de entorno y ejecuta el comando una sola vez:

```sh
export MEDISYNC_ADMIN_NAME="Administrador"
export MEDISYNC_ADMIN_EMAIL="admin@tu-dominio.com"
export MEDISYNC_ADMIN_PASSWORD="UnaClaveLargaYUnica"
python -m infrastructure.create_admin
```

Configura también `MEDISYNC_SECRET_KEY` con un secreto aleatorio largo antes de desplegar. El valor de desarrollo incluido en el código no debe utilizarse en producción. No publiques las contraseñas ni el secreto en Git.

### Endpoints de autenticación

- `POST /api/auth/register`: registro de paciente.
- `POST /api/auth/login`: inicio de sesión.
- `GET /api/auth/me`: usuario de la sesión.
- `POST /api/admin/users`: creación de usuarios médico/administrador (solo ADMIN).

La recuperación de contraseña por correo no está activada: requiere configurar un proveedor de correo transaccional. Antes de un despliegue real también se requiere gestión de secretos, HTTPS, limitación de intentos, auditoría de accesos clínicos, copias de seguridad verificadas, política de retención y revisión de cumplimiento normativo.
