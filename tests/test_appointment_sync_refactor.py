import sqlite3
from datetime import date, time
import pytest

from application.use_cases.appointment_sync import AppointmentSyncUseCase
from domain.services.booking_rules import (
    AppointmentRequest,
    CardiologyBookingStrategy,
    ClinicalRuleViolationError,
    PediatricsBookingStrategy,
    SlotConflictError,
)
from infrastructure.repositories.sqlite_slot_repository import SQLiteSlotRepository


@pytest.fixture
def use_case():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE doctor_schedule_slots (
            id INTEGER PRIMARY KEY,
            doctor_id INTEGER NOT NULL,
            slot_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            is_available INTEGER NOT NULL DEFAULT 1,
            patient_id INTEGER,
            version INTEGER NOT NULL DEFAULT 1
        )
        """
    )
    conn.execute(
        """
        INSERT INTO doctor_schedule_slots (id, doctor_id, slot_date, start_time, is_available, version)
        VALUES (1, 10, '2026-12-01', '09:00:00', 1, 1)
        """
    )
    conn.commit()
    repo = SQLiteSlotRepository(conn)
    strategies = {
        "CARDIOLOGIA": CardiologyBookingStrategy(),
        "PEDIATRIA": PediatricsBookingStrategy(),
    }
    return AppointmentSyncUseCase(slot_repo=repo, strategies=strategies)


def test_cardiology_requires_ecg_and_40_min(use_case):
    req = AppointmentRequest(
        doctor_id=10,
        patient_id=501,
        patient_age=45,
        specialty="CARDIOLOGIA",
        appointment_date=date(2026, 12, 1),
        start_time=time(9, 0),
        duration_minutes=30,
        has_ecg_order=False,
    )
    with pytest.raises(ClinicalRuleViolationError):
        use_case.execute(req)


def test_optimistic_lock_prevents_double_booking(use_case):
    req_patient_1 = AppointmentRequest(
        doctor_id=10,
        patient_id=501,
        patient_age=52,
        specialty="CARDIOLOGIA",
        appointment_date=date(2026, 12, 1),
        start_time=time(9, 0),
        duration_minutes=45,
        has_ecg_order=True,
    )
    req_patient_2 = AppointmentRequest(
        doctor_id=10,
        patient_id=502,
        patient_age=60,
        specialty="CARDIOLOGIA",
        appointment_date=date(2026, 12, 1),
        start_time=time(9, 0),
        duration_minutes=45,
        has_ecg_order=True,
    )

    first_result = use_case.execute(req_patient_1)
    assert first_result["status"] == "CONFIRMED"
    assert first_result["version"] == 2

    with pytest.raises(SlotConflictError):
        use_case.execute(req_patient_2)