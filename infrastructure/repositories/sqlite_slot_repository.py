import sqlite3
from datetime import date, time
from domain.services.booking_rules import DoctorScheduleSlot


class SQLiteSlotRepository:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._conn.row_factory = sqlite3.Row

    def get_by_doctor_and_time(
        self, doctor_id: int, slot_date: date, start_time: time
    ) -> DoctorScheduleSlot | None:
        cursor = self._conn.execute(
            """
            SELECT id, doctor_id, slot_date, start_time, is_available, version
            FROM doctor_schedule_slots
            WHERE doctor_id = ? AND slot_date = ? AND start_time = ?
            """,
            (doctor_id, slot_date.isoformat(), start_time.isoformat()),
        )
        row = cursor.fetchone()
        if not row:
            return None
        return DoctorScheduleSlot(
            id=row["id"],
            doctor_id=row["doctor_id"],
            slot_date=date.fromisoformat(row["slot_date"]),
            start_time=time.fromisoformat(row["start_time"]),
            is_available=bool(row["is_available"]),
            version=row["version"],
        )

    def book_with_optimistic_lock(
        self, slot_id: int, patient_id: int, expected_version: int
    ) -> bool:
        with self._conn:
            cursor = self._conn.execute(
                """
                UPDATE doctor_schedule_slots
                SET is_available = 0,
                    patient_id = ?,
                    version = version + 1
                WHERE id = ?
                  AND is_available = 1
                  AND version = ?
                """,
                (patient_id, slot_id, expected_version),
            )
            return cursor.rowcount == 1