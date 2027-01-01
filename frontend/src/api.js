const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

function authHeaders() {
  const token = localStorage.getItem("zakati_access_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function parseResponseError(response) {
  let data = null;
  const text = await response.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  const detail = data?.detail;
  const rawMsg =
    typeof detail === "string"
      ? detail
      : Array.isArray(detail)
        ? detail.map((d) => d.msg || JSON.stringify(d)).join(", ")
        : "Une erreur est survenue.";
  const code = data?.code ? ` [${data.code}]` : "";
  const error = new Error(`HTTP ${response.status}${code} — ${rawMsg}`);
  error.status = response.status;
  error.code = data?.code || null;
  error.data = data;
  return error;
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    throw await parseResponseError(response);
  }
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return { detail: text };
  }
}

export const api = {
  register: (body) =>
    request("/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body) => request("/auth/login", { method: "POST", body: JSON.stringify(body) }),
  refresh: (refresh_token) =>
    request("/auth/refresh", {
      method: "POST",
      body: JSON.stringify({ refresh_token }),
    }),
  me: () => request("/auth/me"),
  getProfile: () => request("/me/profile"),
  updateProfile: (body) =>
    request("/me/profile", { method: "PUT", body: JSON.stringify(body) }),
  deleteAccount: () => request("/me", { method: "DELETE" }),
  countries: () => request("/countries"),
  listIncomes: () => request("/incomes"),
  createIncome: (body) => request("/incomes", { method: "POST", body: JSON.stringify(body) }),
  deleteIncome: (id) => request(`/incomes/${id}`, { method: "DELETE" }),
  listExpenses: (params = "") => request(`/expenses${params ? `?${params}` : ""}`),
  createExpense: (body) => request("/expenses", { method: "POST", body: JSON.stringify(body) }),
  deleteExpense: (id) => request(`/expenses/${id}`, { method: "DELETE" }),
  listDebts: () => request("/debts"),
  createDebt: (body) => request("/debts", { method: "POST", body: JSON.stringify(body) }),
  deleteDebt: (id) => request(`/debts/${id}`, { method: "DELETE" }),
  listAssets: () => request("/assets"),
  createAsset: (body) => request("/assets", { method: "POST", body: JSON.stringify(body) }),
  deleteAsset: (id) => request(`/assets/${id}`, { method: "DELETE" }),
  calculateZakat: (body = {}) =>
    request("/zakat/calculate", { method: "POST", body: JSON.stringify(body) }),
  zakatHistory: () => request("/zakat/history"),
  downloadZakatPdf: async (calcId) => {
    const response = await fetch(`${API_BASE}/zakat/history/${calcId}/pdf`, {
      headers: authHeaders(),
    });
    if (!response.ok) throw new Error("Export PDF impossible.");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `zakati-${calcId}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
  dashboardSummary: () => request("/zakat/dashboard/summary"),
  listAsnaf: () => request("/asnaf"),
  recommendAsnaf: (body) =>
    request("/asnaf/recommend", { method: "POST", body: JSON.stringify(body) }),
  saveAsnafAllocations: (body) =>
    request("/asnaf/allocations", { method: "POST", body: JSON.stringify(body) }),
  getAsnafAllocations: (calculId) => request(`/asnaf/allocations/${calculId}`),
  askAssistant: (question) =>
    request("/assistant/ask", { method: "POST", body: JSON.stringify({ question }) }),
  assistantSources: () => request("/assistant/sources"),
  adminUsers: () => request("/admin/users"),
  adminToggleUser: (id, is_active) =>
    request(`/admin/users/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active }),
    }),
  adminCreateInstitution: (body) =>
    request("/admin/institutions", { method: "POST", body: JSON.stringify(body) }),
  adminRules: () => request("/admin/rules"),
  adminDashboard: (params = "") => request(`/admin/dashboard${params ? `?${params}` : ""}`),
  adminExportCsv: async (params = "") => {
    const response = await fetch(
      `${API_BASE}/admin/dashboard/export.csv${params ? `?${params}` : ""}`,
      { headers: authHeaders() }
    );
    if (!response.ok) throw new Error("Export CSV impossible.");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "zakati-admin-kpi.csv";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
  adminAnomalies: () => request("/admin/anomalies"),
  adminReviewAnomaly: (id, statut) =>
    request(`/admin/anomalies/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ statut }),
    }),
  institutionSummary: () => request("/institution/summary"),
  institutionAddReceipt: (body) =>
    request("/institution/receipts", { method: "POST", body: JSON.stringify(body) }),
  listPartnerInstitutions: () => request("/partner/institutions"),
  shareWithPartner: (body) =>
    request("/partner/shares", { method: "POST", body: JSON.stringify(body) }),
  listPartnerShares: () => request("/partner/shares"),
  revokePartnerShare: (shareId) =>
    request(`/partner/shares/${shareId}/revoke`, { method: "POST" }),
  listPartnerApiKeys: () => request("/partner/api-keys"),
  createPartnerApiKey: (label) =>
    request("/partner/api-keys", { method: "POST", body: JSON.stringify({ label }) }),
  revokePartnerApiKey: (keyId) =>
    request(`/partner/api-keys/${keyId}`, { method: "DELETE" }),
  listDocuments: () => request("/documents"),
  uploadDocument: async (file) => {
    const fd = new FormData();
    fd.append("file", file);
    const response = await fetch(`${API_BASE}/documents/upload`, {
      method: "POST",
      headers: authHeaders(),
      body: fd,
    });
    if (!response.ok) throw await parseResponseError(response);
    return response.json();
  },
  fetchDocumentPreview: async (docId) => {
    const response = await fetch(`${API_BASE}/documents/${docId}/preview`, {
      headers: authHeaders(),
    });
    if (!response.ok) throw await parseResponseError(response);
    return response.blob();
  },
  extractDocument: (docId) =>
    request(`/documents/${docId}/extract`, { method: "POST" }),
  validateDocumentImport: (docId, body) =>
    request(`/documents/${docId}/validate`, { method: "POST", body: JSON.stringify(body) }),
  deleteDocument: (docId) =>
    request(`/documents/${docId}`, { method: "DELETE" }),
  notificationPreferences: () => request("/notifications/preferences"),
  updateNotificationPreferences: (preferences) =>
    request("/notifications/preferences", {
      method: "PUT",
      body: JSON.stringify({ preferences }),
    }),
  consentChannel: (channel, body) =>
    request(`/notifications/consent/${channel}`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  revokeChannel: (channel) =>
    request(`/notifications/revoke/${channel}`, { method: "POST" }),
  createTelegramLinkCode: () =>
    request("/notifications/telegram/link-code", { method: "POST" }),
  runRemindersOnce: (lang = "fr") =>
    request("/notifications/run-once", {
      method: "POST",
      body: JSON.stringify({ lang }),
    }),
  notificationOutbox: () => request("/notifications/outbox"),
  bankingConnections: () => request("/banking/connections"),
  linkBankConnection: (body) =>
    request("/banking/connections/link", { method: "POST", body: JSON.stringify(body) }),
  reconnectBankConnection: (id) =>
    request(`/banking/connections/${id}/reconnect`, { method: "POST" }),
  syncBankConnection: (id) =>
    request(`/banking/connections/${id}/sync`, { method: "POST" }),
  revokeBankConnection: (id) =>
    request(`/banking/connections/${id}`, { method: "DELETE" }),
  bankingAccounts: () => request("/banking/accounts"),
  importAccountToZakat: (accountId, body = undefined) =>
    request(`/banking/accounts/${accountId}/import-to-zakat`, {
      method: "POST",
      ...(body ? { body: JSON.stringify(body) } : {}),
    }),
  bankingTransactions: (params = "") =>
    request(`/banking/transactions${params ? `?${params}` : ""}`),
  updateBankTransaction: (id, body) =>
    request(`/banking/transactions/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  importBankCsv: async (file) => {
    const fd = new FormData();
    fd.append("file", file);
    const response = await fetch(`${API_BASE}/banking/statements/import-csv`, {
      method: "POST",
      headers: authHeaders(),
      body: fd,
    });
    if (!response.ok) throw await parseResponseError(response);
    return response.json();
  },
  oauthConsentDecision: (body) =>
    request("/oauth/authorize/consent", { method: "POST", body: JSON.stringify(body) }),
  listMcpGrants: () => request("/oauth/grants"),
  revokeMcpGrant: (grantId) =>
    request(`/oauth/grants/${grantId}`, { method: "DELETE" }),
  mcpChannelStatus: () => request("/notifications/mcp"),
  saveMcpPreconsent: (body) =>
    request("/notifications/mcp/consent", { method: "POST", body: JSON.stringify(body) }),
  updateMcpGrantReminderTypes: (grantId, allowed_reminder_types) =>
    request(`/notifications/mcp/grants/${grantId}/reminder-types`, {
      method: "PUT",
      body: JSON.stringify({ allowed_reminder_types }),
    }),
  revokeMcpChannel: () => request("/notifications/mcp/revoke", { method: "POST" }),
};

export function saveTokens(tokens) {
  localStorage.setItem("zakati_access_token", tokens.access_token);
  localStorage.setItem("zakati_refresh_token", tokens.refresh_token);
  localStorage.setItem("zakati_user_email", tokens.email);
  localStorage.setItem("zakati_user_role", tokens.role);
}

export function clearTokens() {
  localStorage.removeItem("zakati_access_token");
  localStorage.removeItem("zakati_refresh_token");
  localStorage.removeItem("zakati_user_email");
  localStorage.removeItem("zakati_user_role");
}

export function isAuthenticated() {
  return Boolean(localStorage.getItem("zakati_access_token"));
}
