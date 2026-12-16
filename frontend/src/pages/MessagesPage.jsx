import { useCallback, useEffect, useMemo, useState } from "react";
import { api, normalizeList } from "../api/client";
import MessagesFilters from "../components/MessagesFilters";
import MessagesList from "../components/MessagesList";

export default function MessagesPage({ onNotify, onError }) {
  const [statusFilter, setStatusFilter] = useState("new");
  const [sourceFilter, setSourceFilter] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [orderIdDrafts, setOrderIdDrafts] = useState({});

  const loadMessages = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getUnrecognizedMessages({
        status: statusFilter,
        source_bot: sourceFilter,
      });
      setMessages(normalizeList(res));
    } catch (err) {
      onError?.(err.message || "Помилка завантаження звернень");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, sourceFilter, onError]);

  useEffect(() => {
    loadMessages();
  }, [loadMessages]);

  const visibleMessages = useMemo(() => {
    if (!sourceFilter) return messages;
    return messages.filter((m) => m.source_bot === sourceFilter);
  }, [messages, sourceFilter]);

  const handleOrderIdChange = (messageId, value) => {
    setOrderIdDrafts((prev) => ({ ...prev, [messageId]: value }));
  };

  const handleStatusChange = async (messageId, nextStatus) => {
    try {
      await api.patchUnrecognizedMessage(messageId, { status: nextStatus });
      onNotify?.(`Звернення #${messageId} оновлено`);
      await loadMessages();
    } catch (err) {
      onError?.(err.message || "Не вдалося оновити звернення");
    }
  };

  const handleConvertToOrder = async (messageId) => {
    const rawOrderId = String(orderIdDrafts[messageId] ?? "").trim();
    const orderIdNum = Number(rawOrderId);
    if (!rawOrderId || !Number.isInteger(orderIdNum) || orderIdNum <= 0) {
      onError?.("Вкажи коректний числовий ID замовлення для прив'язки");
      return;
    }

    try {
      await api.patchUnrecognizedMessage(messageId, {
        status: "converted_to_order",
        resolved_order: orderIdNum,
      });
      onNotify?.(`Звернення #${messageId} прив'язано до замовлення #${orderIdNum}`);
      await loadMessages();
    } catch (err) {
      onError?.(err.message || "Не вдалося прив'язати замовлення");
    }
  };

  return (
    <>
      <h1 className="page-title">Нерозпізнані звернення з ботів</h1>
      <p className="page-subtitle">Повідомлення з Telegram та Viber для ручної обробки</p>

      <MessagesFilters
        statusFilter={statusFilter}
        sourceFilter={sourceFilter}
        onStatusChange={setStatusFilter}
        onSourceChange={setSourceFilter}
      />

      <MessagesList
        messages={visibleMessages}
        loading={loading}
        orderIdDrafts={orderIdDrafts}
        onOrderIdChange={handleOrderIdChange}
        onStatusChange={handleStatusChange}
        onConvertToOrder={handleConvertToOrder}
      />
    </>
  );
}