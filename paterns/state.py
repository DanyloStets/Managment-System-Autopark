from abc import ABC, abstractmethod
import models


class VehicleState(ABC):
    """Абстрактний базовий клас стану автомобіля (Патерн State)."""

    @abstractmethod
    def start_trip(self, car: models.Car) -> str:
        pass

    @abstractmethod
    def finish_trip(self, car: models.Car) -> str:
        pass

    @abstractmethod
    def send_to_maintenance(self, car: models.Car) -> str:
        pass

    @abstractmethod
    def complete_maintenance(self, car: models.Car) -> str:
        pass


class AvailableState(VehicleState):
    """Стан: Автомобіль вільний і готовий до роботи."""

    def start_trip(self, car: models.Car) -> str:
        car.status = "on_trip"
        return f"Авто {car.model} ({car.plate_number}) успішно виїхало в рейс."

    def finish_trip(self, car: models.Car) -> str:
        raise ValueError("Неможливо завершити рейс: автомобіль зараз перебуває в парку.")

    def send_to_maintenance(self, car: models.Car) -> str:
        car.status = "maintenance"
        return f"Авто {car.model} ({car.plate_number}) направлено на планове ТО/ремонт."

    def complete_maintenance(self, car: models.Car) -> str:
        raise ValueError("Автомобіль не перебуває на ТО.")


class OnTripState(VehicleState):
    """Стан: Автомобіль виконує маршрут."""

    def start_trip(self, car: models.Car) -> str:
        raise ValueError("Автомобіль вже перебуває у рейсі! Повторний виїзд неможливий.")

    def finish_trip(self, car: models.Car) -> str:
        car.status = "available"
        return f"Авто {car.model} ({car.plate_number}) повернулося з рейсу та доступне."

    def send_to_maintenance(self, car: models.Car) -> str:
        raise ValueError("Неможливо відправити авто на ТО, поки воно не завершить поточний рейс!")

    def complete_maintenance(self, car: models.Car) -> str:
        raise ValueError("Автомобіль зараз у рейсі, а не в сервісі.")


class MaintenanceState(VehicleState):
    """Стан: Автомобіль на технічному обслуговуванні або ремонті."""

    def start_trip(self, car: models.Car) -> str:
        raise ValueError("Виїзд заборонено: автомобіль перебуває на технічному обслуговуванні!")

    def finish_trip(self, car: models.Car) -> str:
        raise ValueError("Автомобіль на ТО, воно не виконує рейс.")

    def send_to_maintenance(self, car: models.Car) -> str:
        raise ValueError("Автомобіль вже знаходиться на ТО.")

    def complete_maintenance(self, car: models.Car) -> str:
        car.status = "available"
        return f"ТО для {car.model} ({car.plate_number}) завершено. Авто повернуто в стрій."


def get_vehicle_state(status: str) -> VehicleState:
    """Допоміжна функція для отримання об'єкта стану за рядком із БД."""
    states = {
        "available": AvailableState(),
        "on_trip": OnTripState(),
        "maintenance": MaintenanceState(),
    }
    return states.get(status, AvailableState())