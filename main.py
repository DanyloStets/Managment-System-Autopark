from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from datetime import date

from paterns.state import get_vehicle_state
from paterns.observer import fleet_events

# Прямі імпорти з файлів у вашому корені
from database import engine, Base, get_db
import models

# Створюємо зв'язки з таблицями
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Fleet Management System API",
    description="Система управління автопарком",
    version="1.0.0"
)

# Дозволяємо запити з браузера (React)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class DriverCreate(BaseModel):
    name: str
    rating: Optional[int] = 5   
    car: Optional[str] = None
    id_licence: str

class DriverResponse(DriverCreate):
    id_driver: int

    class Config:
        from_attributes = True

# Pydantic моделі для REST API
class CarCreate(BaseModel):
    vin: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = None
    mileage: Optional[int] = 0
    plate_number: int
    status: Optional[str] = "available"

class CarResponse(CarCreate):
    id_car: int

    class Config:
        from_attributes = True

class RouteCreate(BaseModel):
    vehicle_id: int
    driver_id: int
    from_where: str
    destination: str
    time_from: Optional[date] = None
    time_arrival: Optional[date] = None

class RouteFinish(BaseModel):
    added_mileage: int
    time_arrival: Optional[date] = None

class NotificationResponse(BaseModel):
    id_notification: int
    type: Optional[str]
    message: Optional[str]
    to_date: Optional[date]
    is_read: bool

    class Config:
        from_attributes = True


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

# Маршрути
@app.get("/")
def root():
    return {"status": "ok", "message": "Fleet Management API is running"}

@app.get("/api/cars", response_model=List[CarResponse])
def get_cars(db: Session = Depends(get_db)):
    return db.query(models.Car).all()

@app.post("/api/cars", response_model=CarResponse, status_code=status.HTTP_201_CREATED)
def create_car(car_data: CarCreate, db: Session = Depends(get_db)):
    new_car = models.Car(**car_data.model_dump())
    db.add(new_car)
    db.commit()
    db.refresh(new_car)
    return new_car

@app.post("/api/cars/{car_id}/maintenance", tags=["Cars & State"])
def send_car_to_maintenance(car_id: int, db: Session = Depends(get_db)):
    """Перевести авто на ТО (працює через патерн State)."""
    car = db.query(models.Car).filter(models.Car.id_car == car_id).first()
    if not car:
        raise HTTPException(status_code=404, detail="Автомобіль не знайдено")
    
    state = get_vehicle_state(car.status)
    try:
        message = state.send_to_maintenance(car)
        db.commit()
        return {"status": car.status, "message": message}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/cars/{car_id}/complete-maintenance", tags=["Cars & State"])
def complete_car_maintenance(car_id: int, db: Session = Depends(get_db)):
    """Завершити ТО авто (працює через патерн State)."""
    car = db.query(models.Car).filter(models.Car.id_car == car_id).first()
    if not car:
        raise HTTPException(status_code=404, detail="Автомобіль не знайдено")
    
    state = get_vehicle_state(car.status)
    try:
        message = state.complete_maintenance(car)
        db.commit()
        return {"status": car.status, "message": message}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/routes/start", tags=["Routes"])
def start_route(route_data: RouteCreate, db: Session = Depends(get_db)):
    """Випуск авто в рейс: State перевіряє доступність, Observer перевіряє медогляд."""
    car = db.query(models.Car).filter(models.Car.id_car == route_data.vehicle_id).first()
    driver = db.query(models.Driver).filter(models.Driver.id_driver == route_data.driver_id).first()
    
    if not car or not driver:
        raise HTTPException(status_code=404, detail="Автомобіль або водій не знайдені")

    # 1. Патерн State перевіряє, чи можна відправити авто в рейс
    state = get_vehicle_state(car.status)
    try:
        state_msg = state.start_trip(car)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 2. Створюємо запис маршруту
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

    # 3. Патерн Observer перевіряє дату медогляду водія
    fleet_events.notify("ROUTE_STARTED", {"car": car, "driver": driver}, db)

    return {"route_id": new_route.id_route, "message": state_msg}


@app.post("/api/routes/{route_id}/finish", tags=["Routes"])
def finish_route(route_id: int, finish_data: RouteFinish, db: Session = Depends(get_db)):
    """Завершення рейсу: State повертає авто в парк, оновлюється пробіг, Observer перевіряє ТО."""
    route = db.query(models.Route).filter(models.Route.id_route == route_id).first()
    if not route or route.status == "completed":
        raise HTTPException(status_code=404, detail="Активний маршрут не знайдено")

    car = db.query(models.Car).filter(models.Car.id_car == route.vehicle_id).first()
    
    # 1. Змінюємо стан авто на "available"
    state = get_vehicle_state(car.status)
    try:
        state_msg = state.finish_trip(car)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 2. Оновлюємо пробіг і закриваємо маршрут
    car.mileage = (car.mileage or 0) + finish_data.added_mileage
    route.status = "completed"
    route.time_arrival = finish_data.time_arrival or date.today()
    db.commit()

    # 3. Сповіщаємо Observer про новий пробіг (якщо перевищено ліміт — створиться Notification)
    fleet_events.notify("MILEAGE_UPDATED", {"car": car}, db)

    return {"message": state_msg, "new_mileage": car.mileage}


@app.get("/api/notifications", response_model=List[NotificationResponse], tags=["Notifications"])
def get_notifications(db: Session = Depends(get_db)):
    """Отримати всі сповіщення (згенеровані Observer)."""
    return db.query(models.Notification).order_by(models.Notification.id_notification.desc()).all()