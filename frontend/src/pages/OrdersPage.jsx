import { useCallback, useEffect, useMemo, useState } from "react";
import { api, normalizeList } from "../api/client";
import OrdersFilters from "../components/OrdersFilters";
import OrdersTable from "../components/OrdersTable";

export default function OrdersPage({ selectedDate, refreshSignal }) {
  const [statusFilter, setStatusFilter] = useState("");
  const [runFilter, setRunFilter] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  const [orders, setOrders] = useState([]);
  const [runs, setRuns] = useState([]);
  const [noteDrafts, setNoteDrafts] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ordersRes, runsRes] = await Promise.allSettled([
        api.getOrders({ date: selectedDate, status: statusFilter, run_id: runFilter }),
        api.getRuns({ date: selectedDate }),
      ]);

      if (ordersRes.status === "fulfilled") {
        const list = normalizeList(ordersRes.value);
        setOrders(list);
        setNoteDrafts((prev) => {
          const next = { ...prev };
          list.forEach((o) => {
            const id = o.order_id ?? o.id;
            if (id !== undefined && next[id] === undefined) {
              next[id] = o.admin_note || "";
            }
          });
          return next;
        });
      } else {
        setError(ordersRes.reason?.message || "Не вдалося завантажити замовлення");
      }

      if (runsRes.status === "fulfilled") {
        setRuns(normalizeList(runsRes.value));
      }
    } finally {
      setLoading(false);
    }
  }, [selectedDate, statusFilter, runFilter]);

  useEffect(() => {
    loadData();
  }, [loadData, refreshSignal]);

  const filteredOrders = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return orders;
    return orders.filter((o) => {
      const idStr = String(o.order_id ?? o.id ?? "");
      const nameStr = String(o.customer_name ?? o.full_name ?? "").toLowerCase();
      const phoneStr = String(o.customer_phone ?? o.phone_number ?? "").toLowerCase();
      return idStr.includes(q) || nameStr.includes(q) || phoneStr.includes(q);
    });
  }, [orders, searchQuery]);

  const handleStatusChange = async (orderId, nextStatus) => {
    setError("");
    try {
      await api.patchOrder(orderId, { status: nextStatus });
      setNotice(`Статус замовлення #${orderId} оновлено.`);
      await loadData();
    } catch (err) {
      setError(err.message || "Помилка оновлення статусу");
    }
  };

  const handleNoteChange = (orderId, value) => {
    setNoteDrafts((prev) => ({ ...prev, [orderId]: value }));
  };

  const handleSaveNote = async (orderId) => {
    setError("");
    try {
      await api.patchOrder(orderId, { admin_note: noteDrafts[orderId] ?? "" });
      setNotice(`Примітку до замовлення #${orderId} збережено.`);
      await loadData();
    } catch (err) {
      setError(err.message || "Помилка збереження примітки");
    }
  };

  return (
    <>
      <h1 className="page-title">Замовлення</h1>
      <p className="page-subtitle">Список замовлень з бекенду, зміна статусів та примітки адміністратора</p>

      {notice && <div className="notice">{notice}</div>}
      {error && <div className="error-box">{error}</div>}

      <OrdersFilters
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        statusFilter={statusFilter}
        onStatusChange={setStatusFilter}
        runFilter={runFilter}
        onRunChange={setRunFilter}
        runs={runs}
      />

      <OrdersTable
        orders={filteredOrders}
        loading={loading}
        noteDrafts={noteDrafts}
        onNoteChange={handleNoteChange}
        onStatusChange={handleStatusChange}
        onSaveNote={handleSaveNote}
      />
    </>
  );
}