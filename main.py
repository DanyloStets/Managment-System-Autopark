from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from datetime import date

from database import engine, Base, get_db
import models

# Імпорт усіх 5 GoF-патернів
from paterns.state import get_vehicle_state
from paterns.observer import fleet_events
from paterns.strategy import get_fuel_strategy
from paterns.factory import get_expense_factory
from paterns.decorator import BaseCarReport, ExpensesStatsDecorator, MaintenanceStatsDecorator

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Fleet Management System API",
    description="Система управління автопарком (5 GoF патернів: State, Observer, Strategy, Factory Method, Decorator)",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ================= PYDANTIC СХЕМИ =================

class CarCreate(BaseModel):
    vin: str
    model: str
    year: int
    mileage: int = 0
    plate_number: int
    status: str = "available"

class CarResponse(CarCreate):
    id_car: int
    class Config:
        from_attributes = True

class DriverCreate(BaseModel):
    name: str
    rating: int = 5
    car: Optional[str] = None
    id_licence: str

class DriverResponse(DriverCreate):
    id_driver: int
    class Config:
        from_attributes = True

class RouteCreate(BaseModel):
    vehicle_id: int
    driver_id: int
    from_where: str
    destination: str
    time_from: Optional[date] = None

class RouteFinish(BaseModel):
    added_mileage: int
    time_arrival: Optional[date] = None

class ExpenseCreate(BaseModel):
    vehicle_id: int
    category_key: str  # "fuel", "repair", "insurance"
    amount: int
    date: Optional[date] = None
    receipt_ref: Optional[int] = None

class FuelCalcRequest(BaseModel):
    distance_km: float
    fuel_price: float = 55.0
    mode: str = "highway"  # "highway", "city", "winter"

class MaintenanceCreate(BaseModel):
    vehicle_id: int
    scheduled_date: date
    mileage_target: int
    work_performed: str

class MaintenanceComplete(BaseModel):
    completed_date: Optional[date] = None


# ================= 1. АВТОМОБІЛІ + STATE + DECORATOR =================

@app.get("/api/cars", response_model=List[CarResponse], tags=["Cars"])
def get_cars(db: Session = Depends(get_db)):
    return db.query(models.Car).all()

@app.post("/api/cars", response_model=CarResponse, status_code=status.HTTP_201_CREATED, tags=["Cars"])
def create_car(car_data: CarCreate, db: Session = Depends(get_db)):
    new_car = models.Car(**car_data.model_dump())
    db.add(new_car)
    db.commit()
    db.refresh(new_car)
    return new_car

@app.get("/api/cars/{car_id}/full-report", tags=["Cars & Patterns"])
def get_car_decorated_report(car_id: int, db: Session = Depends(get_db)):
    """Патерн DECORATOR: динамічно обгортає авто фінансовою статистикою та даними ТО."""
    car = db.query(models.Car).filter(models.Car.id_car == car_id).first()
    if not car:
        raise HTTPException(status_code=404, detail="Автомобіль не знайдено")
    
    report = BaseCarReport(car)
    report = ExpensesStatsDecorator(report, db)
    report = MaintenanceStatsDecorator(report, db)
    return report.get_report()

@app.post("/api/cars/{car_id}/maintenance", tags=["Cars & Patterns"])
def send_car_to_maintenance(car_id: int, db: Session = Depends(get_db)):
    """Патерн STATE: перевести авто на ТО."""
    car = db.query(models.Car).filter(models.Car.id_car == car_id).first()
    if not car:
        raise HTTPException(status_code=404, detail="Авто не знайдено")
    try:
        msg = get_vehicle_state(car.status).send_to_maintenance(car)
        db.commit()
        return {"status": car.status, "message": msg}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/cars/{car_id}/complete-maintenance", tags=["Cars & Patterns"])
def complete_car_maintenance(car_id: int, db: Session = Depends(get_db)):
    """Патерн STATE: повернути авто з ТО в стрій."""
    car = db.query(models.Car).filter(models.Car.id_car == car_id).first()
    if not car:
        raise HTTPException(status_code=404, detail="Авто не знайдено")
    try:
        msg = get_vehicle_state(car.status).complete_maintenance(car)
        db.commit()
        return {"status": car.status, "message": msg}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ================= 2. ВОДІЇ =================

@app.get("/api/drivers", response_model=List[DriverResponse], tags=["Drivers"])
def get_drivers(db: Session = Depends(get_db)):
    return db.query(models.Driver).all()

@app.post("/api/drivers", response_model=DriverResponse, status_code=status.HTTP_201_CREATED, tags=["Drivers"])
def create_driver(driver_data: DriverCreate, db: Session = Depends(get_db)):
    new_driver = models.Driver(**driver_data.model_dump())
    db.add(new_driver)
    db.commit()
    db.refresh(new_driver)
    return new_driver


# ================= 3. МАРШРУТИ + STATE + OBSERVER =================

@app.get("/api/routes", tags=["Routes"])
def get_routes(db: Session = Depends(get_db)):
    return db.query(models.Route).order_by(models.Route.id_route.desc()).all()

