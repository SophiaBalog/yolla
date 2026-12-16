const NAV_ITEMS = [
  { id: "overview", label: "Огляд бізнесу" },
  { id: "orders", label: "Замовлення" },
  { id: "messages", label: "Звернення з ботів" },
  { id: "menu", label: "Меню" },
  { id: "runs", label: "Рейси" },
];

export default function Sidebar({ activeSection, onSelectSection, counts = {} }) {
  return (
    <aside className="sidebar">
      <div className="brand">ПІЦА ЙОЛО</div>
      <div className="sidebar-caption">ЦЕНТР КЕРУВАННЯ</div>

      <nav className="nav-list">
        {NAV_ITEMS.map((item) => {
          const count = counts[item.id];
          return (
            <button
              key={item.id}
              type="button"
              className={`nav-btn ${activeSection === item.id ? "active" : ""}`}
              onClick={() => onSelectSection(item.id)}
            >
              <span>{item.label}</span>
              {typeof count === "number" && (
                <span className="nav-count"> ({count})</span>
              )}
            </button>
          );
        })}
      </nav>
    </aside>
  );
}