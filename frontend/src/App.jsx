import { useEffect, useState } from "react";
import axios from "axios";

const API = "http://127.0.0.1:8000/api";

export default function App() {
  const [role, setRole] = useState("dispatcher"); // "dispatcher" | "admin"
  const [tab, setTab] = useState("cars"); // "cars" | "routes" | "expenses" | "maintenance"

  const [cars, setCars] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [maintenances, setMaintenances] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [selectedReport, setSelectedReport] = useState(null);

  // Форми
  const [carForm, setCarForm] = useState({ model: "", vin: "", plate_number: "", year: 2020, mileage: 0 });
  const [driverForm, setDriverForm] = useState({ name: "", id_licence: "", rating: 5, car: "" });
  const [routeForm, setRouteForm] = useState({ vehicle_id: "", driver_id: "", from_where: "", destination: "" });
  const [expenseForm, setExpenseForm] = useState({ vehicle_id: "", category_key: "fuel", amount: "" });
  const [maintForm, setMaintForm] = useState({ vehicle_id: "", scheduled_date: "", mileage_target: "", work_performed: "" });

  // Калькулятор палива (Strategy)
  const [fuelCalc, setFuelCalc] = useState({ distance_km: 100, fuel_price: 55, mode: "highway" });
  const [fuelResult, setFuelResult] = useState(null);

  const loadAll = async () => {
    const results = await Promise.allSettled([
      axios.get(`${API}/cars`),
      axios.get(`${API}/drivers`),
      axios.get(`${API}/routes`),
      axios.get(`${API}/expenses`),
      axios.get(`${API}/maintenance`),
      axios.get(`${API}/notifications`),
    ]);

    if (results[0].status === "fulfilled") setCars(results[0].value.data);
    if (results[1].status === "fulfilled") setDrivers(results[1].value.data);
    if (results[2].status === "fulfilled") setRoutes(results[2].value.data);
    if (results[3].status === "fulfilled") setExpenses(results[3].value.data);
    if (results[4].status === "fulfilled") setMaintenances(results[4].value.data);
    if (results[5].status === "fulfilled") setNotifications(results[5].value.data);
  };

  useEffect(() => {
    loadAll();
  }, []);

  // --- Обробники дій ---
  const addCar = async (e) => {
    e.preventDefault();
    await axios.post(`${API}/cars`, {
      ...carForm,
      plate_number: Number(carForm.plate_number),
      year: Number(carForm.year),
      mileage: Number(carForm.mileage),
      status: "available",
    });
    setCarForm({ model: "", vin: "", plate_number: "", year: 2020, mileage: 0 });
    loadAll();
  };

  const toggleCarMaintenance = async (car) => {
    try {
      if (car.status === "maintenance") {
        await axios.post(`${API}/cars/${car.id_car}/complete-maintenance`);
      } else {
        await axios.post(`${API}/cars/${car.id_car}/maintenance`);
      }
      loadAll();
    } catch (err) {
      alert(err.response?.data?.detail || "Помилка зміни стану (State)");
    }
  };

  const viewDecoratedReport = async (carId) => {
    const res = await axios.get(`${API}/cars/${carId}/full-report`);
    setSelectedReport(res.data);
  };

  const addDriver = async (e) => {
    e.preventDefault();
    await axios.post(`${API}/drivers`, { ...driverForm, rating: Number(driverForm.rating) });
    setDriverForm({ name: "", id_licence: "", rating: 5, car: "" });
    loadAll();
  };

  const startRoute = async (e) => {
    e.preventDefault();
    try {
      await axios.post(`${API}/routes/start`, {
        vehicle_id: Number(routeForm.vehicle_id),
        driver_id: Number(routeForm.driver_id),
        from_where: routeForm.from_where,
        destination: routeForm.destination,
      });
      setRouteForm({ vehicle_id: "", driver_id: "", from_where: "", destination: "" });
      loadAll();
    } catch (err) {
      const detail = err.response?.data?.detail;
      alert(typeof detail === "string" ? detail : "Помилка сервера (500): перевірте стовпці таблиці route в MySQL");
      console.error("Помилка старту рейсу:", err.response?.data || err);
    }
  };

  const finishRoute = async (routeId) => {
    const km = prompt("Скільки кілометрів проїхало авто за цей рейс?", "250");
    if (!km) return;
    await axios.post(`${API}/routes/${routeId}/finish`, { added_mileage: Number(km) });
    loadAll();
  };

  const addExpense = async (e) => {
    e.preventDefault();
    await axios.post(`${API}/expenses`, {
      vehicle_id: Number(expenseForm.vehicle_id),
      category_key: expenseForm.category_key,
      amount: Number(expenseForm.amount),
    });
    setExpenseForm({ vehicle_id: "", category_key: "fuel", amount: "" });
    loadAll();
  };

  const runFuelStrategy = async (e) => {
    e.preventDefault();
    const res = await axios.post(`${API}/expenses/calculate-fuel`, {
      distance_km: Number(fuelCalc.distance_km),
      fuel_price: Number(fuelCalc.fuel_price),
      mode: fuelCalc.mode,
    });
    setFuelResult(res.data);
  };

  const addMaintenance = async (e) => {
    e.preventDefault();
    await axios.post(`${API}/maintenance`, {
      vehicle_id: Number(maintForm.vehicle_id),
      scheduled_date: maintForm.scheduled_date,
      mileage_target: Number(maintForm.mileage_target),
      work_performed: maintForm.work_performed,
    });
    setMaintForm({ vehicle_id: "", scheduled_date: "", mileage_target: "", work_performed: "" });
    loadAll();
  };

  const markRead = async (id) => {
    await axios.patch(`${API}/notifications/${id}/read`);
    loadAll();
  };

  const unreadNotifs = notifications.filter((n) => !n.is_read);

  return (
    <div style={{ maxWidth: "1150px", margin: "0 auto", padding: "24px" }}>
      {/* Шапка з перемикачем ролей */}
      <header style={styles.header}>
        <div>
          <h1 style={{ margin: 0, fontSize: "24px" }}>🚛 Система управління автопарком</h1>
          <span style={{ fontSize: "13px", color: "#64748b" }}>
            Архітектура: REST API + GoF (State, Observer, Strategy, Factory, Decorator)
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <span style={{ fontSize: "14px", fontWeight: 600 }}>Режим доступу:</span>
          <button
            onClick={() => setRole("dispatcher")}
            style={role === "dispatcher" ? styles.roleBtnActive : styles.roleBtn}
          >
            👨‍💼 Диспетчер (Клієнт)
          </button>
          <button
            onClick={() => setRole("admin")}
            style={role === "admin" ? styles.roleBtnActive : styles.roleBtn}
          >
            🛠️ Адміністратор
          </button>
        </div>
      </header>

      {/* Блок сповіщень (Observer) */}
      {unreadNotifs.length > 0 && (
        <div style={styles.alertBox}>
          <strong>🔔 Сповіщення системи (Observer):</strong>
          {unreadNotifs.map((n) => (
            <div key={n.id_notification} style={styles.alertItem}>
              <span>{n.message} (до {n.to_date})</span>
              <button onClick={() => markRead(n.id_notification)} style={styles.smallBtn}>
                Ознайомлений
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Навігація по розділах */}
      <nav style={styles.nav}>
        <button onClick={() => setTab("cars")} style={tab === "cars" ? styles.tabActive : styles.tab}>
          🚗 Автомобілі ({cars.length})
        </button>
        <button onClick={() => setTab("routes")} style={tab === "routes" ? styles.tabActive : styles.tab}>
          🗺️ Рейси та Водії ({routes.length})
        </button>
        <button onClick={() => setTab("expenses")} style={tab === "expenses" ? styles.tabActive : styles.tab}>
          ⛽ Витрати та Паливо ({expenses.length})
        </button>
        <button onClick={() => setTab("maintenance")} style={tab === "maintenance" ? styles.tabActive : styles.tab}>
          🔧 Планове ТО ({maintenances.length})
        </button>
      </nav>

      {/* ==================== ВКЛАДКА 1: АВТОМОБІЛІ ==================== */}
      {tab === "cars" && (
        <div>
          {role === "admin" && (
            <div style={styles.card}>
              <h3 style={{ marginTop: 0 }}>[Адмін] Реєстрація нового автомобіля</h3>
              <form onSubmit={addCar} style={styles.formGrid}>
                <input placeholder="Модель (Audi A7)" value={carForm.model} onChange={(e) => setCarForm({ ...carForm, model: e.target.value })} required />
                <input placeholder="VIN-код" value={carForm.vin} onChange={(e) => setCarForm({ ...carForm, vin: e.target.value })} required />
                <input placeholder="Номер (число)" type="number" value={carForm.plate_number} onChange={(e) => setCarForm({ ...carForm, plate_number: e.target.value })} required />
                <input placeholder="Рік" type="number" value={carForm.year} onChange={(e) => setCarForm({ ...carForm, year: e.target.value })} required />
                <input placeholder="Пробіг (км)" type="number" value={carForm.mileage} onChange={(e) => setCarForm({ ...carForm, mileage: e.target.value })} required />
                <button type="submit" style={styles.primaryBtn}>+ Додати авто</button>
              </form>
            </div>
          )}

          {selectedReport && (
            <div style={{ ...styles.card, background: "#eff6ff", border: "1px solid #bfdbfe" }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <h4 style={{ margin: 0 }}>📊 Зведена картка авто (Патерн Decorator): {selectedReport.model}</h4>
                <button onClick={() => setSelectedReport(null)} style={styles.smallBtn}>Закрити</button>
              </div>
              <p style={{ marginBottom: 0 }}>
                Пробіг: <b>{selectedReport.mileage} км</b> | Загальні витрати: <b>{selectedReport.total_expenses} грн</b> ({selectedReport.expenses_count} чеків) | Наступне ТО на: <b>{selectedReport.next_service_km || "не задано"} км</b>
              </p>
            </div>
          )}

          <div style={styles.card}>
            <table style={styles.table}>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Модель</th>
                  <th>Рік</th>
                  <th>VIN</th>
                  <th>Номер</th>
                  <th>Пробіг</th>
                  <th>Статус (State)</th>
                  <th>Дії</th>
                </tr>
              </thead>
              <tbody>
                {cars.map((c) => (
                  <tr key={c.id_car}>
                    <td>{c.id_car}</td>
                    <td><b>{c.model}</b></td>
                    <td>{c.year}</td>
                    <td><code>{c.vin}</code></td>
                    <td>{c.plate_number}</td>
                    <td>{c.mileage} км</td>
                    <td>
                      <span style={getStatusBadge(c.status)}>
                        {c.status === "available" ? "Вільний" : c.status === "on_trip" ? "У рейсі" : "На ТО"}
                      </span>
                    </td>
                    <td style={{ display: "flex", gap: "6px" }}>
                      {role === "admin" && (
                        <button onClick={() => toggleCarMaintenance(c)} style={styles.smallBtn}>
                          {c.status === "maintenance" ? "Повернути з ТО" : "На ТО"}
                        </button>
                      )}
                      <button onClick={() => viewDecoratedReport(c.id_car)} style={styles.smallBtn}>
                        Звіт (Decorator)
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ==================== ВКЛАДКА 2: РЕЙСИ ТА ВОДІЇ ==================== */}
      {tab === "routes" && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "20px" }}>
          <div>
            <div style={styles.card}>
              <h3 style={{ marginTop: 0 }}>Випуск авто в рейс (State)</h3>
              <form onSubmit={startRoute} style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                <select value={routeForm.vehicle_id} onChange={(e) => setRouteForm({ ...routeForm, vehicle_id: e.target.value })} required>
                  <option value="">Оберіть автомобіль...</option>
                  {cars.map((c) => (
                    <option key={c.id_car} value={c.id_car}>{c.model} ({c.plate_number}) — [{c.status}]</option>
                  ))}
                </select>
                <select value={routeForm.driver_id} onChange={(e) => setRouteForm({ ...routeForm, driver_id: e.target.value })} required>
                  <option value="">Оберіть водія...</option>
                  {drivers.map((d) => (
                    <option key={d.id_driver} value={d.id_driver}>{d.name} (Посвідчення: {d.id_licence})</option>
                  ))}
                </select>
                <input placeholder="Звідки (напр. Львів)" value={routeForm.from_where} onChange={(e) => setRouteForm({ ...routeForm, from_where: e.target.value })} required />
                <input placeholder="Куди (напр. Київ)" value={routeForm.destination} onChange={(e) => setRouteForm({ ...routeForm, destination: e.target.value })} required />
                <button type="submit" style={styles.primaryBtn}>🚀 Відправити в рейс</button>
              </form>
            </div>

            <div style={styles.card}>
              <h3 style={{ marginTop: 0 }}>Журнал маршрутів</h3>
              <table style={styles.table}>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Маршрут</th>
                    <th>Авто / Водій</th>
                    <th>Статус</th>
                    <th>Дія</th>
                  </tr>
                </thead>
                <tbody>
                  {routes.map((r) => (
                    <tr key={r.id_route}>
                      <td>{r.id_route}</td>
                      <td>{r.from_where} → {r.destination}</td>
                      <td>Авто #{r.vehicle_id} / Водій #{r.driver_id}</td>
                      <td>{r.status === "in_progress" ? "🟡 В дорозі" : "✅ Завершено"}</td>
                      <td>
                        {r.status === "in_progress" && (
                          <button onClick={() => finishRoute(r.id_route)} style={styles.smallBtn}>
                            Завершити рейс
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            {role === "admin" && (
              <div style={styles.card}>
                <h3 style={{ marginTop: 0 }}>[Адмін] Додати водія</h3>
                <form onSubmit={addDriver} style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                  <input placeholder="ПІБ водія" value={driverForm.name} onChange={(e) => setDriverForm({ ...driverForm, name: e.target.value })} required />
                  <input placeholder="Номер посвідчення" value={driverForm.id_licence} onChange={(e) => setDriverForm({ ...driverForm, id_licence: e.target.value })} required />
                  <input placeholder="Закріплене авто" value={driverForm.car} onChange={(e) => setDriverForm({ ...driverForm, car: e.target.value })} />
                  <button type="submit" style={styles.primaryBtn}>+ Додати водія</button>
                </form>
              </div>
            )}

            <div style={styles.card}>
              <h3 style={{ marginTop: 0 }}>База водіїв</h3>
              <table style={styles.table}>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Ім'я</th>
                    <th>Посвідчення</th>
                    <th>Рейтинг</th>
                  </tr>
                </thead>
                <tbody>
                  {drivers.map((d) => (
                    <tr key={d.id_driver}>
                      <td>{d.id_driver}</td>
                      <td><b>{d.name}</b></td>
                      <td>{d.id_licence}</td>
                      <td>⭐ {d.rating}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ==================== ВКЛАДКА 3: ВИТРАТИ ТА STRATEGY ==================== */}
      {tab === "expenses" && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "20px" }}>
          <div style={styles.card}>
            <h3 style={{ marginTop: 0 }}>Калькулятор витрат палива (Патерн Strategy)</h3>
            <form onSubmit={runFuelStrategy} style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <input type="number" placeholder="Дистанція (км)" value={fuelCalc.distance_km} onChange={(e) => setFuelCalc({ ...fuelCalc, distance_km: e.target.value })} required />
              <input type="number" placeholder="Ціна палива (грн/л)" value={fuelCalc.fuel_price} onChange={(e) => setFuelCalc({ ...fuelCalc, fuel_price: e.target.value })} required />
              <select value={fuelCalc.mode} onChange={(e) => setFuelCalc({ ...fuelCalc, mode: e.target.value })}>
                <option value="highway">Стратегія: Траса (7.5 л / 100 км)</option>
                <option value="city">Стратегія: Місто (10.5 л / 100 км)</option>
                <option value="winter">Стратегія: Зима / Вантаж (12.0 л / 100 км)</option>
              </select>
              <button type="submit" style={styles.primaryBtn}>Розрахувати вартість</button>
            </form>
            {fuelResult && (
              <div style={{ marginTop: "15px", padding: "12px", background: "#f0fdf4", borderRadius: "6px" }}>
                Режим: <b>{fuelResult.mode}</b><br />
                Витрачено палива: <b>{fuelResult.liters} л</b> | Сума: <b>{fuelResult.total_cost} грн</b>
              </div>
            )}
          </div>

          <div style={styles.card}>
            <h3 style={{ marginTop: 0 }}>Фіксація витрат (Патерн Factory Method)</h3>
            <form onSubmit={addExpense} style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <select value={expenseForm.vehicle_id} onChange={(e) => setExpenseForm({ ...expenseForm, vehicle_id: e.target.value })} required>
                <option value="">Оберіть авто...</option>
                {cars.map((c) => <option key={c.id_car} value={c.id_car}>{c.model} ({c.plate_number})</option>)}
              </select>
              <select value={expenseForm.category_key} onChange={(e) => setExpenseForm({ ...expenseForm, category_key: e.target.value })}>
                <option value="fuel">Паливо (АЗС)</option>
                <option value="repair">Ремонт та запчастини</option>
                <option value="insurance">Страхування (ОСЦПВ/КАСКО)</option>
              </select>
              <input type="number" placeholder="Сума (грн)" value={expenseForm.amount} onChange={(e) => setExpenseForm({ ...expenseForm, amount: e.target.value })} required />
              <button type="submit" style={styles.primaryBtn}>+ Записати витрату</button>
            </form>
          </div>

          <div style={{ ...styles.card, gridColumn: "1 / -1" }}>
            <h3 style={{ marginTop: 0 }}>Історія витрат автопарку</h3>
            <table style={styles.table}>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Авто ID</th>
                  <th>Категорія</th>
                  <th>Сума</th>
                  <th>Дата</th>
                  <th>Номер чеку</th>
                </tr>
              </thead>
              <tbody>
                {expenses.map((ex) => (
                  <tr key={ex.id_expenses}>
                    <td>{ex.id_expenses}</td>
                    <td>Авто #{ex.vehicle_id}</td>
                    <td>{ex.category}</td>
                    <td><b>{ex.amount} грн</b></td>
                    <td>{ex.date}</td>
                    <td>#{ex.receipt_ref}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ==================== ВКЛАДКА 4: ПЛАНОВЕ ТО ==================== */}
      {tab === "maintenance" && (
        <div>
          {role === "admin" && (
            <div style={styles.card}>
              <h3 style={{ marginTop: 0 }}>[Адмін] Запланувати технічне обслуговування</h3>
              <form onSubmit={addMaintenance} style={styles.formGrid}>
                <select value={maintForm.vehicle_id} onChange={(e) => setMaintForm({ ...maintForm, vehicle_id: e.target.value })} required>
                  <option value="">Оберіть авто...</option>
                  {cars.map((c) => <option key={c.id_car} value={c.id_car}>{c.model} ({c.mileage} км)</option>)}
                </select>
                <input type="date" value={maintForm.scheduled_date} onChange={(e) => setMaintForm({ ...maintForm, scheduled_date: e.target.value })} required />
                <input type="number" placeholder="Цільовий пробіг ТО (км)" value={maintForm.mileage_target} onChange={(e) => setMaintForm({ ...maintForm, mileage_target: e.target.value })} required />
                <input placeholder="Вид робіт (Заміна мастила)" value={maintForm.work_performed} onChange={(e) => setMaintForm({ ...maintForm, work_performed: e.target.value })} required />
                <button type="submit" style={styles.primaryBtn}>+ Запланувати ТО</button>
              </form>
            </div>
          )}

          <div style={styles.card}>
            <h3 style={{ marginTop: 0 }}>Графік технічного обслуговування</h3>
            <table style={styles.table}>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Авто ID</th>
                  <th>Роботи</th>
                  <th>План. дата</th>
                  <th>Ліміт пробігу</th>
                  <th>Статус</th>
                </tr>
              </thead>
              <tbody>
                {maintenances.map((m) => (
                  <tr key={m.id_service}>
                    <td>{m.id_service}</td>
                    <td>Авто #{m.vehicle_id}</td>
                    <td><b>{m.work_performed}</b></td>
                    <td>{m.scheduled_date}</td>
                    <td>{m.mileage_target} км</td>
                    <td>{m.completed_date ? `✅ Виконано (${m.completed_date})` : "⏳ Заплановано"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

const getStatusBadge = (status) => ({
  padding: "4px 10px",
  borderRadius: "12px",
  fontSize: "12px",
  fontWeight: 600,
  background: status === "available" ? "#dcfce7" : status === "on_trip" ? "#fef3c7" : "#fee2e2",
  color: status === "available" ? "#166534" : status === "on_trip" ? "#92400e" : "#991b1b",
});

const styles = {
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", background: "#fff", padding: "18px 24px", borderRadius: "10px", boxShadow: "0 1px 3px rgba(0,0,0,0.08)", marginBottom: "20px" },
  roleBtn: { padding: "8px 14px", border: "1px solid #cbd5e1", background: "#f8fafc", borderRadius: "6px", cursor: "pointer" },
  roleBtnActive: { padding: "8px 14px", border: "1px solid #2563eb", background: "#2563eb", color: "#fff", borderRadius: "6px", cursor: "pointer", fontWeight: 600 },
  alertBox: { background: "#fef2f2", border: "1px solid #fecaca", color: "#991b1b", padding: "14px 18px", borderRadius: "8px", marginBottom: "20px" },
  alertItem: { display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "8px", paddingTop: "8px", borderTop: "1px solid #fee2e2" },
  nav: { display: "flex", gap: "10px", marginBottom: "20px" },
  tab: { padding: "10px 18px", background: "#e2e8f0", border: "none", borderRadius: "8px", cursor: "pointer", fontWeight: 500, color: "#334155" },
  tabActive: { padding: "10px 18px", background: "#0f172a", border: "none", borderRadius: "8px", cursor: "pointer", fontWeight: 600, color: "#fff" },
  card: { background: "#fff", padding: "20px", borderRadius: "10px", boxShadow: "0 1px 3px rgba(0,0,0,0.08)", marginBottom: "20px" },
  formGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: "10px" },
  primaryBtn: { padding: "9px 16px", background: "#2563eb", color: "#fff", border: "none", borderRadius: "6px", cursor: "pointer", fontWeight: 600 },
  smallBtn: { padding: "5px 10px", background: "#f1f5f9", border: "1px solid #cbd5e1", borderRadius: "5px", cursor: "pointer", fontSize: "12px" },
  table: { width: "100%", borderCollapse: "collapse", textAlign: "left", fontSize: "14px" },
};