@app.post("/api/routes/start", tags=["Routes"])
def start_route(route_data: RouteCreate, db: Session = Depends(get_db)):
    car = db.query(models.Car).filter(models.Car.id_car == route_data.vehicle_id).first()
    driver = db.query(models.Driver).filter(models.Driver.id_driver == route_data.driver_id).first()
    if not car or not driver:
        raise HTTPException(status_code=404, detail="Авто або водій не знайдені")

    try:
        msg = get_vehicle_state(car.status).start_trip(car)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    new_route = models.Route(
        vehicle_id=car.id_car,
        driver_id=driver.id_driver,
        status="in_progress",
        from_where=route_data.from_where,
        destination=route_data.destination,
        time_from=route_data.time_from or date.today()
    )
    db.add(new_route)
    db.commit()
    db.refresh(new_route)
    return {"route_id": new_route.id_route, "message": msg}

@app.post("/api/routes/{route_id}/finish", tags=["Routes"])
def finish_route(route_id: int, finish_data: RouteFinish, db: Session = Depends(get_db)):
    route = db.query(models.Route).filter(models.Route.id_route == route_id).first()
    if not route or route.status == "completed":
        raise HTTPException(status_code=404, detail="Активний маршрут не знайдено")

    car = db.query(models.Car).filter(models.Car.id_car == route.vehicle_id).first()
    try:
        msg = get_vehicle_state(car.status).finish_trip(car)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    car.mileage = (car.mileage or 0) + finish_data.added_mileage
    route.status = "completed"
    route.time_arrival = finish_data.time_arrival or date.today()
    db.commit()

    # Патерн OBSERVER перевіряє перевищення пробігу для ТО
    fleet_events.notify("MILEAGE_UPDATED", {"car": car}, db)
    return {"message": msg, "new_mileage": car.mileage}


# ================= 4. ВИТРАТИ + FACTORY METHOD + STRATEGY =================

@app.get("/api/expenses", tags=["Expenses & Maintenance"])
def get_expenses(db: Session = Depends(get_db)):
    return db.query(models.Expense).order_by(models.Expense.id_expenses.desc()).all()

@app.post("/api/expenses", status_code=status.HTTP_201_CREATED, tags=["Expenses & Maintenance"])
def create_expense(exp_data: ExpenseCreate, db: Session = Depends(get_db)):
    """Патерн FACTORY METHOD: створює запис витрат відповідної категорії."""
    car = db.query(models.Car).filter(models.Car.id_car == exp_data.vehicle_id).first()
    if not car:
        raise HTTPException(status_code=404, detail="Автомобіль не знайдено")
    try:
        creator = get_expense_factory(exp_data.category_key)
        expense = creator.create_expense(
            vehicle_id=exp_data.vehicle_id,
            amount=exp_data.amount,
            exp_date=exp_data.date or date.today(),
            receipt_ref=exp_data.receipt_ref
        )
        db.add(expense)
        db.commit()
        db.refresh(expense)
        return expense
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/expenses/calculate-fuel", tags=["Expenses & Patterns"])
def calculate_fuel_cost(calc: FuelCalcRequest):
    """Патерн STRATEGY: розрахунок палива за обраним алгоритмом (траса/місто/зима)."""
    strategy = get_fuel_strategy(calc.mode)
    return strategy.calculate_cost(calc.distance_km, calc.fuel_price)


# ================= 5. ПЛАНОВЕ ТО (MAINTENANCE) =================

@app.get("/api/maintenance", tags=["Expenses & Maintenance"])
def get_maintenance_list(db: Session = Depends(get_db)):
    return db.query(models.MaintenanceService).order_by(models.MaintenanceService.id_service.desc()).all()

@app.post("/api/maintenance", status_code=status.HTTP_201_CREATED, tags=["Expenses & Maintenance"])
def schedule_maintenance(m_data: MaintenanceCreate, db: Session = Depends(get_db)):
    car = db.query(models.Car).filter(models.Car.id_car == m_data.vehicle_id).first()
    if not car:
        raise HTTPException(status_code=404, detail="Автомобіль не знайдено")

    record = models.MaintenanceService(**m_data.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record

@app.post("/api/maintenance/{service_id}/complete", tags=["Expenses & Maintenance"])
def complete_scheduled_maintenance(service_id: int, data: MaintenanceComplete, db: Session = Depends(get_db)):
    record = db.query(models.MaintenanceService).filter(models.MaintenanceService.id_service == service_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Запис ТО не знайдено")
    record.completed_date = data.completed_date or date.today()
    db.commit()
    return {"message": "Планове ТО позначено як виконане", "record": record}


# ================= 6. СПОВІЩЕННЯ (OBSERVER) =================

@app.get("/api/notifications", tags=["Notifications"])
def get_notifications(db: Session = Depends(get_db)):
    return db.query(models.Notification).order_by(models.Notification.id_notification.desc()).all()

@app.patch("/api/notifications/{notif_id}/read", tags=["Notifications"])
def mark_notification_read(notif_id: int, db: Session = Depends(get_db)):
    notif = db.query(models.Notification).filter(models.Notification.id_notification == notif_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Сповіщення не знайдено")
    notif.is_read = True
    db.commit()
    return {"message": "Сповіщення прочитано"}