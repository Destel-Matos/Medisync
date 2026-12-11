from datetime import date

import pytest

from application.services.generador_horarios import (
    GeneradorHorarios,
    HORARIOS_BASE,
)
from domain.validators import (
    validar_fecha_iso,
    validar_fecha_no_pasada,
    validar_hora_hhmm,
)
from domain.models import ReservaRequest, ActualizarCitaRequest


class ReservaPortConfigurado:
    def __init__(self, configuracion):
        self.configuracion = configuracion

    def obtener_configuracion_agenda(self):
        return self.configuracion


class ReservaPortSinConfiguracion:
    pass


def test_generar_horarios_segun_configuracion():
    generador = GeneradorHorarios()
    reserva_port = ReservaPortConfigurado({
        "hora_inicio": "08:00",
        "hora_fin": "12:00",
        "duracion_cita_minutos": 60,
    })

    assert generador.obtener_horarios(reserva_port) == [
        "08:00", "09:00", "10:00", "11:00"
    ]


def test_usar_horarios_base_si_no_existe_configuracion():
    generador = GeneradorHorarios()

    assert generador.obtener_horarios(
        ReservaPortSinConfiguracion()
    ) == HORARIOS_BASE


def test_usar_horarios_base_si_configuracion_es_invalida():
    generador = GeneradorHorarios()
    reserva_port = ReservaPortConfigurado({
        "hora_inicio": "08:00",
        "hora_fin": "12:00",
        "duracion_cita_minutos": 5,
    })

    assert generador.obtener_horarios(reserva_port) == HORARIOS_BASE


def test_validar_fecha_iso_correcta():
    assert validar_fecha_iso("2026-11-30") == "2026-11-30"


def test_rechazar_fecha_iso_incorrecta():
    with pytest.raises(ValueError):
        validar_fecha_iso("30-11-2026")


def test_validar_hora_hhmm_correcta():
    assert validar_hora_hhmm("14:30") == "14:30"


def test_rechazar_hora_hhmm_incorrecta():
    with pytest.raises(ValueError):
        validar_hora_hhmm("25:70")


def test_modelos_reutilizan_validaciones_compartidas():
    datos = {
        "paciente_nombre": "Juan Pérez",
        "paciente_email": "juan@example.com",
        "medico_id": 1,
        "fecha": "2026-12-01",
        "hora": "09:00",
    }

    ReservaRequest(**datos)

    ActualizarCitaRequest(
        medico_id=1,
        fecha="2026-12-02",
        hora="10:00",
    )


def test_modelo_rechaza_fecha_invalida():
    with pytest.raises(ValueError):
        ReservaRequest(
            paciente_nombre="Juan Pérez",
            paciente_email="juan@example.com",
            medico_id=1,
            fecha="fecha-invalida",
            hora="09:00",
        )


def test_validar_fecha_no_pasada_acepta_hoy_y_futuro():
    referencia = date(2026, 12, 11)
    assert validar_fecha_no_pasada("2026-12-11", referencia) == "2026-12-11"
    assert validar_fecha_no_pasada("2026-12-20", referencia) == "2026-12-20"


def test_validar_fecha_no_pasada_rechaza_fecha_anterior():
    referencia = date(2026, 12, 11)
    with pytest.raises(ValueError, match="fechas pasadas"):
        validar_fecha_no_pasada("2026-12-10", referencia)
