import { useCallback, useEffect, useMemo, useState } from "react";
import { api, normalizeList } from "../api/client";

export default function OverviewPage({ selectedDate, onNavigate, onError }) {
  const [orders, setOrders] = useState([]);
  const [newMessagesCount, setNewMessagesCount] = useState(0);
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(false);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    try {
      const [ordersRes, msgsRes, runsRes] = await Promise.allSettled([
        api.getOrders({ date: selectedDate }),
        api.getUnrecognizedMessages({ status: "new" }),
        api.getRuns({ date: selectedDate }),
      ]);

      if (ordersRes.status === "fulfilled") {
        setOrders(normalizeList(ordersRes.value));
      } else {
        setOrders([]);
      }

      if (msgsRes.status === "fulfilled") {
        setNewMessagesCount(normalizeList(msgsRes.value).length);
      } else {
        setNewMessagesCount(0);
      }

      if (runsRes.status === "fulfilled") {
        setRuns(normalizeList(runsRes.value));
      } else {
        setRuns([]);
      }

      const firstErr = [ordersRes, msgsRes, runsRes].find((r) => r.status === "rejected");
      if (firstErr) {
        onError?.(firstErr.reason?.message || "Помилка завантаження даних огляду");
      }
    } finally {
      setLoading(false);
    }
  }, [selectedDate, onError]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const metrics = useMemo(() => {
    const totalOrders = orders.length;
    const revenue = orders.reduce((sum, o) => sum + (Number(o.total_amount) || 0), 0);
    const avgCheck = totalOrders ? Math.round(revenue / totalOrders) : 0;
    const tgCount = orders.filter((o) => o.source_bot === "telegram").length;
    const vbCount = orders.filter((o) => o.source_bot === "viber").length;
    return { totalOrders, revenue, avgCheck, tgCount, vbCount };
  }, [orders]);

  return (
    <>
      <h1 className="page-title">Огляд бізнесу</h1>
      <p className="page-subtitle">
        {loading
          ? "Оновлення показників..."
          : `Дата: ${selectedDate} · Дані з центрального Django API`}
      </p>

      <div className="kpi-grid">
        <div className="card">
          <div className="kpi-label">Замовлення за день</div>
          <div className="kpi-value">{metrics.totalOrders}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Сума замовлень</div>
          <div className="kpi-value">{metrics.revenue.toFixed(2)} грн</div>
        </div>
        <div className="card">
          <div className="kpi-label">Середній чек</div>
          <div className="kpi-value">{metrics.avgCheck} грн</div>
        </div>
        <div className="card">
          <div className="kpi-label">Нові звернення з ботів</div>
          <div className="kpi-value">{newMessagesCount}</div>
        </div>
      </div>

      <div className="two-col">
        <div className="card">
          <h2>Канали та швидкі дії</h2>
          <p className="muted">
            Telegram: <strong>{metrics.tgCount}</strong> · Viber:{" "}
            <strong>{metrics.vbCount}</strong>
          </p>
          <div className="msg-actions">
            <button
              type="button"
              className="btn-primary"
              onClick={() => onNavigate?.("orders")}
            >
              До замовлень →
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => onNavigate?.("messages")}
            >
              Звернення з ботів ({newMessagesCount})
            </button>
          </div>
        </div>

        <div className="card">
          <h2>Рейси доставки на {selectedDate}</h2>
          {runs.length === 0 ? (
            <p className="muted">Рейсів на обрану дату не знайдено.</p>
          ) : (
            <ul className="clean-list">
              {runs.map((r) => {
                const rid = r.run_id ?? r.id;
                return (
                  <li key={rid}>
                    <strong>Рейс #{rid}</strong> — {r.zone_name || r.zone || "Зона"} · статус:{" "}
                    <span>{r.status}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </>
  );
}