PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 3000;

ALTER TABLE doctor_schedule_slots
    ADD COLUMN version INTEGER NOT NULL DEFAULT 1;

CREATE UNIQUE INDEX IF NOT EXISTS uq_active_doctor_appointment
    ON appointments (doctor_id, appointment_date, start_time)
    WHERE status IN ('SCHEDULED', 'CONFIRMED');

CREATE INDEX IF NOT EXISTS idx_slots_doctor_date_status
    ON doctor_schedule_slots (doctor_id, slot_date, is_available);