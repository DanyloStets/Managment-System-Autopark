from abc import ABC, abstractmethod
from datetime import date, timedelta
from sqlalchemy.orm import Session
import models


class FleetObserver(ABC):
    """Інтерфейс спостерігача (Патерн Observer)."""

    @abstractmethod
    def update(self, event_type: str, payload: dict, db: Session) -> None:
        pass


class FleetEventManager:
    """Видавець подій (Subject), який керує підписниками та розсилає сповіщення."""

    def __init__(self):
        self._observers: list[FleetObserver] = []

    def attach(self, observer: FleetObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def detach(self, observer: FleetObserver) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def notify(self, event_type: str, payload: dict, db: Session) -> None:
        for observer in self._observers:
            observer.update(event_type, payload, db)


class MaintenanceObserver(FleetObserver):
    """
    Конкретний спостерігач: перевіряє, чи не перевищено цільовий пробіг ТО.
    Якщо так — автоматично додає запис у таблицю `notification` в MySQL.
    """

    def update(self, event_type: str, payload: dict, db: Session) -> None:
        if event_type != "MILEAGE_UPDATED":
            return

        car: models.Car = payload.get("car")
        if not car:
            return

        # Шукаємо заплановане (незавершене) ТО для цього авто
        planned_service = (
            db.query(models.MaintenanceService)
            .filter(
                models.MaintenanceService.vehicle_id == car.id_car,
                models.MaintenanceService.completed_date.is_(None),
            )
            .order_by(models.MaintenanceService.mileage_target.asc())
            .first()
        )

        # Визначаємо поріг пробігу (або з таблиці ТО, або кожні 10 000 км за замовчуванням)
        target_mileage = planned_service.mileage_target if (planned_service and planned_service.mileage_target) else 10000

        if car.mileage >= target_mileage:
            msg = f"ТО: {car.model} (№{car.plate_number}) досягло {car.mileage} км (ліміт {target_mileage} км)"
            
            # Перевіряємо, чи таке непрочитане сповіщення вже існує, щоб не дублювати
            existing = (
                db.query(models.Notification)
                .filter(
                    models.Notification.message == msg,
                    models.Notification.is_read == False
                )
                .first()
            )
            if not existing:
                new_notif = models.Notification(
                    type="MAINTENANCE_DUE",
                    message=msg[:100],  # обмежуємо до 100 символів згідно з DDL таблиці
                    to_date=date.today() + timedelta(days=3),
                    is_read=False,
                )
                db.add(new_notif)
                db.commit()


class DriverMedicalObserver(FleetObserver):
    """
    Конкретний спостерігач: перевіряє термін медогляду водія при призначенні на рейс.
    """

    def update(self, event_type: str, payload: dict, db: Session) -> None:
        if event_type != "ROUTE_STARTED":
            return

        driver: models.Driver = payload.get("driver")
        if not driver or not driver.medical_check_date:
            return

        # Якщо з моменту медогляду минуло понад 365 днів
        if (date.today() - driver.medical_check_date).days > 365:
            msg = f"Медогляд прострочено: водій {driver.name} (дата: {driver.medical_check_date})"
            new_notif = models.Notification(
                type="MEDICAL_EXPIRED",
                message=msg[:100],
                to_date=date.today(),
                is_read=False,
            )
            db.add(new_notif)
            db.commit()


# Ініціалізуємо глобальний менеджер подій із підключеними спостерігачами
fleet_events = FleetEventManager()
fleet_events.attach(MaintenanceObserver())
fleet_events.attach(DriverMedicalObserver())