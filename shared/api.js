/**
 * Stars & Pines V2 — Shared API Client
 * Single fetch wrapper used by all three apps.
 *
 * API_BASE resolution order:
 *   1. window.__API_URL__ (set by server template or inline script)
 *   2. VITE_API_URL (for future Vite builds)
 *   3. same-origin API (works for localhost and LAN devices)
 */

const API_BASE =
  (typeof window !== 'undefined' && window.__API_URL__) ||
  (typeof window !== 'undefined' && window.location.protocol !== 'file:' ? window.location.origin : "http://localhost:8000");

let staffSession = null;
try { staffSession = JSON.parse(localStorage.getItem("sp_staff_session") || "null"); } catch (_) {}
let staffLoginPromise = null;

function isStaffProtected(method, path) {
  if (!path.startsWith("/api/")) return false;
  if (path === "/api/staff/login") return false;
  if (path === "/api/portal/validate" || path.startsWith("/api/portal/")) return false;
  if (path === "/api/orders" && method === "POST") return false;
  if (path.startsWith("/api/cafe/orders/") && method === "GET") return false;
  if (method === "GET" && ["/api/menu", "/api/menu/available", "/api/places", "/api/perool/categories", "/api/perool/products", "/api/staff/contacts"].includes(path.split("?")[0])) return false;
  return true;
}

function ensureStaffSession() {
  if (staffSession && staffSession.access_token) return Promise.resolve(staffSession);
  if (staffLoginPromise) return staffLoginPromise;
  if (typeof document === "undefined") return Promise.reject(new Error("Staff sign-in required"));
  staffLoginPromise = new Promise((resolve, reject) => {
    let modal = document.getElementById("sp-staff-login");
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "sp-staff-login";
      modal.innerHTML = `<div class="sp-auth-card" role="dialog" aria-modal="true" aria-labelledby="sp-auth-title">
        <div class="sp-auth-mark">✦</div><h2 id="sp-auth-title">Staff sign in</h2>
        <p>Use your staff ID and PIN to access operations.</p>
        <form><label>Staff ID<input name="staff_id" autocomplete="username" required></label>
        <label>PIN<input name="pin" type="password" inputmode="numeric" autocomplete="current-password" required></label>
        <div class="sp-auth-error" aria-live="polite"></div><button type="submit">Continue</button></form>
      </div>`;
      const style = document.createElement("style");
      style.textContent = `#sp-staff-login{position:fixed;inset:0;z-index:10000;background:rgba(19,26,18,.76);display:grid;place-items:center;padding:20px;font-family:system-ui,sans-serif}#sp-staff-login .sp-auth-card{width:min(100%,380px);padding:28px;background:#f6f1ea;color:#1a1714;border-radius:16px;box-shadow:0 24px 70px #0005}#sp-staff-login .sp-auth-mark{color:#4a6741;font-size:25px}#sp-staff-login h2{font-family:Georgia,serif;color:#1f2f1d;margin:4px 0 8px}#sp-staff-login p{color:#756b5b;margin:0 0 20px;font-size:14px}#sp-staff-login label{display:block;margin:12px 0 5px;font-size:12px;color:#5e594e}#sp-staff-login input{width:100%;padding:12px;border:1px solid #d7cdbd;border-radius:8px;background:#fff;color:#1a1714;font:inherit;margin-top:5px}#sp-staff-login button{width:100%;padding:12px;border:0;border-radius:8px;background:#1f2f1d;color:#f6f1ea;font:600 14px system-ui;margin-top:14px;cursor:pointer}#sp-staff-login .sp-auth-error{color:#a03e37;font-size:13px;min-height:18px;margin-top:8px}`;
      document.head.appendChild(style);
      document.body.appendChild(modal);
    }
    modal.style.display = "grid";
    const form = modal.querySelector("form");
    const error = modal.querySelector(".sp-auth-error");
    const submit = form.querySelector("button");
    form.onsubmit = async event => {
      event.preventDefault(); error.textContent = ""; submit.disabled = true; submit.textContent = "Signing in…";
      try {
        const data = new FormData(form);
        const response = await API.request("POST", "/api/staff/login", {staff_id: String(data.get("staff_id")).trim(), pin: String(data.get("pin"))});
        staffSession = response; localStorage.setItem("sp_staff_session", JSON.stringify(response));
        modal.style.display = "none"; resolve(response);
      } catch (e) { error.textContent = e.message || "Sign in failed"; }
      finally { submit.disabled = false; submit.textContent = "Continue"; }
    };
    form.querySelector('[name="staff_id"]').focus();
  }).finally(() => { staffLoginPromise = null; });
  return staffLoginPromise;
}

