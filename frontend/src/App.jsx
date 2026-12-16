import { useState } from "react";
import OrdersPage from "./pages/OrdersPage";
import MessagesPage from "./pages/MessagesPage"
import "./index.css";

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function App() {
  const [selectedDate, setSelectedDate] = useState(todayIso());
  const [refreshSignal, setRefreshSignal] = useState(0);

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">ПІЦА ЙОЛО</div>
        <div className="nav-item active">Замовлення</div>
      </aside>

      <div className="main-wrap">
        <header className="topbar">
          <strong>Львів · Адмін-панель</strong>
          <div className="topbar-controls">
            <label className="field-inline">
              Дата:
              <input
                type="date"
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
              />
            </label>
            <button
              className="btn-primary"
              onClick={() => setRefreshSignal((n) => n + 1)}
            >
              Оновити
            </button>
          </div>
        </header>

        <main className="content">
          <OrdersPage selectedDate={selectedDate} refreshSignal={refreshSignal} />
          <MessagesPage />
        </main>
      </div>
    </div>
  );
}