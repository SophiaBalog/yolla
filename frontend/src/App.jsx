import { useState } from "react";
import Sidebar from "./components/Sidebar";
import OrdersPage from "./pages/OrdersPage";
import MessagesPage from "./pages/MessagesPage";
import OverviewPage from "./pages/OverviewPage";
import MenuPage from "./pages/MenuPage";
import RunsPage from "./pages/RunsPage";
import "./index.css";

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function App() {
  const [section, setSection] = useState("orders"); // "overview" | "orders" | "messages" | "menu" | "runs"
  const [selectedDate, setSelectedDate] = useState(todayIso());
  const [refreshTick, setRefreshTick] = useState(0);
  const [toast, setToast] = useState("");
  const [error, setError] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    setError("");
    setTimeout(() => setToast(""), 3000);
  };

  const showError = (msg) => {
    setError(msg);
  };

  const handleRefresh = () => {
    setError("");
    setRefreshTick((t) => t + 1);
  };

  return (
    <div className="layout">
      <Sidebar activeSection={section} onSelectSection={setSection} />

      <div className="main-wrap">
        <header className="topbar">
          <div className="topbar-context">
            <strong>Львів · Єдина система замовлень</strong>
          </div>
          <div className="topbar-right">
            <span className="status-dot">● API підключено</span>
            <label className="date-picker">
              Дата:
              <input
                type="date"
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
              />
            </label>
            <button type="button" className="btn-primary" onClick={handleRefresh}>
              Оновити
            </button>
          </div>
        </header>

        <main className="content">
          {toast && <div className="toast">{toast}</div>}
          {error && <div className="alert-error">{error}</div>}

          {section === "overview" && (
            <OverviewPage
              key={`overview-${selectedDate}-${refreshTick}`}
              selectedDate={selectedDate}
              onNavigate={setSection}
              onError={showError}
            />
          )}

          {section === "orders" && (
            <OrdersPage
              key={`orders-${selectedDate}-${refreshTick}`}
              selectedDate={selectedDate}
              onNotify={showToast}
              onError={showError}
            />
          )}

          {section === "messages" && (
            <MessagesPage
              key={`messages-${refreshTick}`}
              onNotify={showToast}
              onError={showError}
            />
          )}

          {section === "overview" && (
            <div className="card">
              <h1 className="page-title">Огляд бізнесу</h1>
              <p className="page-subtitle">Дата: {selectedDate}</p>
              <button
                type="button"
                className="btn-primary"
                onClick={() => setSection("orders")}
              >
                Перейти до замовлень →
              </button>
            </div>
          )}

          {section === "menu" && (
            <MenuPage
              key={`menu-${selectedDate}-${refreshTick}`}
              selectedDate={selectedDate}
              onNotify={showToast}
            />
          )}

          {section === "runs" && (
            <RunsPage
              key={`runs-${selectedDate}-${refreshTick}`}
              selectedDate={selectedDate}
              onError={showError}
            />
          )}
        </main>
      </div>
    </div>
  );
}