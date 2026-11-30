from typing import Protocol
from domain.services.booking_rules import (
    AppointmentRequest,
    DoctorScheduleSlot,
    GeneralMedicineStrategy,
    SlotConflictError,
    SpecialtyBookingStrategy,
)


class SlotRepositoryPort(Protocol):
    def get_by_doctor_and_time(
        self, doctor_id: int, slot_date, start_time
    ) -> DoctorScheduleSlot | None: ...

    def book_with_optimistic_lock(
        self, slot_id: int, patient_id: int, expected_version: int
    ) -> bool: ...


class AppointmentSyncUseCase:
    def __init__(
        self,
        slot_repo: SlotRepositoryPort,
        strategies: dict[str, SpecialtyBookingStrategy] | None = None,
    ):
        self._slot_repo = slot_repo
        self._strategies = strategies or {}

    def execute(self, request: AppointmentRequest) -> dict:
        slot = self._slot_repo.get_by_doctor_and_time(
            request.doctor_id, request.appointment_date, request.start_time
        )
        if not slot or not slot.is_available:
            raise SlotConflictError("El bloque horario seleccionado ya no está disponible.")

        strategy = self._strategies.get(request.specialty, GeneralMedicineStrategy())
        strategy.validate(request, slot)

        committed = self._slot_repo.book_with_optimistic_lock(
            slot_id=slot.id,
            patient_id=request.patient_id,
            expected_version=slot.version,
        )
        if not committed:
            raise SlotConflictError(
                "Conflicto concurrente: otro usuario reservó este turno simultáneamente."
            )

        return {
            "status": "CONFIRMED",
            "slot_id": slot.id,
            "version": slot.version + 1,
        }