from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, time


@dataclass(frozen=True)
class AppointmentRequest:
    doctor_id: int
    patient_id: int
    patient_age: int
    specialty: str
    appointment_date: date
    start_time: time
    duration_minutes: int
    has_ecg_order: bool = False


@dataclass
class DoctorScheduleSlot:
    id: int
    doctor_id: int
    slot_date: date
    start_time: time
    is_available: bool
    version: int = 1


class SlotConflictError(Exception):
    """Se lanza cuando el cupo ya fue tomado o existe colisión concurrente."""


class ClinicalRuleViolationError(Exception):
    """Se lanza cuando la solicitud incumple requisitos clínicos de la especialidad."""


class SpecialtyBookingStrategy(ABC):
    @abstractmethod
    def validate(self, request: AppointmentRequest, slot: DoctorScheduleSlot) -> None:
        pass


class CardiologyBookingStrategy(SpecialtyBookingStrategy):
    def validate(self, request: AppointmentRequest, slot: DoctorScheduleSlot) -> None:
        if request.duration_minutes < 40 or not request.has_ecg_order:
            raise ClinicalRuleViolationError(
                "Cardiología requiere al menos 40 minutos y orden de ECG previa."
            )


class PediatricsBookingStrategy(SpecialtyBookingStrategy):
    def validate(self, request: AppointmentRequest, slot: DoctorScheduleSlot) -> None:
        if request.patient_age > 17 or request.duration_minutes != 30:
            raise ClinicalRuleViolationError(
                "Pediatría aplica únicamente a pacientes ≤ 17 años en bloques de 30 minutos."
            )


class GeneralMedicineStrategy(SpecialtyBookingStrategy):
    def validate(self, request: AppointmentRequest, slot: DoctorScheduleSlot) -> None:
        if request.duration_minutes > 20:
            raise ClinicalRuleViolationError(
                "Medicina General permite una duración máxima de 20 minutos."
            )