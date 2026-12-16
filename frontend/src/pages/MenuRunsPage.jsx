import { useCallback, useEffect, useMemo, useState } from "react";
import { api, normalizeList } from "../api/client";

function extractMenuEntries(menuPayload) {
  if (!menuPayload || typeof menuPayload !== "object") {
    return { id: null, date: "", items: [], combos: [] };
  }

  const rawData =
    menuPayload.menu_data && typeof menuPayload.menu_data === "object"
      ? menuPayload.menu_data
      : menuPayload;

  const parseGroup = (group, kind) => {
    if (Array.isArray(group)) {
      return group.map((entry, idx) => ({
        id: String(entry?.id ?? entry?.code ?? idx),
        name: entry?.name || entry?.title || String(entry?.id ?? idx),
        price: entry?.price ?? "—",
        kind,
      }));
    }

    if (group && typeof group === "object") {
      return Object.entries(group).map(([key, val]) => {
        if (val && typeof val === "object") {
          return {
            id: String(val.id ?? key),
            name: val.name || val.title || key,
            price: val.price ?? "—",
            kind,
          };
        }
        return {
          id: String(key),
          name: String(key),
          price: val ?? "—",
          kind,
        };
      });
    }

    return [];
  };

  return {
    id: menuPayload.daily_menu_id ?? menuPayload.menu_id ?? menuPayload.id ?? null,
    date: menuPayload.menu_date ?? menuPayload.date ?? "",
    items: parseGroup(rawData.items, "Страва"),
    combos: parseGroup(rawData.combos, "Комбо"),
  };
}

export default function MenuRunsPage({ selectedDate, onError }) {
  const [menuRaw, setMenuRaw] = useState(null);
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(false);

  const loadMenuAndRuns = useCallback(async () => {
    setLoading(true);
    try {
      const [menuRes, runsRes] = await Promise.allSettled([
        api.getMenu(selectedDate),
        api.getRuns({ date: selectedDate }),
      ]);

      if (menuRes.status === "fulfilled") {
        setMenuRaw(menuRes.value);
      } else {
        setMenuRaw(null);
      }

      if (runsRes.status === "fulfilled") {
        setRuns(normalizeList(runsRes.value));
      } else {
        setRuns([]);
      }

      const runsRejected = runsRes.status === "rejected";
      const menuRejected =
        menuRes.status === "rejected" &&
        !String(menuRes.reason?.message || "").includes("404");

      if (runsRejected || menuRejected) {
        const errMsg =
          (runsRejected && runsRes.reason?.message) ||
          (menuRejected && menuRes.reason?.message) ||
          "Помилка завантаження меню та рейсів";
        onError?.(errMsg);
      }
    } finally {
      setLoading(false);
    }
  }, [selectedDate, onError]);

  useEffect(() => {
    loadMenuAndRuns();
  }, [loadMenuAndRuns]);

  const parsedMenu = useMemo(() => extractMenuEntries(menuRaw), [menuRaw]);
  const allMenuEntries = useMemo(
    () => [...parsedMenu.combos, ...parsedMenu.items],
    [parsedMenu]
  );

  return (
    <>
      <h1 className="page-title">Меню та рейси</h1>
      <p className="page-subtitle">
        {loading
          ? "Завантаження меню та рейсів..."
          : `Дата: ${selectedDate} · Активне меню та рейси доставки`}
      </p>

      <div className="card">
        <h2>
          Меню на {parsedMenu.date || selectedDate}
          {parsedMenu.id ? ` (ID #${parsedMenu.id})` : ""}
        </h2>

        {!menuRaw ? (
          <p className="muted">Активного меню на обрану дату не знайдено.</p>
        ) : allMenuEntries.length === 0 ? (
          <p className="muted">Меню завантажено, але позицій у ньому поки немає.</p>
        ) : (
          <div className="menu-grid">
            {allMenuEntries.map((entry) => (
              <div className="card menu-item-card" key={`${entry.kind}-${entry.id}`}>
                <div className="small muted">
                  {entry.kind} · {entry.id}
                </div>
                <h3>{entry.name}</h3>
                <div className="price">{entry.price} грн</div>
              </div>
            ))}
          </div>
        )}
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
                  <span>{r.status || "—"}</span>
                  {r.cutoff_at ? ` · дедлайн: ${r.cutoff_at}` : ""}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </>
  );
}