const API = {
  BASE: API_BASE,

  async request(method, path, body = null) {
    const protectedRequest = isStaffProtected(method, path);
    if (protectedRequest && (!staffSession || !staffSession.access_token)) await ensureStaffSession();
    const opts = {
      method,
      headers: { "Content-Type": "application/json" },
    };
    if (staffSession && staffSession.access_token) opts.headers.Authorization = `Bearer ${staffSession.access_token}`;
    if (body) opts.body = JSON.stringify(body);

    const url = `${this.BASE}${path}`;
    const res = await fetch(url, opts);
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      if (res.status === 401 && protectedRequest && staffSession) {
        staffSession = null; localStorage.removeItem("sp_staff_session");
        await ensureStaffSession();
        return this.request(method, path, body);
      }
      const error = new Error(err.detail || `${res.status} ${res.statusText}`);
      error.status = res.status;
      throw error;
    }
    return res.json();
  },

  get(path) { return this.request("GET", path); },
  post(path, body) { return this.request("POST", path, body); },

  // ─── Staff Auth ───
  staffLogin(staffId, pin) {
    return this.post("/api/staff/login", { staff_id: staffId, pin });
  },
  staffLogout() { staffSession = null; localStorage.removeItem("sp_staff_session"); window.location.reload(); },
  get staff() { return staffSession && staffSession.staff ? staffSession.staff : null; },
  listStaff() { return this.get("/api/staff/list"); },

  // ─── Guest Entry ───
  checkin(data) {
    return this.post("/api/checkin", data);
  },
  checkout(stayId, staffName) {
    return this.post("/api/checkout", { stay_id: stayId, staff_name: staffName });
  },
  searchGuests(q) { return this.get(`/api/guests/search?q=${encodeURIComponent(q)}`); },
  getGuest(id) { return this.get(`/api/guests/${id}`); },

  // ─── Rooms & Beds ───
  getRooms() { return this.get("/api/rooms"); },
  getAvailableRooms() { return this.get("/api/rooms/available"); },
  getRoomBeds(roomId) { return this.get(`/api/rooms/${roomId}/beds`); },
  getAvailableBeds() { return this.get("/api/beds/available"); },

  // ─── Guest Portal ───
  validateToken(token) { return this.get(`/api/portal/validate?token=${encodeURIComponent(token)}`); },
  getPortalBill(token) { return this.get(`/api/portal/${encodeURIComponent(token)}/bill`); },
  getPortalOrders(token) { return this.get(`/api/portal/${encodeURIComponent(token)}/orders`); },

  // ─── Menu ───
  getMenu() { return this.get("/api/menu"); },
  getAvailableMenu() { return this.get("/api/menu/available"); },
  toggleMenuItem(itemId, isAvailable) {
    return this.post(`/api/menu/${encodeURIComponent(itemId)}/toggle?is_available=${isAvailable ? "true" : "false"}`, null);
  },

  // ─── Orders ───
  createOrder(data) { return this.post("/api/orders", data); },
  updateOrderStatus(orderId, status, staffName) {
    return this.post(`/api/orders/${orderId}/status`, { status, staff_name: staffName });
  },

  // ─── Kitchen ───
  getKitchenQueue() { return this.get("/api/kitchen/queue"); },
  getKitchenStats() { return this.get("/api/kitchen/stats"); },

  // ─── Dashboard ───
  getDashboard() { return this.get("/api/dashboard"); },
  getOccupancy() { return this.get("/api/dashboard/occupancy"); },
  getArrivals() { return this.get("/api/dashboard/arrivals"); },
  getDepartures() { return this.get("/api/dashboard/departures"); },
  getRevenue() { return this.get("/api/dashboard/revenue"); },

  // ─── Billing ───
  getBill(stayId) { return this.get(`/api/bill/${stayId}`); },
  recordPayment(data) { return this.post("/api/payment", data); },

  // ─── Cleaning ───
  createCleaning(data) { return this.post("/api/cleaning", data); },
  createPortalCleaning(token, notes) { return this.post(`/api/portal/${encodeURIComponent(token)}/cleaning`, {notes}); },
  getPendingCleaning() { return this.get("/api/cleaning/pending"); },
  getCleaningByStay(stayId) { return this.get(`/api/cleaning/stay/${stayId}`); },
  updateCleaningStatus(id, status) {
    return this.post(`/api/cleaning/${id}/status`, { status });
  },

  // ─── Inventory ───
  getInventory() { return this.get("/api/inventory"); },
  restockItem(data) { return this.post("/api/inventory/restock", data); },
  consumeItem(data) { return this.post("/api/inventory/consume", data); },

  // ─── Grievances ───
  createGrievance(data) { return this.post("/api/grievances", data); },
  createPortalGrievance(token, data) { return this.post(`/api/portal/${encodeURIComponent(token)}/grievances`, data); },
  getGrievances(stayId) { return this.get(`/api/grievances?stay_id=${encodeURIComponent(stayId)}`); },
  getOpenGrievances() { return this.get("/api/grievances?status=open"); },
  getPortalGrievances(token) { return this.get(`/api/portal/${encodeURIComponent(token)}/grievances`); },
  updateGrievanceStatus(id, status, staffName) {
    return this.post(`/api/grievances/${id}/status?status=${encodeURIComponent(status)}&staff_name=${encodeURIComponent(staffName || '')}`, {});
  },

  // ─── Notifications ───
  getNotifications(stayId) { return this.get(`/api/notifications?stay_id=${encodeURIComponent(stayId)}`); },
  markNotificationRead(id) { return this.post(`/api/notifications/${id}/read`, {}); },
  markAllNotificationsRead(stayId) { return this.post(`/api/notifications/read-all?stay_id=${encodeURIComponent(stayId)}`, {}); },

  // ─── Service Requests (Experiences + Concierge) ───
  createServiceRequest(data) { return this.post("/api/service-requests", data); },
  createPortalServiceRequest(token, data) { return this.post(`/api/portal/${encodeURIComponent(token)}/service-requests`, data); },
  getServiceRequests(stayId, type) {
    const url = type
      ? `/api/service-requests?stay_id=${encodeURIComponent(stayId)}&request_type=${encodeURIComponent(type)}`
      : `/api/service-requests?stay_id=${encodeURIComponent(stayId)}`;
    return this.get(url);
  },
  getOpenServiceRequests() { return this.get("/api/service-requests?status=requested"); },
  getPortalServiceRequests(token, type) {
    const suffix = type ? `?request_type=${encodeURIComponent(type)}` : "";
    return this.get(`/api/portal/${encodeURIComponent(token)}/service-requests${suffix}`);
  },
  updateServiceRequestStatus(id, status) {
    return this.post(`/api/service-requests/${id}/status?status=${encodeURIComponent(status)}`, {});
  },

  // ─── Portal Payment ───
  portalPayment(token, data) { return this.post(`/api/portal/${encodeURIComponent(token)}/payment`, data); },
  getCafeOrder(id) { return this.get(`/api/cafe/orders/${encodeURIComponent(id)}`); },

  // ─── Places Guide ───
  getPlaces() { return this.get("/api/places"); },

  // ─── Perool Store ───
  getPeroolCategories() { return this.get("/api/perool/categories"); },
  getPeroolProducts(categoryId) { return this.get(`/api/perool/products?category_id=${encodeURIComponent(categoryId || '')}`); },

  // ─── Staff Contacts ───
  getStaffContacts() { return this.get("/api/staff/contacts"); },
};
