from abc import ABC, abstractmethod


class FuelCalculationStrategy(ABC):
    """Інтерфейс стратегії розрахунку витрати палива (Патерн Strategy)."""

    @abstractmethod
    def calculate_cost(self, distance_km: float, fuel_price: float) -> dict:
        pass


class HighwayStrategy(FuelCalculationStrategy):
    """Трасовий режим: базова витрата 7.5 л / 100 км."""

    def calculate_cost(self, distance_km: float, fuel_price: float) -> dict:
        liters = round((distance_km / 100.0) * 7.5, 2)
        total_cost = round(liters * fuel_price)
        return {"mode": "Траса (7.5 л/100км)", "liters": liters, "total_cost": total_cost}


class CityStrategy(FuelCalculationStrategy):
    """Міський цикл (затори, світлофори): витрата 10.5 л / 100 км."""

    def calculate_cost(self, distance_km: float, fuel_price: float) -> dict:
        liters = round((distance_km / 100.0) * 10.5, 2)
        total_cost = round(liters * fuel_price)
        return {"mode": "Місто (10.5 л/100км)", "liters": liters, "total_cost": total_cost}


class WinterHeavyStrategy(FuelCalculationStrategy):
    """Зимовий / навантажений режим (+25% до норми): 12.0 л / 100 км."""

    def calculate_cost(self, distance_km: float, fuel_price: float) -> dict:
        liters = round((distance_km / 100.0) * 12.0, 2)
        total_cost = round(liters * fuel_price)
        return {"mode": "Зима / Вантаж (12.0 л/100км)", "liters": liters, "total_cost": total_cost}


def get_fuel_strategy(mode: str) -> FuelCalculationStrategy:
    strategies = {
        "highway": HighwayStrategy(),
        "city": CityStrategy(),
        "winter": WinterHeavyStrategy(),
    }
    return strategies.get(mode, HighwayStrategy())