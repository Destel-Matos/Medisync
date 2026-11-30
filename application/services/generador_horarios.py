from datetime import datetime, timedelta
from typing import Any, Dict, List

HORARIOS_BASE = [
    "08:00",
    "09:00",
    "10:30",
    "11:30",
    "14:00",
    "15:30",
    "16:30",
]


class GeneradorHorarios:
    """Centraliza la generación de horarios según la jornada configurada."""

    def obtener_horarios(self, reserva_port: Any) -> List[str]:
        obtener_config = getattr(
            reserva_port,
            "obtener_configuracion_agenda",
            None,
        )

        if not callable(obtener_config):
            return HORARIOS_BASE.copy()

        config = obtener_config()

        try:
            inicio = datetime.strptime(
                config.get("hora_inicio", "08:00"), "%H:%M"
            )
            fin = datetime.strptime(
                config.get("hora_fin", "17:00"), "%H:%M"
            )
            duracion = int(config.get("duracion_cita_minutos", 60))

        except (AttributeError, TypeError, ValueError):
            return HORARIOS_BASE.copy()

        if duracion < 10 or fin <= inicio:
            return HORARIOS_BASE.copy()

        horarios = []
        actual = inicio

        while actual + timedelta(minutes=duracion) <= fin:
            horarios.append(actual.strftime("%H:%M"))
            actual += timedelta(minutes=duracion)

        return horarios or HORARIOS_BASE.copy()
