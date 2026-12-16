const STATUS_OPTIONS = [
  { value: "", label: "Усі статуси" },
  { value: "new", label: "Нові" },
  { value: "in_progress", label: "В роботі" },
  { value: "converted_to_order", label: "Оформлено в замовлення" },
  { value: "resolved", label: "Закрито" },
];

const SOURCE_OPTIONS = [
  { value: "", label: "Усі канали" },
  { value: "telegram", label: "Telegram" },
  { value: "viber", label: "Viber" },
];

export default function MessagesFilters({
  statusFilter,
  sourceFilter,
  onStatusChange,
  onSourceChange,
}) {
  return (
    <div className="filters-bar card">
      <select value={statusFilter} onChange={(e) => onStatusChange(e.target.value)}>
        {STATUS_OPTIONS.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>

      <select value={sourceFilter} onChange={(e) => onSourceChange(e.target.value)}>
        {SOURCE_OPTIONS.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
}