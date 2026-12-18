import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";

const CATEGORIES = [
  { key: "first", label: "Перші страви" },
  { key: "salads", label: "Салати" },
  { key: "main", label: "Другі страви / Основні" },
  { key: "sides", label: "Гарніри" },
  { key: "drinks", label: "Напої" },
  { key: "other", label: "Інше" },
];

const CATEGORY_KEYS = new Set(CATEGORIES.map((category) => category.key));

const GROUPS = [
  { key: "items", title: "Страви", addLabel: "Додати страву" },
  { key: "combos", title: "Комбо", addLabel: "Додати комбо" },
];

function emptyForm() {
  return { isActive: true, items: [], combos: [] };
}

function normalizeCategory(value) {
  return CATEGORY_KEYS.has(value) ? value : "other";
}

function rowsFromGroup(group, { withCategory = false } = {}) {
  if (!group || typeof group !== "object" || Array.isArray(group)) return [];

  return Object.entries(group).map(([id, value]) => {
    if (!value || typeof value !== "object") {
      return {
        id,
        name: id,
        price: value === undefined || value === null ? "" : String(value),
        category: "other",
      };
    }

    return {
      id,
      name: String(value.name ?? value.title ?? id),
      price: value.price === undefined || value.price === null ? "" : String(value.price),
      category: withCategory ? normalizeCategory(value.category) : "other",
    };
  });
}

function formFromMenu(menu) {
  if (!menu || typeof menu !== "object") return emptyForm();

  const data =
    menu.menu_data && typeof menu.menu_data === "object" ? menu.menu_data : {};

  return {
    isActive: Boolean(menu.is_active),
    items: rowsFromGroup(data.items, { withCategory: true }),
    combos: rowsFromGroup(data.combos),
  };
}

function groupFromRows(rows, { withCategory = false } = {}) {
  const group = {};
  rows.forEach((row) => {
    const id = String(row.id).trim();
    if (!id) return;
    const entry = { name: row.name.trim(), price: Number(row.price) };
    if (withCategory) {
      entry.category = normalizeCategory(row.category);
    }
    group[id] = entry;
  });
  return group;
}

function nextRowId(rows) {
  const numericIds = rows
    .map((row) => Number(row.id))
    .filter((value) => Number.isInteger(value) && value > 0);

  let next = numericIds.length ? Math.max(...numericIds) + 1 : 1;
  while (rows.some((row) => String(row.id) === String(next))) {
    next += 1;
  }
  return String(next);
}

function isMenuNotFound(err) {
  if (err?.status === 404) return true;
  return /404|не знайдено/i.test(String(err?.message || ""));
}

function validateRows(rows, label) {
  for (const row of rows) {
    if (!String(row.name).trim()) {
      return `Заповни назву для ${label}.`;
    }
    const price = Number(row.price);
    if (row.price === "" || Number.isNaN(price) || price < 0) {
      return `Некоректна ціна для ${label} «${row.name}».`;
    }
  }
  return "";
}

