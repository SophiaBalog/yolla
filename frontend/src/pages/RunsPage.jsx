import { useCallback, useEffect, useState } from "react";
import { api, normalizeList } from "../api/client";

export default function RunsPage({ selectedDate, onError }) {
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(false);

  const loadRuns = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getRuns({ date: selectedDate });
      setRuns(normalizeList(res));
    } catch (err) {
      setRuns([]);
      onError?.(err.message || "Не вдалося завантажити рейси");
    } finally {
      setLoading(false);
    }
  }, [selectedDate, onError]);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  return (
    <>
      <h1 className="page-title">Рейси</h1>
      <p className="page-subtitle">
        {loading
          ? "Завантаження рейсів..."
          : `Дата: ${selectedDate} · Рейси доставки`}
      </p>

      <div className="card">
        <h2>Рейси доставки на {selectedDate}</h2>
        {runs.length === 0 ? (
          <p className="muted">
            {loading
              ? "Завантаження рейсів..."
              : "Рейсів на обрану дату не знайдено."}
          </p>
        ) : (
          <div className="table-wrap">
            <table className="orders-table">
              <thead>
                <tr>
                  <th>Рейс</th>
                  <th>Зона</th>
                  <th>Кур'єр</th>
                  <th>Дедлайн</th>
                  <th>Відправлення</th>
                  <th>Місця</th>
                  <th>Статус</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => {
                  const rid = r.run_id ?? r.id;
                  return (
                    <tr key={rid}>
                      <td>
                        <strong>#{rid}</strong>
                        {r.run_no ? <div className="muted small">№{r.run_no}</div> : null}
                      </td>
                      <td>{r.zone_name || r.zone || "—"}</td>
                      <td>{r.courier_name || "—"}</td>
                      <td>{r.cutoff_at || "—"}</td>
                      <td>{r.departs_at || "—"}</td>
                      <td>
                        {r.max_orders === null || r.max_orders === undefined
                          ? "—"
                          : `${r.active_orders_count ?? 0}/${r.max_orders}`}
                      </td>
                      <td>{r.status || "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
