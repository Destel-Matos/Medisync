from datetime import datetime


def validar_fecha_iso(value: str) -> str:
    """Valida una fecha con formato YYYY-MM-DD."""
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(
            "La fecha debe tener el formato YYYY-MM-DD."
        ) from exc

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