export default function MenuPage({ selectedDate, onNotify }) {
  const [menu, setMenu] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const loadMenu = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.getMenu(selectedDate);
      const loadedMenu =
        data && typeof data === "object" && !Array.isArray(data) ? data : null;
      setMenu(loadedMenu);
      setForm(loadedMenu ? formFromMenu(loadedMenu) : emptyForm());
    } catch (err) {
      setMenu(null);
      setForm(emptyForm());
      if (!isMenuNotFound(err)) {
        setError(err.message || "Не вдалося завантажити меню");
      }
    } finally {
      setLoading(false);
    }
  }, [selectedDate]);

  useEffect(() => {
    loadMenu();
  }, [loadMenu]);

  const updateRow = (groupKey, index, field, value) => {
    setForm((prev) => ({
      ...prev,
      [groupKey]: prev[groupKey].map((row, i) =>
        i === index ? { ...row, [field]: value } : row
      ),
    }));
  };

  const addRow = (groupKey) => {
    setForm((prev) => ({
      ...prev,
      [groupKey]: [
        ...prev[groupKey],
        {
          id: nextRowId(prev[groupKey]),
          name: "",
          price: "",
          category: "other",
        },
      ],
    }));
  };

  const removeRow = (groupKey, index) => {
    setForm((prev) => ({
      ...prev,
      [groupKey]: prev[groupKey].filter((_, i) => i !== index),
    }));
  };

  const handleSave = async (event) => {
    event.preventDefault();
    if (saving) return;

    const validationError =
      validateRows(form.items, "страви") || validateRows(form.combos, "комбо");
    if (validationError) {
      setError(validationError);
      return;
    }

    const payload = {
      menu_date: selectedDate,
      is_active: form.isActive,
      menu_data: {
        items: groupFromRows(form.items, { withCategory: true }),
        combos: groupFromRows(form.combos),
      },
    };

    setSaving(true);
    setError("");
    try {
      const menuId = menu?.daily_menu_id;
      const saved = menuId
        ? await api.updateMenu(menuId, payload)
        : await api.createMenu(payload);

      const savedMenu =
        saved && typeof saved === "object" && !Array.isArray(saved)
          ? saved
          : { ...payload, daily_menu_id: menuId ?? null };

      setMenu(savedMenu);
      setForm(formFromMenu(savedMenu));
      onNotify?.(menuId ? "Денне меню оновлено" : "Денне меню створено");
    } catch (err) {
      setError(err.message || "Не вдалося зберегти меню");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <h1 className="page-title">Меню</h1>
      <p className="page-subtitle">
        {loading
          ? "Завантаження меню..."
          : `Дата: ${selectedDate} · Денне меню для замовлень`}
      </p>

      {error && <div className="error-box">{error}</div>}

      <form className="card menu-form" onSubmit={handleSave}>
        <div className="card-head">
          <div>
            <h2>Меню на {selectedDate}</h2>
            <p className="muted">
              {loading
                ? "Завантаження..."
                : menu
                  ? `ID #${menu.daily_menu_id} · статус: ${form.isActive ? "активне" : "неактивне"}`
                  : "Меню на цю дату ще не створене. Заповни позиції та збережи."}
            </p>
          </div>

          <label className="toggle-label">
            <input
              type="checkbox"
              checked={form.isActive}
              onChange={(e) =>
                setForm((prev) => ({ ...prev, isActive: e.target.checked }))
              }
            />
            Активне меню
          </label>
        </div>

        {GROUPS.map(({ key, title, addLabel }) => {
          const isItems = key === "items";

          return (
            <div className="menu-group" key={key}>
              <div className="menu-group-head">
                <h3>{title}</h3>
                <button
                  type="button"
                  className="btn-secondary small"
                  onClick={() => addRow(key)}
                >
                  {addLabel}
                </button>
              </div>

              {form[key].length === 0 ? (
                <p className="muted empty-hint">Позицій немає.</p>
              ) : (
                <div className="table-wrap">
                  <table className="orders-table menu-table">
                    <thead>
                      <tr>
                        <th>Назва</th>
                        {isItems && <th>Категорія</th>}
                        <th>Ціна, грн</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {form[key].map((row, index) => (
                        <tr key={row.id}>
                          <td>
                            <input
                              type="text"
                              placeholder="Назва"
                              value={row.name}
                              onChange={(e) =>
                                updateRow(key, index, "name", e.target.value)
                              }
                            />
                          </td>
                          {isItems && (
                            <td>
                              <select
                                className="menu-category-select"
                                value={normalizeCategory(row.category)}
                                onChange={(e) =>
                                  updateRow(key, index, "category", e.target.value)
                                }
                              >
                                {CATEGORIES.map((category) => (
                                  <option key={category.key} value={category.key}>
                                    {category.label}
                                  </option>
                                ))}
                              </select>
                            </td>
                          )}
                          <td>
                            <input
                              type="number"
                              min="0"
                              step="0.01"
                              placeholder="0.00"
                              value={row.price}
                              onChange={(e) =>
                                updateRow(key, index, "price", e.target.value)
                              }
                            />
                          </td>
                          <td>
                            <button
                              type="button"
                              className="btn-secondary small"
                              onClick={() => removeRow(key, index)}
                            >
                              Видалити
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          );
        })}

        <div className="form-actions">
          <button type="submit" className="btn-primary" disabled={saving}>
            {saving
              ? "Збереження..."
              : menu
                ? "Зберегти зміни"
                : "Створити меню"}
          </button>
        </div>
      </form>
    </>
  );
}
