from abc import ABC, abstractmethod
from sqlalchemy.orm import Session
import models


class CarReportComponent(ABC):
    """Базовий інтерфейс компонента звіту (Патерн Decorator)."""

    @abstractmethod
    def get_report(self) -> dict:
        pass


class BaseCarReport(CarReportComponent):
    """Базовий звіт: основні паспортні дані автомобіля."""

    def __init__(self, car: models.Car):
        self.car = car

    def get_report(self) -> dict:
        return {
            "id_car": self.car.id_car,
            "model": self.car.model,
            "plate_number": self.car.plate_number,
            "vin": self.car.vin,
            "year": self.car.year,
            "mileage": self.car.mileage or 0,
            "status": self.car.status,
        }


class ReportDecorator(CarReportComponent):
    def __init__(self, wrapped: CarReportComponent):
        self._wrapped = wrapped

    def get_report(self) -> dict:
        return self._wrapped.get_report()


class ExpensesStatsDecorator(ReportDecorator):
    """Декоратор: додає фінансову статистику витрат по автомобілю."""

    def __init__(self, wrapped: CarReportComponent, db: Session):
        super().__init__(wrapped)
        self.db = db

    def get_report(self) -> dict:
        data = super().get_report()
        expenses = self.db.query(models.Expense).filter(models.Expense.vehicle_id == data["id_car"]).all()
        data["total_expenses"] = sum((e.amount or 0) for e in expenses)
        data["expenses_count"] = len(expenses)
        return data


class MaintenanceStatsDecorator(ReportDecorator):
    """Декоратор: додає інформацію про заплановане ТО та залишок пробігу."""

    def __init__(self, wrapped: CarReportComponent, db: Session):
        super().__init__(wrapped)
        self.db = db

    def get_report(self) -> dict:
        data = super().get_report()
        next_to = (
            self.db.query(models.MaintenanceService)
            .filter(
                models.MaintenanceService.vehicle_id == data["id_car"],
                models.MaintenanceService.completed_date.is_(None),
            )
            .order_by(models.MaintenanceService.mileage_target.asc())
            .first()
        )
        if next_to and next_to.mileage_target:
            data["next_service_km"] = next_to.mileage_target
            data["km_left_to_service"] = next_to.mileage_target - data["mileage"]
        else:
            data["next_service_km"] = None
            data["km_left_to_service"] = None
        return data