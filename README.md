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

La interfaz inicial conecta el resumen, directorio de médicos y flujo de reserva con la API existente. El selector de perfil es una simulación visual, no autenticación real. Los módulos de administración, directorio de pacientes y gestión de expedientes aún requieren endpoints y pantallas completos. Las notificaciones son simuladas mediante consola y no envían correos. No utilizar datos clínicos reales ni presentar el sistema como listo para uso sanitario hasta implementar autenticación robusta, autorización por recurso, auditoría y controles de privacidad.
