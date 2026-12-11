from datetime import date, datetime
from typing import Optional


def validar_fecha_iso(value: str) -> str:
    """Valida una fecha con formato YYYY-MM-DD."""
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(
            "La fecha debe tener el formato YYYY-MM-DD."
        ) from exc

    return value


def validar_fecha_no_pasada(
    value: str, fecha_referencia: Optional[date] = None
) -> str:
    """Valida que la fecha en formato YYYY-MM-DD no sea anterior a hoy."""
    validar_fecha_iso(value)
    fecha = date.fromisoformat(value)
    hoy = fecha_referencia or date.today()
    if fecha < hoy:
        raise ValueError(
            "No se pueden agendar o reprogramar citas en fechas pasadas."
        )
    return value


def validar_hora_hhmm(value: str) -> str:
    """Valida una hora con formato HH:MM."""
    try:
        datetime.strptime(value, "%H:%M")
    except ValueError as exc:
        raise ValueError(
            "La hora debe tener el formato HH:MM."
        ) from exc

    return value
