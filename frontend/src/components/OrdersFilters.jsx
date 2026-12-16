const ORDER_STATUSES = [
  { value: "", label: "Усі статуси" },
  { value: "new", label: "Нове" },
  { value: "confirmed", label: "Підтверджено" },
  { value: "cooking", label: "Готується" },
  { value: "delivering", label: "В дорозі" },
  { value: "completed", label: "Доставлено" },
  { value: "cancelled", label: "Скасовано" },
];

export default function OrdersFilters({
  searchQuery,
  onSearchChange,
  statusFilter,
  onStatusChange,
  runFilter,
  onRunChange,
  runs,
}) {
  return (
    <div className="card filters-row">
      <input
        type="text"
        placeholder="Пошук: №, ім'я або телефон"
        value={searchQuery}
        onChange={(e) => onSearchChange(e.target.value)}
      />

      <select value={statusFilter} onChange={(e) => onStatusChange(e.target.value)}>
        {ORDER_STATUSES.map((s) => (
          <option key={s.value} value={s.value}>
            {s.label}
          </option>
        ))}
      </select>

      <select value={runFilter} onChange={(e) => onRunChange(e.target.value)}>
        <option value="">Усі рейси</option>
        {runs.map((r) => {
          const rid = r.run_id ?? r.id;
          return (
            <option key={rid} value={rid}>
              Рейс #{rid} ({r.zone_name || r.zone || "доставка"})
            </option>
          );
        })}
      </select>
    </div>
  );
}