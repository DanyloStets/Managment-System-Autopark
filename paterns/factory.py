from abc import ABC, abstractmethod
from datetime import date
import random
import models


class ExpenseCreator(ABC):
    """Абстрактний творець витрат (Патерн Factory Method)."""

    @abstractmethod
    def create_expense(self, vehicle_id: int, amount: int, exp_date: date, receipt_ref: int | None) -> models.Expense:
        pass


class FuelExpenseCreator(ExpenseCreator):
    def create_expense(self, vehicle_id: int, amount: int, exp_date: date, receipt_ref: int | None) -> models.Expense:
        return models.Expense(
            vehicle_id=vehicle_id,
            category="Паливо (АЗС)",
            amount=amount,
            date=exp_date,
            receipt_ref=receipt_ref or random.randint(10000, 99999)
        )


class RepairExpenseCreator(ExpenseCreator):
    def create_expense(self, vehicle_id: int, amount: int, exp_date: date, receipt_ref: int | None) -> models.Expense:
        return models.Expense(
            vehicle_id=vehicle_id,
            category="Ремонт та запчастини",
            amount=amount,
            date=exp_date,
            receipt_ref=receipt_ref or random.randint(20000, 29999)
        )


class InsuranceExpenseCreator(ExpenseCreator):
    def create_expense(self, vehicle_id: int, amount: int, exp_date: date, receipt_ref: int | None) -> models.Expense:
        return models.Expense(
            vehicle_id=vehicle_id,
            category="Страхування (ОСЦПВ/КАСКО)",
            amount=amount,
            date=exp_date,
            receipt_ref=receipt_ref or random.randint(30000, 39999)
        )


def get_expense_factory(category_key: str) -> ExpenseCreator:
    factories = {
        "fuel": FuelExpenseCreator(),
        "repair": RepairExpenseCreator(),
        "insurance": InsuranceExpenseCreator(),
    }
    if category_key not in factories:
        raise ValueError("Невідома категорія витрат. Доступні: fuel, repair, insurance")
    return factories[category_key]