const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1")
function buildUrl(path, params = {}) {
  const url = new URL(`${API_BASE}${path}`);
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, String(value));
    }
  });
  return url.toString();
}

async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  if (!res.ok) {
    const detail = data && typeof data === "object" && data.detail ? data.detail : `HTTP ${res.status}`;
    const error = new Error(detail);
    error.status = res.status;
    throw error;
  }

  return data;
}

export function normalizeList(data) {
  if (Array.isArray(data)) return data;
  if (data && Array.isArray(data.results)) return data.results;
  return [];
}

export const api = {
  getOrders(filters = {}) {
    return request(buildUrl("/orders/", filters));
  },
  patchOrder(orderId, payload) {
    return request(buildUrl(`/orders/${orderId}/`), {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  getUnrecognizedMessages(filters = {}) {
    return request(buildUrl("/bot/unrecognized-messages/", filters));
  },
  patchUnrecognizedMessage(messageId, payload) {
    return request(buildUrl(`/bot/unrecognized-messages/${messageId}/`), {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  getMenu(date = "") {
    return request(buildUrl("/menu/", date ? { date } : {}));
  },
  createMenu(payload) {
    return request(buildUrl("/menu/"), {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateMenu(menuId, payload) {
    return request(buildUrl(`/menu/${menuId}/`), {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  getRuns(filters = {}) {
    return request(buildUrl("/runs/", filters));
  },
};