const STATUS_LABELS = {
  new: "Нове",
  in_progress: "В роботі",
  converted_to_order: "Оформлено в замовлення",
  resolved: "Закрито",
};

export default function MessagesList({
  messages,
  loading,
  orderIdDrafts,
  onOrderIdChange,
  onStatusChange,
  onConvertToOrder,
}) {
  if (messages.length === 0) {
    return (
      <div className="card">
        <p className="muted">
          {loading ? "Завантаження звернень..." : "Звернень за вибраними фільтрами немає."}
        </p>
      </div>
    );
  }

  return (
    <div className="stack">
      {messages.map((msg) => {
        const mid = msg.message_id ?? msg.id;
        return (
          <div className="card msg-card" key={mid}>
            <div className="msg-meta">
              <strong>
                #{mid} · {msg.source_bot || "bot"}
              </strong>
              <span className="muted">Відправник: {msg.sender_external_id || "—"}</span>
              <span className={`badge badge-${msg.status || "default"}`}>
                {STATUS_LABELS[msg.status] || msg.status}
              </span>
            </div>

            <div className="msg-text">{msg.raw_text || "(текст відсутній)"}</div>

            <div className="msg-actions">
              <button
                type="button"
                className="btn-secondary small"
                onClick={() => onStatusChange(mid, "in_progress")}
              >
                В роботу
              </button>

              <button
                type="button"
                className="btn-secondary small"
                onClick={() => onStatusChange(mid, "resolved")}
              >
                Закрити
              </button>

              <input
                type="number"
                min="1"
                placeholder="ID замовлення"
                className="order-id-input"
                value={orderIdDrafts[mid] ?? ""}
                onChange={(e) => onOrderIdChange(mid, e.target.value)}
              />

              <button
                type="button"
                className="btn-primary small"
                onClick={() => onConvertToOrder(mid)}
              >
                Прив'язати замовлення
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}