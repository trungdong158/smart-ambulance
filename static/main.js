const $ = (id) => document.getElementById(id);
let state = null,
  chosen = null,
  caseId = null,
  map = null,
  adminMap = null,
  marker = null,
  adminLayer = null,
  activeMode = "citizen",
  staffPassword = null,
  staffUnlocked = { dispatcher: false, driver: false };
const labels = {
  pending: "Chờ tiếp nhận",
  assigned: "Đã phân công",
  accepted: "Tài xế đã nhận",
  en_route: "Đang đến vị trí",
  arrived: "Đã đến nơi",
  transporting: "Đang vận chuyển",
  completed: "Hoàn tất",
  cancelled: "Đã hủy",
};
async function api(url, opts = {}) {
  let r;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    r = await fetch(url, {
      ...opts,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(opts.headers || {}),
      },
    });
  } catch (e) {
    if (e?.name === "AbortError")
      throw Error("Máy chủ phản hồi quá lâu. Hãy thử lại.");
    throw Error("Không thể kết nối máy chủ. Hãy kiểm tra máy chủ đang chạy.");
  } finally {
    clearTimeout(timeout);
  }
  let d;
  try {
    d = await r.json();
  } catch {
    d = null;
  }
  if (!r.ok) {
    if (typeof d?.detail === "string") throw Error(d.detail);
    if (Array.isArray(d?.detail))
      throw Error(
        d.detail
          .map((item) => item.msg || item.message)
          .filter(Boolean)
          .join("; ") || "Dữ liệu gửi lên không hợp lệ.",
      );
    throw Error("Máy chủ không trả về phản hồi hợp lệ.");
  }
  if (!d) throw Error("Máy chủ không trả về dữ liệu hợp lệ.");
  return d;
}
function post(url, data, role = null, ambulanceId = null) {
  const headers = role
    ? {
        "X-Staff-Role": role,
        "X-Staff-Password": staffPassword || "",
        ...(ambulanceId ? { "X-Ambulance-Id": ambulanceId } : {}),
      }
    : {};
  return api(url, {
    method: "POST",
    headers,
    body: JSON.stringify(data),
  });
}
function initMap() {
  if (!window.L) {
    $("map").innerHTML =
      '<div class="callout">Không tải được thư viện bản đồ. Bạn vẫn có thể nhập tọa độ GPS khi kết nối lại Internet.</div>';
    return;
  }
  map = L.map("map").setView([10.7769, 106.7009], 13);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "© OpenStreetMap",
  }).addTo(map);
  map.on("click", (e) => setPoint(e.latlng.lat, e.latlng.lng));
}
function setPoint(lat, lon) {
  chosen = { lat, lon };
  if (marker) marker.remove();
  if (map) marker = L.marker([lat, lon]).addTo(map);
  $("locTitle").textContent = "Đã chọn vị trí";
  $("locText").textContent = lat.toFixed(5) + ", " + lon.toFixed(5);
}
function getLocation() {
  if (!navigator.geolocation) {
    alert("Trình duyệt không hỗ trợ định vị. Hãy chọn vị trí trên bản đồ.");
    return;
  }
  $("locTitle").textContent = "Đang lấy vị trí...";
  navigator.geolocation.getCurrentPosition(
    (p) => {
      setPoint(p.coords.latitude, p.coords.longitude);
      if (map) map.setView([p.coords.latitude, p.coords.longitude], 16);
    },
    () => {
      $("locTitle").textContent = "Không lấy được GPS";
      $("locText").textContent = "Hãy chọn vị trí trực tiếp trên bản đồ.";
    },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 10000 },
  );
}
async function submitCase() {
  const desc = $("description").value.trim();
  const submitResult = $("submitResult");
  submitResult.className = "";
  submitResult.innerHTML = "";
  if (desc.length < 3) {
    submitResult.className = "inline-error";
    submitResult.textContent =
      "Vui lòng mô tả tình trạng cần hỗ trợ (ít nhất 3 ký tự).";
    return;
  }
  if (!chosen) {
    submitResult.className = "inline-error";
    submitResult.textContent =
      "Hãy lấy GPS hoặc chạm vào bản đồ để chọn vị trí.";
    return;
  }
  if (
    !confirm(
      "Tạo yêu cầu trên bản demo? Việc này KHÔNG gọi 115 và KHÔNG gửi xe cứu thương thật.",
    )
  )
    return;
  $("sendBtn").disabled = true;
  try {
    const c = await post("/api/cases", { ...chosen, description: desc });
    caseId = c.id;
    $("trackBox").classList.remove("hidden");
    $("trackBox").innerHTML =
      `<h3>Đã tạo yêu cầu #${c.id}</h3><p>Yêu cầu đã được lưu trên bản demo ở trạng thái <b>Chờ tiếp nhận</b>.</p><p class="fine">Mã yêu cầu: SA-${String(c.id).padStart(6, "0")}</p><button class="secondary" onclick="loadTrack(${c.id})">Cập nhật trạng thái</button>`;
    $("description").value = "";
    await refresh();
  } catch (e) {
    submitResult.className = "inline-error";
    submitResult.textContent = e.message;
  } finally {
    $("sendBtn").disabled = false;
  }
}
async function loadTrack(id) {
  try {
    const c = await api("/api/cases/" + id);
    $("trackBox").innerHTML =
      `<h3>Yêu cầu #${c.id}</h3><b>${labels[c.stage] || c.stage}</b><p>${escapeHtml(c.description)}</p><p class="fine">Phân loại dự kiến: ${escapeHtml(c.type)} · mức ${c.severity}/3 · độ tin cậy ${(c.nlu_confidence * 100).toFixed(0)}%</p><p class="fine">Tạo lúc: ${new Date(c.created_at * 1000).toLocaleString("vi-VN")}</p>`;
  } catch (e) {
    alert(e.message);
  }
}
async function loginStaff(event, role, mode) {
  event.preventDefault();
  const passwordId = mode === "admin" ? "adminPassword" : "driverPassword";
  const loginId = mode === "admin" ? "adminLogin" : "driverLogin";
  const workspaceId =
    mode === "admin" ? "adminWorkspace" : "driverWorkspace";
  const password = $(passwordId).value;
  if (!password) {
    alert("Vui lòng nhập mật khẩu.");
    return;
  }
  try {
    await api("/api/staff/login", {
      method: "POST",
      body: JSON.stringify({ role, password }),
    });
    staffPassword = password;
    staffUnlocked[role] = true;
    $(loginId).classList.add("hidden");
    $(workspaceId).classList.remove("hidden");
    if (mode === "admin") {
      showMode("admin");
    } else {
      showMode("driver");
    }
  } catch (e) {
    alert(e.message);
  }
}
async function showMode(m) {
  if (m === "citizen") {
    staffPassword = null;
    activeMode = "citizen";
  } else {
    activeMode = m;
  }
  ["citizen", "admin", "driver"].forEach((x) =>
    $(x).classList.toggle("hidden", x !== m),
  );
  ["citizenTab", "adminTab", "driverTab"].forEach((x, i) =>
    $(x).classList.toggle("active", ["citizen", "admin", "driver"][i] === m),
  );
  if (m === "admin") {
    if (!staffUnlocked.dispatcher) return;
    if (!window.L) {
      $("adminMap").textContent = "Không tải được thư viện bản đồ.";
      renderAdmin();
      return;
    }
    if (!adminMap) {
      adminMap = L.map("adminMap").setView(
        state?.center || [10.7769, 106.7009],
        13,
      );
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap",
      }).addTo(adminMap);
      adminLayer = L.layerGroup().addTo(adminMap);
    }
    setTimeout(() => adminMap.invalidateSize(), 80);
    renderAdmin();
  }
  if (m === "driver") {
    if (!staffUnlocked.driver) return;
    renderDriver();
  }
}
function renderAdmin() {
  if (!state) return;
  if (adminLayer) adminLayer.clearLayers();
  if (adminLayer) {
    state.hosps.forEach((h) =>
      L.marker([h.lat, h.lon])
        .bindPopup(h.name + " (mẫu)")
        .addTo(adminLayer),
    );
    state.cases.forEach((c) => {
      L.circleMarker([c.lat, c.lon], { radius: 8, color: "#c9232b" })
        .bindPopup("Yêu cầu #" + c.id)
        .addTo(adminLayer);
      if (c.route_to_patient?.length > 1)
        L.polyline(c.route_to_patient, {
          color: "#1769e0",
          weight: 4,
        }).addTo(adminLayer);
      if (c.route_to_hospital?.length > 1)
        L.polyline(c.route_to_hospital, {
          color: "#16a36a",
          weight: 4,
          dashArray: "7 6",
        }).addTo(adminLayer);
    });
  }
  $("caseList").innerHTML =
    state.cases
      .map(
        (c) =>
          `<article class="casecard"><div class="casehead"><b>Yêu cầu #${c.id}</b><span class="status">${labels[c.stage] || c.stage}</span></div><p>${escapeHtml(c.description)}</p><small class="muted">Phân loại: ${escapeHtml(c.type)} · mức ${c.severity}/3</small><br><small class="muted">${c.lat.toFixed(4)}, ${c.lon.toFixed(4)}</small>${
            c.stage === "pending"
              ? `<div class="caseactions"><select class="field" id="amb-${c.id}">${state.ambs
                  .filter((a) => a.status === "free")
                  .map(
                    (a) =>
                      `<option value="${a.id}">${a.id} · ${a.home}</option>`,
                  )
                  .join(
                    "",
                  )}</select><select class="field" id="hosp-${c.id}">${state.hosps.map((h) => `<option value="${h.id}">${h.name}</option>`                  ).join("")}</select><button class="primary" onclick="assignCase(${c.id})">Phân công (demo)</button><button class="secondary" onclick="smartAssignCase(${c.id})">Tự động đề xuất</button></div>`
              : ""
          }<small class="muted">${c.ambulance_id ? "Xe " + c.ambulance_id + " · ETA mô phỏng " + c.eta + " phút" : ""}</small></article>`,
      )
      .join("") || '<p class="muted">Chưa có yêu cầu nào.</p>';
}
async function assignCase(id) {
  const a = $("amb-" + id)?.value,
    h = $("hosp-" + id)?.value;
  if (!a) {
    alert("Không có xe demo đang rảnh.");
    return;
  }
  try {
    await post(
      `/api/cases/${id}/dispatch`,
      { ambulance_id: a, hospital_id: Number(h) },
      "dispatcher",
    );
    await refresh();
  } catch (e) {
    alert(e.message);
  }
}
async function smartAssignCase(id) {
  try {
    await post(
      `/api/cases/${id}/dispatch`,
      { ambulance_id: null, hospital_id: null },
      "dispatcher",
    );
    await refresh();
  } catch (e) {
    alert(e.message);
  }
}
function renderDriver() {
  if (!state) return;
  const id = $("driverSelect").value;
  const a = state.ambs.find((x) => x.id === id);
  const c = state.cases.find((x) => x.id === a?.case);
  if (!a) {
    $("driverInfo").textContent = "Không có xe";
    return;
  }
  let actions = "";
  if (c) {
    if (c.stage === "assigned")
      actions = `<button class="primary" onclick="changeStatus(${c.id},'accepted')">Xác nhận nhận nhiệm vụ</button>`;
    if (c.stage === "accepted")
      actions = `<button class="primary" onclick="changeStatus(${c.id},'en_route')">Bắt đầu di chuyển</button>`;
    if (c.stage === "en_route")
      actions = `<button class="primary" onclick="changeStatus(${c.id},'arrived')">Đã đến vị trí</button>`;
    if (c.stage === "arrived")
      actions = `<button class="primary" onclick="changeStatus(${c.id},'transporting')">Bắt đầu vận chuyển</button>`;
    if (c.stage === "transporting")
      actions = `<button class="primary" onclick="changeStatus(${c.id},'completed')">Hoàn tất nhiệm vụ</button>`;
    $("driverInfo").innerHTML =
      `<b>${a.id}</b> · ${a.home}<p>Yêu cầu #${c.id}: ${labels[c.stage]}</p><p>${escapeHtml(c.description)}</p>${actions}`;
  } else
    $("driverInfo").innerHTML =
      `<b>${a.id}</b> · ${a.home}<p class="muted">Xe đang rảnh trong dữ liệu trình diễn.</p>`;
}
async function changeStatus(id, stage) {
  try {
    const c = state.cases.find((x) => x.id === id);
    await post(
      `/api/cases/${id}/status`,
      { stage },
      "driver",
      c?.ambulance_id,
    );
    await refresh();
  } catch (e) {
    alert(e.message);
  }
}
function escapeHtml(s) {
  return String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[c],
  );
}
async function refresh() {
  try {
    state = await api("/api/state");
    const sel = $("driverSelect"),
      old = sel.value;
    sel.innerHTML = state.ambs
      .map((a) => `<option value="${a.id}">${a.id} · ${a.home}</option>`)
      .join("");
    if (state.ambs.some((a) => a.id === old)) sel.value = old;
    if (activeMode === "admin") renderAdmin();
    if (activeMode === "driver") renderDriver();
  } catch (e) {
    console.warn(e);
  }
}
async function boot() {
  initMap();
  await refresh();
  const proto = location.protocol === "https:" ? "wss" : "ws";
  let ws;
  function connect() {
    ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.onmessage = () => refresh();
    ws.onclose = () => setTimeout(connect, 2500);
    ws.onerror = () => ws.close();
  }
  connect();
}
boot();
