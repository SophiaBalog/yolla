const STATUS_OPTIONS = [
  { value: "new", label: "Нове" },
  { value: "confirmed", label: "Підтверджено" },
  { value: "cooking", label: "Готується" },
  { value: "delivering", label: "В дорозі" },
  { value: "completed", label: "Доставлено" },
  { value: "cancelled", label: "Скасовано" },
];

export default function OrdersTable({
  orders,
  loading,
  noteDrafts,
  onNoteChange,
  onStatusChange,
  onSaveNote,
}) {
  if (orders.length === 0) {
    return (
      <div className="card">
        <p className="muted">
          {loading ? "Завантаження замовлень..." : "Замовлень за вибраними фільтрами немає."}
        </p>
      </div>
    );
  }

  return (
    <div className="card table-wrap">
      <table className="orders-table">
        <thead>
          <tr>
            <th>№</th>
            <th>Клієнт</th>
            <th>Канал / Тип</th>
            <th>Сума</th>
            <th>Статус</th>
            <th>Примітка адміна</th>
          </tr>
        </thead>
        <tbody>
          {orders.map((order) => {
            const oid = order.order_id ?? order.id;
            return (
              <tr key={oid}>
                <td><strong>#{oid}</strong></td>
                <td>
                  <div>{order.customer_name || order.full_name || "Клієнт"}</div>
                  <div className="muted small">
                    {order.customer_phone || order.phone_number || "—"}
                  </div>
                </td>
                <td>
                  <div>{order.source_bot || "—"}</div>
                  <div className="muted small">{order.delivery_type || "—"}</div>
                </td>
                <td><strong>{order.total_amount} грн</strong></td>
                <td>
                  <select
                    value={order.status || "new"}
                    onChange={(e) => onStatusChange(oid, e.target.value)}
                  >
                    {STATUS_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <div className="note-box">
                    <input
                      type="text"
                      placeholder="Примітка..."
                      value={noteDrafts[oid] ?? ""}
                      onChange={(e) => onNoteChange(oid, e.target.value)}
                    />
                    <button className="btn-secondary" onClick={() => onSaveNote(oid)}>
                      Зберегти
                    </button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}