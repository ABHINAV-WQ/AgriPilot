const STATE = {
  page: "dashboard",
  lang: localStorage.getItem("agripilot_lang") || "en",
  tr: {},
  languages: [],
  farmers: [],
  lands: [],
  soilTests: [],
  crops: [],
  activeFarmerId: localStorage.getItem("agripilot_farmer") || "",
  activeLandId: "",
  activeSoilTestId: null,
  account: null,
  weatherLocation: null,
  deferredInstall: null,
  chat: [
    { role: "bot", text: "Hello! I am Agripilot's record-grounded assistant. Ask about dashboard summary, soil test, weather, fertilizer plan, crop, or disease risk." },
  ],
};

const NAV_ITEMS = [
  { id: "dashboard", icon: "🏠", key: "nav_dashboard", fallback: "Dashboard" },
  { id: "farmers", icon: "👨‍🌾", key: "nav_farmer", fallback: "Farmers & Land" },
  { id: "soil", icon: "🧪", key: "nav_soil_test", fallback: "Soil & OCR" },
  { id: "suitability", icon: "🗺️", key: null, fallback: "Suitability" },
  { id: "crops", icon: "🤖", key: "nav_crop_rec", fallback: "Crop ML" },
  { id: "fertilizer", icon: "🧺", key: "nav_fertilizer", fallback: "Fertilizer" },
  { id: "weather", icon: "🌤️", key: "nav_weather", fallback: "Weather" },
  { id: "disease", icon: "🍃", key: "nav_disease_cnn", fallback: "Disease Scan" },
  { id: "guide", icon: "🌾", key: "nav_cultivation", fallback: "Guide" },
  { id: "history", icon: "📚", key: null, fallback: "History & Reports" },
  { id: "assistant", icon: "💬", key: "nav_ai_assistant", fallback: "AI Assistant" },
  { id: "account", icon: "🔐", key: null, fallback: "Account" },
];

const t = (k, fallback) => STATE.tr[k] || fallback || k;
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(url, opts = {}) {
  let res;
  try {
    res = await fetch(url, { credentials: "same-origin", ...opts });
  } catch {
    throw new Error("Cannot reach the AgriPilot server. Check your connection and try again.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const error = new Error(data.detail || `Request failed (${res.status})`);
    error.status = res.status;
    if (res.status === 401 && STATE.account) window.location.reload();
    throw error;
  }
  return data;
}

function showToast(message, kind = "danger") {
  const toast = document.getElementById("app-toast");
  if (!toast) return;
  toast.className = `app-toast banner-${kind}`;
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(showToast.timeout);
  showToast.timeout = setTimeout(() => { toast.hidden = true; }, 6000);
}

function showAuthMessage(target, message, kind = "danger") {
  const el = document.getElementById(target);
  if (el) el.innerHTML = `<div class="banner banner-${kind}">${esc(message)}</div>`;
}

async function showAuthScreen(message = "") {
  document.getElementById("app-shell").hidden = true;
  document.getElementById("mobile-nav").hidden = true;
  const screen = document.getElementById("auth-screen");
  screen.hidden = false;

  let status;
  try {
    status = await api("/api/auth/status");
  } catch (error) {
    screen.innerHTML = `
      <div class="auth-card">
        <h1>Agripilot</h1>
        <div class="banner banner-danger">${esc(error.message)}</div>
        <button class="btn btn-primary" onclick="window.location.reload()">Try again</button>
      </div>
    `;
    return;
  }

  const registrationReady = !status.production || status.registration_key_configured;
  const deliveryReady = status.email_configured || status.sms_configured;
  screen.innerHTML = `
    <div class="auth-card">
      <h1>🌱 Agripilot</h1>
      <p class="page-sub">Sign in to your farm workspace.</p>
      ${message ? `<div class="banner banner-info">${esc(message)}</div>` : ""}
      ${status.demo_mode
        ? `<div class="banner banner-warn">
             <strong>Major-project demonstration mode.</strong>
             This preview uses sample data and is not an approved farming recommendation system.
             <div class="btn-row" style="margin-top:8px;">
               <button class="btn btn-primary" id="demo-login" type="button">Open mobile demo</button>
             </div>
           </div>`
        : ""}
      ${status.production
        ? `<div class="banner ${deliveryReady ? "banner-info" : "banner-danger"}">
             Production sign-in requires configured email or SMS OTP delivery.
             ${!deliveryReady ? "Contact the server owner to configure delivery." : ""}
           </div>`
        : `<div class="banner banner-warn">Development mode: OTP may be shown on this screen. Do not expose this server publicly.</div>`}
      <div class="grid grid-2">
        <form class="card" id="auth-register">
          <h2>Create workspace account</h2>
          <label class="field">Username<input name="username" required minlength="3" autocomplete="username" /></label>
          <label class="field">Full name<input name="full_name" required autocomplete="name" /></label>
          <label class="field">Email<input name="email" type="email" required autocomplete="email" /></label>
          <label class="field">Mobile<input name="mobile" type="tel" required autocomplete="tel" /></label>
          ${status.registration_key_required && status.registration_key_configured
            ? `<label class="field">Registration key<input name="registration_key" type="password" required autocomplete="off" /></label>`
            : ""}
          ${status.registration_key_required && !status.registration_key_configured
            ? `<div class="banner banner-danger">Registration is disabled until the server owner configures a registration key.</div>`
            : ""}
          <div class="btn-row"><button class="btn btn-primary" type="submit" ${!registrationReady || (status.production && !deliveryReady) ? "disabled" : ""}>Register and send OTP</button></div>
          <div id="auth-register-message" aria-live="polite"></div>
        </form>
        <form class="card" id="auth-login">
          <h2>Sign in with OTP</h2>
          <label class="field">Email or mobile<input id="auth-contact" required autocomplete="username" /></label>
          <div class="btn-row"><button class="btn btn-secondary" id="auth-send-otp" type="button" ${status.production && !deliveryReady ? "disabled" : ""}>Send OTP</button></div>
          <label class="field" style="margin-top:10px;">6-digit code<input id="auth-otp" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required autocomplete="one-time-code" /></label>
          <div class="btn-row"><button class="btn btn-primary" type="submit" ${status.production && !deliveryReady ? "disabled" : ""}>Verify and sign in</button></div>
          <div id="auth-login-message" aria-live="polite"></div>
        </form>
      </div>
    </div>
  `;

  if (status.demo_mode) {
    document.getElementById("demo-login").onclick = async () => {
      try {
        await api("/api/auth/demo-login", { method: "POST" });
        window.location.reload();
      } catch (error) {
        showAuthMessage("auth-register-message", error.message);
      }
    };
  }

  document.getElementById("auth-register").onsubmit = async (event) => {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    body.preferred_language = STATE.lang;
    try {
      await api("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      document.getElementById("auth-contact").value = body.email;
      const otp = await api("/api/auth/request-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ contact: body.email, purpose: "login" }),
      });
      const suffix = otp.dev_otp ? ` Development OTP: ${otp.dev_otp}` : "";
      showAuthMessage("auth-register-message", `${otp.message}${suffix}`, "ok");
    } catch (error) {
      showAuthMessage("auth-register-message", error.message);
    }
  };

  document.getElementById("auth-send-otp").onclick = async () => {
    const contact = document.getElementById("auth-contact").value.trim();
    try {
      const otp = await api("/api/auth/request-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ contact, purpose: "login" }),
      });
      const suffix = otp.dev_otp ? ` Development OTP: ${otp.dev_otp}` : "";
      showAuthMessage("auth-login-message", `${otp.message}${suffix}`, otp.dev_otp ? "warn" : "ok");
    } catch (error) {
      showAuthMessage("auth-login-message", error.message);
    }
  };

  document.getElementById("auth-login").onsubmit = async (event) => {
    event.preventDefault();
    try {
      await api("/api/auth/verify-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          contact: document.getElementById("auth-contact").value.trim(),
          purpose: "login",
          otp: document.getElementById("auth-otp").value.trim(),
        }),
      });
      window.location.reload();
    } catch (error) {
      showAuthMessage("auth-login-message", error.message);
    }
  };
}

window.addEventListener("unhandledrejection", (event) => {
  const error = event.reason;
  showToast(error instanceof Error ? error.message : "Something went wrong. Please try again.");
});

function renderNav() {
  const sb = document.getElementById("sidebar-nav");
  sb.innerHTML = NAV_ITEMS.map(
    (n) => `<button class="nav-btn ${STATE.page === n.id ? "active" : ""}" data-page="${n.id}"><span>${n.icon}</span><span>${esc(n.key ? t(n.key, n.fallback) : n.fallback)}</span></button>`
  ).join("");
  sb.querySelectorAll("button").forEach((b) => (b.onclick = () => go(b.dataset.page)));

  const mn = document.getElementById("mobile-nav");
  mn.innerHTML = NAV_ITEMS.map(
    (n) => `<button class="${STATE.page === n.id ? "active" : ""}" data-page="${n.id}" aria-label="${esc(n.fallback)}"><span class="ico">${n.icon}</span><span>${esc(n.fallback)}</span></button>`
  ).join("");
  mn.querySelectorAll("button").forEach((b) => (b.onclick = () => go(b.dataset.page)));
}

function renderFarmerSelect() {
  const sel = document.getElementById("active-farmer");
  if (!STATE.account) {
    sel.innerHTML = `<option value="">Public Guest</option>`;
    return;
  }
  if (!STATE.farmers.length) {
    sel.innerHTML = `<option value="">No farmer</option>`;
    return;
  }
  if (!STATE.farmers.some((f) => f.farmer_id === STATE.activeFarmerId)) {
    STATE.activeFarmerId = STATE.farmers[0].farmer_id;
  }
  sel.innerHTML = STATE.farmers
    .map((f) => `<option value="${esc(f.farmer_id)}" ${f.farmer_id === STATE.activeFarmerId ? "selected" : ""}>${esc(f.full_name)} (${esc(f.farmer_id)})</option>`)
    .join("");
  sel.onchange = async () => {
    STATE.activeFarmerId = sel.value;
    localStorage.setItem("agripilot_farmer", sel.value);
    await refreshContext();
    renderPage();
  };
}

async function refreshContext() {
  if (!STATE.account) {
    STATE.crops = await api("/api/crops");
    STATE.farmers = [];
    STATE.lands = [];
    STATE.soilTests = [];
    STATE.activeFarmerId = "";
    STATE.activeLandId = "";
    STATE.activeSoilTestId = null;
    renderFarmerSelect();
    return;
  }
  const [farmers, lands, soilTests, crops] = await Promise.all([
    api("/api/farmers"),
    api("/api/lands"),
    api("/api/soil-tests"),
    api("/api/crops"),
  ]);
  STATE.farmers = farmers;
  STATE.lands = lands;
  STATE.soilTests = soilTests;
  STATE.crops = crops;
  const fLands = lands.filter((l) => l.farmer_id === STATE.activeFarmerId);
  STATE.activeLandId = fLands[0]?.land_id || lands[0]?.land_id || "";
  const lTests = soilTests.filter((s) => s.land_id === STATE.activeLandId);
  STATE.activeSoilTestId = lTests[0]?.test_id || soilTests[0]?.test_id || null;
  renderFarmerSelect();
}

async function loadLanguage(lang) {
  STATE.lang = lang;
  localStorage.setItem("agripilot_lang", lang);
  STATE.tr = await api(`/api/translations/${lang}`);
  document.getElementById("brand-sub").textContent = t("app_subtitle", "Cross-Platform Farm App");
  document.getElementById("topbar-title").textContent = t("app_title", "Agripilot");
  renderNav();
  renderPage();
}

function go(page) {
  STATE.page = page;
  renderNav();
  renderPage();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function cropOptions(selected = "rice") {
  return STATE.crops.map((c) => `<option value="${esc(c.crop_key)}" ${c.crop_key === selected ? "selected" : ""}>${esc(c.name_en)}</option>`).join("");
}

function landOptions(selected = STATE.activeLandId, farmerId = null) {
  return STATE.lands
    .filter((l) => !farmerId || l.farmer_id === farmerId)
    .map((l) => `<option value="${esc(l.land_id)}" ${l.land_id === selected ? "selected" : ""}>${esc(l.land_id)} — ${esc(l.land_area)} ${esc(l.area_unit)}</option>`)
    .join("");
}

function soilTestOptions(landId) {
  return STATE.soilTests
    .filter((test) => test.land_id === landId)
    .map((test) => `<option value="${test.test_id}">Test #${test.test_id} — ${esc(test.test_date)} (pH ${test.ph})</option>`)
    .join("");
}

function renderSignInPrompt(el, title) {
  el.innerHTML = `
    <h2 class="page-title">${esc(title)}</h2>
    <div class="card">
      <p>Public farming tools (<b>Leaf Scanner, Crop ML, Fertilizer, Weather, Soil OCR, SoilGrids, Cultivation Guide, and AI Assistant</b>) are free and open with no sign-in.</p>
      <p class="kpi-lbl">Sign in to save private farmer records, land parcels, soil history, and PDF reports.</p>
      <div class="btn-row">
        <button class="btn btn-primary" onclick="showAuthScreen()">Sign in / Register</button>
        <button class="btn btn-secondary" onclick="go('disease')">🍃 Scan Leaf</button>
        <button class="btn btn-secondary" onclick="go('crops')">🤖 Crop ML</button>
      </div>
    </div>
  `;
}

async function renderPage() {
  const el = document.getElementById("view");
  try {
    if (STATE.page === "dashboard") return await viewDashboard(el);
    if (STATE.page === "farmers") return STATE.account ? viewFarmers(el) : renderSignInPrompt(el, "👨‍🌾 Farmers & Land");
    if (STATE.page === "soil") return viewSoil(el);
    if (STATE.page === "suitability") return STATE.account ? viewSuitability(el) : renderSignInPrompt(el, "🗺️ Land Suitability");
    if (STATE.page === "crops") return viewCrops(el);
    if (STATE.page === "fertilizer") return viewFertilizer(el);
    if (STATE.page === "weather") return await viewWeather(el);
    if (STATE.page === "disease") return await viewDisease(el);
    if (STATE.page === "guide") return await viewGuide(el);
    if (STATE.page === "history") return STATE.account ? await viewHistory(el) : renderSignInPrompt(el, "📚 History & Reports");
    if (STATE.page === "assistant") return viewAssistant(el);
    if (STATE.page === "account") return await viewAccount(el);
  } catch (err) {
    el.innerHTML = `<div class="banner banner-danger">Error: ${esc(err.message)}</div>`;
  }
}

async function viewDashboard(el) {
  const d = await api("/api/dashboard");
  const c = d.counts;
  const w = d.latest_weather;
  const m = d.models;
  const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);
  const installTip = isIOS
    ? `<div class="banner banner-info">📲 <b>Install on iPhone/iPad:</b> Tap <b>Share</b> → <b>Add to Home Screen</b> to install <b>Agripilot</b>.</div>`
    : "";

  el.innerHTML = `
    <h2 class="page-title">${esc(t("dash_welcome", "Welcome to Agripilot"))}</h2>
    <p class="page-sub">${esc(t("dash_subtitle", "One installable app for Android, iOS, Windows, macOS & Linux"))}</p>
    ${installTip}
    <div class="banner banner-warn">${esc(t("dash_demo_notice", "Demo records are marked [DEMO]. ML outputs are screening aids — confirm with KVK/agronomist."))}</div>
    <div class="grid grid-kpi" style="margin-bottom:14px;">
      <div class="card"><div class="kpi-lbl">${esc(t("card_farmers", "Farmers"))}</div><div class="kpi-val">${c.farmers.total}</div><div class="kpi-lbl">Real: ${c.farmers.real} | Demo: ${c.farmers.demo}</div></div>
      <div class="card"><div class="kpi-lbl">${esc(t("card_lands", "Lands"))}</div><div class="kpi-val">${c.lands.total}</div></div>
      <div class="card"><div class="kpi-lbl">${esc(t("card_soil_tests", "Soil Tests"))}</div><div class="kpi-val">${c.soil_tests.total}</div></div>
      <div class="card"><div class="kpi-lbl">${esc(t("card_crop_recs", "Crop Recs"))}</div><div class="kpi-val">${c.recommendations.total}</div></div>
      <div class="card"><div class="kpi-lbl">${esc(t("card_fert_plans", "Fertilizer Plans"))}</div><div class="kpi-val">${c.fertilizer_plans.total}</div></div>
      <div class="card"><div class="kpi-lbl">${esc(t("card_disease_alerts", "Disease Alerts"))}</div><div class="kpi-val">${c.disease_alerts}</div></div>
    </div>
    <div class="grid grid-2">
      <div class="card">
        <h3>🧠 Model Status</h3>
        <p><b>Leaf CNN (MobileNetV2):</b> ${m.cnn.trained ? `<span class="badge badge-green">TRAINED (${m.cnn.num_classes} classes)</span> — ${(m.cnn.test_accuracy * 100).toFixed(2)}% acc, ${(m.cnn.test_top3_accuracy * 100).toFixed(2)}% top-3` : `<span class="badge badge-orange">Fallback</span>`}</p>
        <p><b>Crop ML (Random Forest):</b> ${m.crop.accuracy ? `${(m.crop.accuracy * 100).toFixed(2)}%` : "—"} <span class="badge badge-blue">Kaggle Benchmark</span></p>
        <p><b>Disease Risk (Random Forest):</b> ${m.disease_risk.accuracy ? `${(m.disease_risk.accuracy * 100).toFixed(2)}%` : "—"} ${m.disease_risk.is_synthetic_demo ? `<span class="badge badge-orange">Synthetic Demo</span>` : ""}</p>
        <div class="btn-row">
          <button class="btn btn-primary" onclick="go('disease')">🍃 Scan Leaf</button>
          <button class="btn btn-secondary" onclick="go('soil')">🧪 Soil & OCR</button>
          ${STATE.activeFarmerId ? `<a class="btn btn-secondary" href="/api/report/pdf/${encodeURIComponent(STATE.activeFarmerId)}" target="_blank">📄 PDF Report</a>` : ""}
        </div>
      </div>
      <div class="card">
        <h3>🌤️ Latest Weather</h3>
        ${w ? `<p><b>${esc(w.location_name)}</b> <span class="badge badge-blue">${esc(w.data_source_type)}</span></p>
               <p>🌡️ <b>${w.temperature_c.toFixed(1)} °C</b> &nbsp;|&nbsp; 💧 <b>${w.humidity_pct.toFixed(0)}%</b> &nbsp;|&nbsp; 🌧️ <b>${w.rainfall_mm.toFixed(1)} mm</b></p>
               <p class="kpi-lbl">${esc(w.provider_name)} — ${esc(w.recorded_at)}</p>`
             : `<p class="kpi-lbl">No weather records saved yet.</p>`}
        <div class="btn-row"><button class="btn btn-secondary" onclick="go('weather')">Open Weather</button></div>
      </div>
    </div>
  `;
}

function viewFarmers(el) {
  el.innerHTML = `
    <h2 class="page-title">👨‍🌾 Farmers & Land Parcels</h2>
    <div class="grid grid-2">
      <form class="card" id="frm-farmer">
        <h3>Register Farmer</h3>
        <div class="form-grid">
          <label class="field">Full Name<input name="full_name" required placeholder="e.g. Srinivas Rao" /></label>
          <label class="field">Mobile<input name="mobile_number" required placeholder="+91..." /></label>
          <label class="field">Village<input name="village" required /></label>
          <label class="field">District<input name="district" required /></label>
          <label class="field">State<input name="state" required value="Andhra Pradesh" /></label>
          <label class="field">Experience (yrs)<input name="experience_years" type="number" min="0" value="5" /></label>
        </div>
        <div class="btn-row"><button class="btn btn-primary" type="submit">Save Farmer</button></div>
        <div id="farmer-msg"></div>
      </form>
      <form class="card" id="frm-land">
        <h3>Register Land</h3>
        <div class="form-grid">
          <label class="field">Farmer<select name="farmer_id">${STATE.farmers.map((f) => `<option value="${esc(f.farmer_id)}">${esc(f.full_name)}</option>`).join("")}</select></label>
          <label class="field">Area<input name="land_area" type="number" step="0.01" value="2.5" required /></label>
          <label class="field">Unit<select name="area_unit"><option value="acre">acre</option><option value="hectare">hectare</option><option value="gunta">gunta</option><option value="bigha">bigha</option></select></label>
          <label class="field">Location<input name="village_location" required placeholder="Block / Village" /></label>
          <label class="field">Soil Type<input name="soil_type" value="Clay Loam" /></label>
          <label class="field">Water Source<input name="water_source" value="Borewell" /></label>
        </div>
        <div class="btn-row"><button class="btn btn-primary" type="submit">Save Land</button></div>
        <div id="land-msg"></div>
      </form>
    </div>
    <div class="card" style="margin-top:14px;">
      <h3>Registered Farmers (${STATE.farmers.length})</h3>
      <div class="table-wrap"><table><thead><tr><th>ID</th><th>Name</th><th>District</th><th>State</th><th>Tag</th></tr></thead>
      <tbody>${STATE.farmers.map((f) => `<tr><td>${esc(f.farmer_id)}</td><td>${esc(f.full_name)}</td><td>${esc(f.district)}</td><td>${esc(f.state)}</td><td>${f.is_demo ? '<span class="badge badge-orange">DEMO</span>' : '<span class="badge badge-green">REAL</span>'}</td></tr>`).join("")}</tbody></table></div>
    </div>
    <div class="card" style="margin-top:14px;">
      <h3>Registered Land Parcels (${STATE.lands.length})</h3>
      <div class="table-wrap"><table><thead><tr><th>Land ID</th><th>Farmer</th><th>Area</th><th>Location</th><th>Soil</th><th>Tag</th></tr></thead>
      <tbody>${STATE.lands.map((l) => `<tr><td>${esc(l.land_id)}</td><td>${esc(l.farmer_name || l.farmer_id)}</td><td>${esc(l.land_area)} ${esc(l.area_unit)}</td><td>${esc(l.village_location)}</td><td>${esc(l.soil_type)}</td><td>${l.is_demo ? '<span class="badge badge-orange">DEMO</span>' : '<span class="badge badge-green">REAL</span>'}</td></tr>`).join("")}</tbody></table></div>
    </div>
  `;
  document.getElementById("frm-farmer").onsubmit = async (e) => {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.target));
    body.experience_years = Number(body.experience_years || 0);
    const res = await api("/api/farmers", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    await refreshContext();
    viewFarmers(el);
    document.getElementById("farmer-msg").innerHTML = `<div class="banner banner-ok" style="margin-top:10px;">Saved ${esc(res.farmer_id)}</div>`;
  };
  document.getElementById("frm-land").onsubmit = async (e) => {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.target));
    body.land_area = Number(body.land_area);
    const res = await api("/api/lands", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    await refreshContext();
    viewFarmers(el);
    document.getElementById("land-msg").innerHTML = `<div class="banner banner-ok" style="margin-top:10px;">Saved ${esc(res.land_id)} (${res.area_hectares} ha)</div>`;
  };
}

function viewSoil(el) {
  el.innerHTML = `
    <h2 class="page-title">🧪 Soil Testing, OCR Draft & Health Analysis</h2>
    <div class="grid grid-2">
      <div class="card">
        <h3>Optional Report OCR Draft (PDF / Photo)</h3>
        <p class="kpi-lbl">Extracts unverified draft numbers using pypdf + Tesseract-OCR — always verify against the lab report.</p>
        <input type="file" id="ocr-file" accept=".pdf,.png,.jpg,.jpeg,.bmp,.txt" />
        <div class="btn-row"><button class="btn btn-secondary" id="btn-ocr">Extract Draft Values</button></div>
        <div id="ocr-out" style="margin-top:10px;"></div>
        <hr style="border:0;border-top:1px solid var(--border);margin:14px 0;" />
        <h3>SoilGrids Map Reference (Not Lab Result)</h3>
        <div class="form-grid">
          <label class="field">Latitude<input id="sg-lat" type="number" step="0.0001" value="16.30" /></label>
          <label class="field">Longitude<input id="sg-lon" type="number" step="0.0001" value="80.44" /></label>
        </div>
        <div class="btn-row"><button class="btn btn-secondary" id="btn-sg">Lookup SoilGrids</button></div>
        <div id="sg-out" style="margin-top:10px;"></div>
      </div>
      <form class="card" id="frm-soil">
        <h3>Enter Laboratory Soil Test</h3>
        <div class="form-grid">
          <label class="field">Land<select name="land_id">${landOptions()}</select></label>
          <label class="field">pH<input name="ph" id="s-ph" type="number" step="0.01" value="6.6" /></label>
          <label class="field">EC (dS/m)<input name="ec" id="s-ec" type="number" step="0.01" value="0.75" /></label>
          <label class="field">N (kg/ha)<input name="nitrogen" id="s-n" type="number" step="0.1" value="220" /></label>
          <label class="field">P (kg/ha)<input name="phosphorus" id="s-p" type="number" step="0.1" value="16" /></label>
          <label class="field">K (kg/ha)<input name="potassium" id="s-k" type="number" step="0.1" value="195" /></label>
          <label class="field">OC (%)<input name="organic_carbon" id="s-oc" type="number" step="0.01" value="0.55" /></label>
          <label class="field">Soil depth (cm)<input name="soil_depth_cm" type="number" min="1" step="1" value="75" /></label>
          <label class="field">Sulphur<input name="sulphur" type="number" min="0" step="0.1" /></label>
          <label class="field">Zinc<input name="zinc" type="number" min="0" step="0.01" /></label>
          <label class="field">Boron<input name="boron" type="number" min="0" step="0.01" /></label>
          <label class="field">Iron<input name="iron" type="number" min="0" step="0.1" /></label>
          <label class="field">Texture<select name="soil_texture"><option>Clay Loam</option><option>Loam</option><option>Sandy Loam</option><option>Clay</option></select></label>
          <label class="field">Drainage<select name="drainage"><option>Well Drained</option><option>Moderately Drained</option><option>Poorly Drained</option></select></label>
          <label class="field">Laboratory<input name="lab_name" value="District Soil Testing Lab" /></label>
        </div>
        <div class="btn-row"><button class="btn btn-primary" type="submit">Save & Analyze Soil</button></div>
        <div id="soil-analysis-out" style="margin-top:12px;"></div>
      </form>
    </div>
    <div class="card" style="margin-top:14px;">
      <h3>Saved Soil Tests (${STATE.soilTests.length})</h3>
      <div class="table-wrap"><table><thead><tr><th>Test</th><th>Land</th><th>Date</th><th>pH</th><th>N</th><th>P</th><th>K</th><th>Lab</th><th>Tag</th></tr></thead>
      <tbody id="soil-tests-body">${STATE.soilTests.map((s) => `<tr><td>#${s.test_id}</td><td>${esc(s.land_id)}</td><td>${esc(s.test_date)}</td><td>${s.ph}</td><td>${s.nitrogen}</td><td>${s.phosphorus}</td><td>${s.potassium}</td><td>${esc(s.lab_name)}</td><td>${s.is_demo ? '<span class="badge badge-orange">DEMO</span>' : '<span class="badge badge-green">REAL</span>'}</td></tr>`).join("")}</tbody></table></div>
    </div>
  `;
  document.getElementById("btn-ocr").onclick = async () => {
    const f = document.getElementById("ocr-file").files[0];
    if (!f) return;
    const fd = new FormData();
    fd.append("file", f);
    const out = document.getElementById("ocr-out");
    out.innerHTML = `<div class="banner banner-info">Reading report...</div>`;
    const res = await api("/api/soil-ocr", { method: "POST", body: fd });
    if (!res.ok) {
      out.innerHTML = `<div class="banner banner-warn">${esc(res.message)}</div>`;
      return;
    }
    const map = { ph: "s-ph", ec: "s-ec", nitrogen: "s-n", phosphorus: "s-p", potassium: "s-k", organic_carbon: "s-oc" };
    Object.entries(res.values).forEach(([k, v]) => { if (map[k]) document.getElementById(map[k]).value = v; });
    out.innerHTML = `<div class="banner banner-warn">${esc(res.message)}<br>${Object.entries(res.values).map(([k, v]) => `<b>${esc(k)}</b>: ${v}`).join(" | ")}</div>`;
  };
  document.getElementById("btn-sg").onclick = async () => {
    const lat = document.getElementById("sg-lat").value;
    const lon = document.getElementById("sg-lon").value;
    const out = document.getElementById("sg-out");
    out.innerHTML = `<div class="banner banner-info">Fetching SoilGrids...</div>`;
    const res = await api(`/api/soilgrids?latitude=${encodeURIComponent(lat)}&longitude=${encodeURIComponent(lon)}`);
    out.innerHTML = `<div class="banner banner-ok"><b>${esc(res.source)} (${esc(res.depth)})</b>: ${Object.entries(res.values).map(([k, v]) => `${esc(k)}: ${v ?? "n/a"}`).join(" | ")}</div>`;
  };
  document.getElementById("frm-soil").onsubmit = async (e) => {
    e.preventDefault();
    const fd = Object.fromEntries(new FormData(e.target));
    ["ph", "ec", "nitrogen", "phosphorus", "potassium", "organic_carbon", "soil_depth_cm"].forEach((k) => (fd[k] = Number(fd[k])));
    ["sulphur", "zinc", "boron", "iron"].forEach((k) => (fd[k] = fd[k] === "" ? null : Number(fd[k])));
    const saved = await api("/api/soil-tests", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(fd) });
    const an = await api(`/api/soil-analysis/${saved.test_id}`);
    await refreshContext();
    document.getElementById("soil-tests-body").innerHTML = STATE.soilTests
      .map((s) => `<tr><td>#${s.test_id}</td><td>${esc(s.land_id)}</td><td>${esc(s.test_date)}</td><td>${s.ph}</td><td>${s.nitrogen}</td><td>${s.phosphorus}</td><td>${s.potassium}</td><td>${esc(s.lab_name)}</td><td>${s.is_demo ? '<span class="badge badge-orange">DEMO</span>' : '<span class="badge badge-green">REAL</span>'}</td></tr>`)
      .join("");
    document.getElementById("soil-analysis-out").innerHTML = `
      <div class="banner banner-ok">Saved Test #${saved.test_id} — Overall: <b>${esc(an.overall_status)}</b></div>
      <div class="table-wrap"><table><thead><tr><th>Parameter</th><th>Value</th><th>Status</th></tr></thead>
      <tbody>${an.findings.map((f) => `<tr><td>${esc(f.parameter)}</td><td>${esc(f.value_str)}</td><td><span class="badge ${f.status_color === "Green" ? "badge-green" : f.status_color === "Red" ? "badge-red" : "badge-orange"}">${esc(f.condition_label)}</span></td></tr>`).join("")}</tbody></table></div>
    `;
  };
}

function viewCrops(el) {
  el.innerHTML = `
    <h2 class="page-title">🤖 ML Crop Recommendation</h2>
    <div class="banner banner-info">Trained on the Kaggle educational benchmark (99.55% ± 0.14% 5-fold CV) — NOT regional field validation. Always cross-check with local KVK guidance.</div>
    <form class="card" id="frm-crop">
      <div class="form-grid">
        <label class="field">Nitrogen (N)<input name="N" type="number" value="90" /></label>
        <label class="field">Phosphorus (P)<input name="P" type="number" value="42" /></label>
        <label class="field">Potassium (K)<input name="K" type="number" value="43" /></label>
        <label class="field">Temperature (°C)<input name="temperature" type="number" step="0.1" value="24.5" /></label>
        <label class="field">Humidity (%)<input name="humidity" type="number" step="0.1" value="80" /></label>
        <label class="field">Soil pH<input name="ph" type="number" step="0.1" value="6.5" /></label>
        <label class="field">Rainfall (mm)<input name="rainfall" type="number" step="1" value="210" /></label>
        <label class="field">Season<select name="season"><option>Kharif</option><option>Rabi</option><option>Summer</option></select></label>
      </div>
      <div class="btn-row"><button class="btn btn-primary" type="submit">Predict Top 3 Crops</button></div>
    </form>
    <div id="crop-out" class="grid grid-3" style="margin-top:14px;"></div>
    <details class="card" style="margin-top:14px;">
      <summary><b>Crop Reference Catalog (${STATE.crops.length})</b></summary>
      <div class="grid grid-2" style="margin-top:12px;">
        ${STATE.crops.map((crop) => `<article class="card"><h3>${esc(crop.name_en)} <span class="kpi-lbl">${esc(crop.name_te)}</span></h3><p>${esc(crop.scientific_name)}</p><p><span class="badge badge-blue">${esc(crop.category)}</span> · ${esc(crop.seasons)} · ${crop.duration_days} days</p><p>${esc(crop.summary_en)}</p></article>`).join("")}
      </div>
    </details>
  `;
  document.getElementById("frm-crop").onsubmit = async (e) => {
    e.preventDefault();
    const b = Object.fromEntries(new FormData(e.target));
    ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"].forEach((k) => (b[k] = Number(b[k])));
    b.farmer_id = STATE.activeFarmerId || null;
    b.land_id = STATE.activeLandId || null;
    const res = await api("/api/crop-recommend", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });
    document.getElementById("crop-out").innerHTML = res.suggestions
      .map((s, i) => `<div class="card"><span class="badge ${i === 0 ? "badge-green" : "badge-blue"}">#${i + 1} — ${s.score_pct}%</span><h3 style="margin-top:8px;">${esc(s.name_en)}</h3><div class="bar"><span style="width:${s.score_pct}%"></span></div><p class="kpi-lbl">${esc(s.reason)}</p></div>`)
      .join("");
  };
}

function viewSuitability(el) {
  const defaultLand = STATE.activeLandId || STATE.lands[0]?.land_id || "";
  const matchingTests = STATE.soilTests.filter((test) => test.land_id === defaultLand);
  el.innerHTML = `
    <h2 class="page-title">🗺️ Land Suitability Screening</h2>
    <div class="banner banner-info">Screening estimate from saved soil tests, weather, and crop rules. Use it as guidance, not a substitute for a local agronomist's field assessment.</div>
    <form class="card" id="frm-suitability">
      <div class="form-grid">
        <label class="field">Land<select name="land_id" id="suit-land">${landOptions(defaultLand)}</select></label>
        <label class="field">Soil test<select name="soil_test_id" id="suit-test">${soilTestOptions(defaultLand)}</select></label>
        <label class="field">Season<select name="season"><option>Kharif</option><option>Rabi</option><option>Summer</option></select></label>
      </div>
      ${STATE.lands.length === 0 ? '<div class="banner banner-warn">Add a land parcel first.</div>' : ""}
      ${matchingTests.length === 0 ? '<div class="banner banner-warn">Save a soil test for this land parcel first.</div>' : ""}
      <div class="btn-row"><button class="btn btn-primary" type="submit" ${!matchingTests.length ? "disabled" : ""}>Compare Crop Suitability</button></div>
    </form>
    <div id="suitability-out" style="margin-top:14px;"></div>
  `;
  const landSelect = document.getElementById("suit-land");
  landSelect.onchange = () => {
    const tests = soilTestOptions(landSelect.value);
    document.getElementById("suit-test").innerHTML = tests || '<option value="">No soil tests for this land</option>';
    document.querySelector('#frm-suitability button[type="submit"]').disabled = !tests;
  };
  document.getElementById("frm-suitability").onsubmit = async (event) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    data.soil_test_id = Number(data.soil_test_id);
    const results = await api("/api/suitability", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    document.getElementById("suitability-out").innerHTML = `
      <div class="card">
        <h3>Crop suitability results (${results.length})</h3>
        <div class="table-wrap"><table><thead><tr><th>Crop</th><th>Class</th><th>Score</th><th>Factors</th><th>Notes</th></tr></thead>
        <tbody>${results.map((item) => {
          const badge = item.suitability_class === "S1" ? "badge-green" : item.suitability_class === "N" ? "badge-red" : "badge-orange";
          return `<tr><td>${esc(item.name_en)}</td><td><span class="badge ${badge}">${esc(item.suitability_class)}</span></td><td><div class="bar"><span style="width:${Math.max(0, Math.min(100, item.score))}%"></span></div>${item.score}%</td><td>${Object.entries(item.factor_grades).map(([name, grade]) => `${esc(name)}: <b>${esc(grade)}</b>`).join("<br>")}</td><td>${item.reasons.map((reason) => esc(reason)).join("<br>")}</td></tr>`;
        }).join("")}</tbody></table></div>
      </div>
    `;
  };
}

function viewFertilizer(el) {
  el.innerHTML = `
    <h2 class="page-title">🧺 Precision Fertilizer Calculator</h2>
    <div class="banner banner-info">Enforces DAP-first Nitrogen deduction (` + "`Urea N = Target N − (DAP × 0.18)`" + `) and warns when DAP-N exceeds crop target.</div>
    <form class="card" id="frm-fert">
      <div class="form-grid">
        <label class="field">Crop<select name="crop_key">${cropOptions("rice")}</select></label>
        <label class="field">Soil N (kg/ha)<input name="soil_n" type="number" value="240" /></label>
        <label class="field">Soil P (kg/ha)<input name="soil_p" type="number" value="15" /></label>
        <label class="field">Soil K (kg/ha)<input name="soil_k" type="number" value="180" /></label>
        <label class="field">Area<input name="land_area" type="number" step="0.01" value="2.0" /></label>
        <label class="field">Unit<select name="area_unit"><option value="acre">acre</option><option value="hectare">hectare</option><option value="gunta">gunta</option></select></label>
      </div>
      <div class="btn-row"><button class="btn btn-primary" type="submit">Calculate Plan</button></div>
    </form>
    <div id="fert-out" style="margin-top:14px;"></div>
  `;
  document.getElementById("frm-fert").onsubmit = async (e) => {
    e.preventDefault();
    const b = Object.fromEntries(new FormData(e.target));
    ["soil_n", "soil_p", "soil_k", "land_area"].forEach((k) => (b[k] = Number(b[k])));
    b.farmer_id = STATE.activeFarmerId || null;
    b.land_id = STATE.activeLandId || null;
    const p = await api("/api/fertilizer", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });
    document.getElementById("fert-out").innerHTML = `
      ${p.needs_review ? `<div class="banner banner-danger"><b>${esc(p.warning_message)}</b></div>` : ""}
      <div class="grid grid-3">
        <div class="card"><div class="kpi-lbl">DAP (18-46-0)</div><div class="kpi-val">${p.total_dap_kg} kg</div><div class="kpi-lbl">${p.dap_kg_ha} kg/ha • ${p.bags.dap_50kg} bags (50kg)</div></div>
        <div class="card"><div class="kpi-lbl">Urea (46% N)</div><div class="kpi-val">${p.total_urea_kg} kg</div><div class="kpi-lbl">${p.urea_kg_ha} kg/ha • ${p.bags.urea_45kg} bags (45kg)</div></div>
        <div class="card"><div class="kpi-lbl">MOP (60% K₂O)</div><div class="kpi-val">${p.total_mop_kg} kg</div><div class="kpi-lbl">${p.mop_kg_ha} kg/ha • ${p.bags.mop_50kg} bags (50kg)</div></div>
      </div>
      <div class="card" style="margin-top:14px;"><h3>Split Schedule (${p.land_area_ha} ha)</h3>
        <div class="table-wrap"><table><thead><tr><th>Stage</th><th>Timing</th><th>DAP</th><th>Urea</th><th>MOP</th></tr></thead>
        <tbody>${p.split_schedule.map((s) => `<tr><td>${esc(s.stage)}</td><td>${esc(s.timing)}</td><td>${s.dap_kg} kg</td><td>${s.urea_kg} kg</td><td>${s.mop_kg} kg</td></tr>`).join("")}</tbody></table></div>
        <p class="kpi-lbl" style="margin-top:8px;">${esc(p.source_reference)}</p>
      </div>
    `;
  };
}

async function viewWeather(el) {
  const hist = await api("/api/weather/history?limit=10");
  el.innerHTML = `
    <h2 class="page-title">🌤️ Weather (Open-Meteo & NASA POWER)</h2>
    <div class="card">
      <div class="form-grid">
        <label class="field">District / Location<input id="w-loc" value="Guntur" /></label>
      </div>
      <p class="kpi-lbl">Use location once while this page is open. Coordinates are sent only when you choose a weather lookup. Live weather results are saved in this workspace.</p>
      <div class="btn-row">
        <button class="btn btn-secondary" id="btn-w-location" type="button">📍 Use Current Location</button>
      </div>
      <div id="w-location-status" class="location-status" role="status" aria-live="polite">Manual location is selected.</div>
      <div class="btn-row">
        <button class="btn btn-primary" id="btn-w-live">🌐 Fetch Live Open-Meteo</button>
        <button class="btn btn-secondary" id="btn-w-nasa">🛰️ Fetch NASA POWER 30-Day History</button>
      </div>
      <div id="w-out" style="margin-top:12px;"></div>
    </div>
    <div class="card" style="margin-top:14px;">
      <h3>Recent Saved Weather</h3>
      <div class="table-wrap"><table><thead><tr><th>Location</th><th>Temp</th><th>Humidity</th><th>Rain</th><th>Source</th></tr></thead>
      <tbody id="weather-history-body">${hist.map((h) => `<tr><td>${esc(h.location_name)}</td><td>${h.temperature_c.toFixed(1)} °C</td><td>${h.humidity_pct.toFixed(0)}%</td><td>${h.rainfall_mm.toFixed(1)} mm</td><td>${esc(h.data_source_type)}</td></tr>`).join("")}</tbody></table></div>
    </div>
  `;
  document.getElementById("w-loc").oninput = () => {
    if (STATE.weatherLocation) {
      STATE.weatherLocation = null;
      document.getElementById("w-location-status").textContent = "Manual location selected; device coordinates will not be sent.";
    }
  };
  document.getElementById("btn-w-location").onclick = () => {
    const status = document.getElementById("w-location-status");
    if (!navigator.geolocation) {
      status.textContent = "This browser does not support location. Enter a place name instead.";
      return;
    }
    if (!window.confirm(
      "Allow Agripilot to get your approximate location once while this page is open? " +
      "It will not track you in the background. Coordinates are sent to the selected weather service only when you fetch weather."
    )) return;
    status.textContent = "Waiting for the browser's location permission...";
    navigator.geolocation.getCurrentPosition(
      (position) => {
        STATE.weatherLocation = {
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        };
        document.getElementById("w-loc").value = "Current location";
        status.textContent = "Approximate location ready. Coordinates will be sent only when you fetch weather.";
      },
      (error) => {
        const message = error.code === error.PERMISSION_DENIED
          ? "Location permission was denied. Enter a place name or allow location in browser settings."
          : error.code === error.TIMEOUT
            ? "Location lookup timed out. Try again or enter a place name."
            : "Could not get your location. Check device Location Services or enter a place name.";
        status.textContent = message;
      },
      { enableHighAccuracy: false, maximumAge: 0, timeout: 15000 },
    );
  };
  document.getElementById("btn-w-live").onclick = async () => {
    const loc = document.getElementById("w-loc").value.trim();
    const out = document.getElementById("w-out");
    out.innerHTML = `<div class="banner banner-info">Fetching Open-Meteo...</div>`;
    const r = await api("/api/weather/live", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ location_name: loc, ...STATE.weatherLocation }),
    });
    out.innerHTML = `<div class="banner banner-ok"><b>${esc(r.location_name)}</b>: ${r.temperature_c} °C | RH ${r.humidity_pct}% | Rain ${r.rainfall_mm} mm | ${esc(r.forecast_summary)}</div>`;
    const updatedHistory = await api("/api/weather/history?limit=10");
    document.getElementById("weather-history-body").innerHTML = updatedHistory
      .map((h) => `<tr><td>${esc(h.location_name)}</td><td>${h.temperature_c.toFixed(1)} °C</td><td>${h.humidity_pct.toFixed(0)}%</td><td>${h.rainfall_mm.toFixed(1)} mm</td><td>${esc(h.data_source_type)}</td></tr>`)
      .join("");
  };
  document.getElementById("btn-w-nasa").onclick = async () => {
    const loc = document.getElementById("w-loc").value.trim();
    const out = document.getElementById("w-out");
    out.innerHTML = `<div class="banner banner-info">Fetching NASA POWER...</div>`;
    const query = new URLSearchParams({ location: loc });
    if (STATE.weatherLocation) {
      query.set("latitude", STATE.weatherLocation.latitude);
      query.set("longitude", STATE.weatherLocation.longitude);
    }
    const r = await api(`/api/weather/nasa-power?${query}`);
    const latest = r.records[r.records.length - 1];
    out.innerHTML = latest
      ? `<div class="banner banner-ok">Retrieved ${r.records.length} daily NASA POWER observations for ${esc(r.location)} (latest ${esc(latest.date)}: ${latest.temperature_c} °C).</div>`
      : `<div class="banner banner-warn">No NASA POWER observations were returned for ${esc(r.location)}.</div>`;
  };
}

async function viewDisease(el) {
  const diseases = await api("/api/diseases");
  el.innerHTML = `
    <h2 class="page-title">🍃 Plant Disease Scanner & Risk</h2>
    <div class="grid grid-2">
      <div class="card">
        <h3>MobileNetV2 Leaf Scanner (38 Classes)</h3>
        <label class="field">Crop Context<select id="d-crop">${cropOptions("tomato")}</select></label>
        <label class="field" style="margin-top:8px;">Take Photo or Upload Leaf Image
          <input type="file" id="d-file" accept="image/*" capture="environment" />
        </label>
        <img id="d-preview" class="leaf-preview" style="display:none;" alt="Leaf preview" />
        <div class="btn-row"><button class="btn btn-primary" id="btn-scan">🔬 Scan Leaf</button></div>
        <div id="d-scan-out" style="margin-top:12px;"></div>
      </div>
      <form class="card" id="frm-risk">
        <h3>Weather Disease-Risk Prediction</h3>
        <div class="banner banner-warn">Synthetic demo risk model unless replaced with regional KVK/SAU records.</div>
        <div class="form-grid">
          <label class="field">Crop<select name="crop_key">${cropOptions("rice")}</select></label>
          <label class="field">Temp (°C)<input name="temperature" type="number" step="0.1" value="26" /></label>
          <label class="field">Humidity (%)<input name="humidity" type="number" step="0.1" value="85" /></label>
          <label class="field">Rainfall (mm)<input name="rainfall" type="number" step="0.1" value="25" /></label>
          <label class="field">Stage<select name="growth_stage"><option>Seedling</option><option selected>Vegetative</option><option>Flowering</option><option>Maturity</option></select></label>
        </div>
        <div class="btn-row"><button class="btn btn-primary" type="submit">Predict Risk</button></div>
        <div id="d-risk-out" style="margin-top:12px;"></div>
      </form>
    </div>
    <details class="card" style="margin-top:14px;">
      <summary><b>Disease Reference Catalog (${diseases.length})</b></summary>
      <div class="table-wrap" style="margin-top:12px;"><table><thead><tr><th>Crop</th><th>Disease</th><th>Symptoms</th><th>Next steps</th><th>Prevention</th><th>Source</th></tr></thead>
      <tbody>${diseases.map((d) => `<tr><td>${esc(d.crop_key)}</td><td>${esc(d.disease_name_en)}${d.is_healthy ? " (healthy)" : ""}</td><td>${esc(d.symptoms_en)}</td><td>${esc(d.next_steps_en)}</td><td>${esc(d.prevention_en)}</td><td>${esc(d.reference_source)}</td></tr>`).join("")}</tbody></table></div>
    </details>
  `;
  const fileIn = document.getElementById("d-file");
  fileIn.onchange = () => {
    const f = fileIn.files[0];
    if (f) {
      const img = document.getElementById("d-preview");
      img.src = URL.createObjectURL(f);
      img.style.display = "block";
    }
  };
  document.getElementById("btn-scan").onclick = async () => {
    const f = fileIn.files[0];
    if (!f) return;
    const out = document.getElementById("d-scan-out");
    out.innerHTML = `<div class="banner banner-info">Analyzing leaf with MobileNetV2 CNN...</div>`;
    const fd = new FormData();
    fd.append("file", f);
    fd.append("crop_key", document.getElementById("d-crop").value);
    if (STATE.activeFarmerId) fd.append("farmer_id", STATE.activeFarmerId);
    if (STATE.activeLandId) fd.append("land_id", STATE.activeLandId);
    const r = await api("/api/disease-scan", { method: "POST", body: fd });
    const top3 = (r.top_predictions || []).map((p) => `${esc(p.class_label.replace("___", ": ").replace(/_/g, " "))} (${p.confidence_pct}%)`).join(" | ");
    out.innerHTML = `
      <div class="banner ${r.is_healthy ? "banner-ok" : "banner-danger"}">
        <b>${esc(r.predicted_disease)}</b> — ${r.confidence_pct}% <span class="badge ${r.is_healthy ? "badge-green" : "badge-red"}">${esc(r.health_status)}</span><br>
        <small><b>Mode:</b> ${esc(r.model_mode)}</small><br>
        <small><b>Top-3:</b> ${top3}</small>
      </div>
      <p><b>Symptoms:</b> ${esc(r.symptoms_en)}</p>
      <p><b>Next Steps:</b> ${esc(r.next_steps_en)}</p>
      <p class="kpi-lbl">${esc(r.screening_note)}</p>
    `;
  };
  document.getElementById("frm-risk").onsubmit = async (e) => {
    e.preventDefault();
    const b = Object.fromEntries(new FormData(e.target));
    ["temperature", "humidity", "rainfall"].forEach((k) => (b[k] = Number(b[k])));
    const r = await api("/api/disease-risk", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });
    document.getElementById("d-risk-out").innerHTML = `
      <div class="banner ${r.risk_level === "High" ? "banner-danger" : r.risk_level === "Medium" ? "banner-warn" : "banner-ok"}">
        <b>${esc(r.risk_level)} RISK (${r.confidence_pct}%)</b> • Wetness index: ${esc(r.wetness_index.index_band)} (${r.wetness_index.index_score}/${r.wetness_index.index_max})
      </div>
      <p class="kpi-lbl">${esc(r.model_note)}</p>
    `;
  };
}

async function viewGuide(el) {
  const defaultFarmer = STATE.activeFarmerId || STATE.farmers[0]?.farmer_id || "";
  const defaultLand = STATE.lands.find((land) => land.farmer_id === defaultFarmer)?.land_id || "";
  el.innerHTML = `
    <h2 class="page-title">🌾 11-Stage Cultivation Guide & Progress</h2>
    <div class="card">
      <div class="form-grid">
        <label class="field">Farmer<select id="g-farmer">${STATE.farmers.map((farmer) => `<option value="${esc(farmer.farmer_id)}" ${farmer.farmer_id === defaultFarmer ? "selected" : ""}>${esc(farmer.full_name)}</option>`).join("")}</select></label>
        <label class="field">Land<select id="g-land">${landOptions(defaultLand, defaultFarmer)}</select></label>
        <label class="field">Crop<select id="g-crop">${cropOptions("rice")}</select></label>
      </div>
      <p class="kpi-lbl">Mark stages complete to save progress for the selected farmer, land, and crop.</p>
      <div id="g-list" style="margin-top:12px;"></div>
    </div>
  `;
  const load = async () => {
    const ck = document.getElementById("g-crop").value;
    const stages = await api(`/api/cultivation/${ck}`);
    const farmerId = document.getElementById("g-farmer").value;
    const landId = document.getElementById("g-land").value;
    const progress = farmerId && landId
      ? await api(`/api/cultivation/progress?${new URLSearchParams({ farmer_id: farmerId, land_id: landId, crop_key: ck })}`)
      : {};
    document.getElementById("g-list").innerHTML = stages
      .map((s) => `<label style="display:flex;align-items:flex-start;gap:10px;padding:10px 0;border-bottom:1px solid var(--border);"><input class="g-progress" type="checkbox" data-stage="${s.stage_number}" ${progress[String(s.stage_number)] ? "checked" : ""} ${!farmerId || !landId ? "disabled" : ""}><span><b>Stage ${s.stage_number}: ${esc(s.stage_name_en)}</b> (${esc(s.timing_en)})<br><span class="kpi-lbl">${esc(s.activity_en)}</span></span></label>`)
      .join("");
  };
  document.getElementById("g-farmer").onchange = () => {
    const farmerId = document.getElementById("g-farmer").value;
    document.getElementById("g-land").innerHTML = landOptions("", farmerId) || '<option value="">No land registered</option>';
    load();
  };
  document.getElementById("g-land").onchange = load;
  document.getElementById("g-crop").onchange = load;
  document.getElementById("g-list").onchange = async (event) => {
    const checkbox = event.target.closest(".g-progress");
    if (!checkbox) return;
    const previousValue = !checkbox.checked;
    try {
      await api("/api/cultivation/progress", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          farmer_id: document.getElementById("g-farmer").value,
          land_id: document.getElementById("g-land").value,
          crop_key: document.getElementById("g-crop").value,
          stage_number: Number(checkbox.dataset.stage),
          completed: checkbox.checked,
        }),
      });
    } catch (error) {
      checkbox.checked = previousValue;
      showToast(error.message);
    }
  };
  await load();
}

async function viewHistory(el) {
  el.innerHTML = `
    <h2 class="page-title">📚 History, Reports & Data Export</h2>
    <p class="page-sub">Review saved app activity and download a portable copy of the complete SQLite workspace.</p>
    <div class="card">
      <div class="form-grid">
        <label class="field">Filter by farmer<select id="history-farmer"><option value="">All farmers</option>${STATE.farmers.map((farmer) => `<option value="${esc(farmer.farmer_id)}">${esc(farmer.full_name)}</option>`).join("")}</select></label>
      </div>
      <div class="btn-row">
        <a class="btn btn-secondary" id="history-pdf" href="#" target="_blank" rel="noopener">Download Farmer PDF</a>
        <a class="btn btn-primary" href="/api/backup">Download Full Database Backup</a>
      </div>
      <p class="kpi-lbl">The backup contains farm records and account data. Keep it private and store it securely.</p>
    </div>
    <div class="card" style="margin-top:14px;">
      <h3>Saved Activity</h3>
      <div class="table-wrap"><table><thead><tr><th>Date</th><th>Farmer</th><th>Land</th><th>Module</th><th>Action</th><th>Details</th><th>Tag</th></tr></thead>
      <tbody id="history-body"><tr><td colspan="7">Loading...</td></tr></tbody></table></div>
    </div>
  `;
  const farmerSelect = document.getElementById("history-farmer");
  farmerSelect.value = STATE.activeFarmerId;
  const updateReportLink = () => {
    const farmerId = farmerSelect.value;
    const reportLink = document.getElementById("history-pdf");
    reportLink.href = farmerId ? `/api/report/pdf/${encodeURIComponent(farmerId)}` : "#";
    reportLink.setAttribute("aria-disabled", farmerId ? "false" : "true");
    reportLink.classList.toggle("disabled", !farmerId);
  };
  const loadHistory = async () => {
    const query = new URLSearchParams({ limit: "200" });
    if (farmerSelect.value) query.set("farmer_id", farmerSelect.value);
    const rows = await api(`/api/history?${query}`);
    document.getElementById("history-body").innerHTML = rows.length
      ? rows.map((row) => `<tr><td>${esc(row.created_at)}</td><td>${esc(row.farmer_id || "—")}</td><td>${esc(row.land_id || "—")}</td><td>${esc(row.module_name)}</td><td>${esc(row.action_type)}</td><td>${esc(row.summary_text)}${row.reference_id ? ` (#${esc(row.reference_id)})` : ""}</td><td>${row.is_demo ? '<span class="badge badge-orange">DEMO</span>' : '<span class="badge badge-green">REAL</span>'}</td></tr>`).join("")
      : '<tr><td colspan="7">No saved activity for this selection yet.</td></tr>';
  };
  farmerSelect.onchange = () => {
    updateReportLink();
    loadHistory();
  };
  updateReportLink();
  await loadHistory();
}

function viewAssistant(el) {
  el.innerHTML = `
    <h2 class="page-title">💬 Agripilot AI Assistant</h2>
    <div class="card">
      <div class="chat-box" id="chat-box">${STATE.chat.map((m) => `<div class="msg ${m.role === "user" ? "msg-user" : "msg-bot"}">${esc(m.text)}</div>`).join("")}</div>
      <form id="frm-chat" style="display:flex;gap:8px;">
        <input id="chat-in" placeholder="Ask about soil test, weather, fertilizer, crop..." required />
        <button class="btn btn-primary" type="submit">Send</button>
      </form>
      <label style="display:flex;align-items:center;gap:6px;margin-top:8px;font-size:12.5px;color:var(--muted);">
        <input type="checkbox" id="chk-ext" style="width:auto;" /> Use Ollama / configured external AI with saved record context
      </label>
    </div>
  `;
  document.getElementById("frm-chat").onsubmit = async (e) => {
    e.preventDefault();
    const q = document.getElementById("chat-in").value.trim();
    if (!q) return;
    STATE.chat.push({ role: "user", text: q });
    const res = await api("/api/assistant", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: q,
        farmer_id: STATE.activeFarmerId || null,
        land_id: STATE.activeLandId || null,
        soil_test_id: STATE.activeSoilTestId,
        use_external_ai: document.getElementById("chk-ext").checked,
      }),
    });
    STATE.chat.push({ role: "bot", text: res.answer + (res.note ? `\n(${res.note})` : "") });
    viewAssistant(el);
  };
}

async function viewAccount(el) {
  const st = await api("/api/auth/status");
  if (!STATE.account) {
    el.innerHTML = `
      <h2 class="page-title">🔐 Account</h2>
      <div class="banner banner-ok">Public Guest Mode — all core farming tools are free to use without signing in.</div>
      <div class="banner ${st.production ? "banner-info" : "banner-warn"}">
        Auth Mode: <b>${st.production ? "PRODUCTION (fails closed)" : "DEVELOPMENT"}</b> | Email: ${st.email_configured ? "Ready" : "Not configured"} | SMS: ${st.sms_configured ? `Ready (${esc(st.sms_provider)})` : "Not configured"}
      </div>
      <div class="card">
        <h3>Optional Private Account</h3>
        <p class="kpi-lbl">Sign in or register when you want to store private farmer profiles, land parcels, and soil test histories.</p>
        <div class="btn-row"><button class="btn btn-primary" id="btn-open-auth">Sign in / Register</button></div>
      </div>
    `;
    document.getElementById("btn-open-auth").onclick = () => showAuthScreen();
    return;
  }
  el.innerHTML = `
    <h2 class="page-title">🔐 Account</h2>
    <div class="banner ${st.production ? "banner-ok" : "banner-warn"}">
      Mode: <b>${st.production ? "PRODUCTION (fails closed)" : "DEVELOPMENT"}</b> | Email: ${st.email_configured ? "Ready" : "Not configured"} | SMS: ${st.sms_configured ? `Ready (${esc(st.sms_provider)})` : "Not configured"}
    </div>
    <div class="card">
      <h3>${esc(STATE.account.full_name)}</h3>
      <p>${esc(STATE.account.email)}</p>
      <p class="kpi-lbl">This installation uses a shared farm workspace. Only share sign-in access with trusted operators.</p>
      <div class="btn-row"><button class="btn btn-danger" id="btn-sign-out">Sign out</button></div>
    </div>
  `;
  document.getElementById("btn-sign-out").onclick = async () => {
    await api("/api/auth/logout", { method: "POST" });
    window.location.reload();
  };
}

// ---- PWA Install Prompt & Service Worker ----
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  STATE.deferredInstall = e;
  const btn = document.getElementById("btn-install");
  btn.style.display = "inline-flex";
  btn.onclick = async () => {
    if (!STATE.deferredInstall) return;
    STATE.deferredInstall.prompt();
    await STATE.deferredInstall.userChoice;
    STATE.deferredInstall = null;
    btn.style.display = "none";
  };
});

async function showDemoBannerIfEnabled() {
  try {
    const status = await api("/api/auth/status");
    if (!status.demo_mode) return;
    const view = document.getElementById("view");
    const existing = document.getElementById("demo-mode-banner");
    if (existing) return;
    view.insertAdjacentHTML(
      "afterbegin",
      `<div id="demo-mode-banner" class="banner banner-warn">
        <strong>Major-project demonstration mode</strong>
        <br />Use sample or manually entered data only. Models and farming advice are not field-validated.
      </div>`
    );
  } catch {
    // The application can continue without the demonstration banner.
  }
}

async function boot() {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      showToast("Offline app shell could not be installed. The app remains available online.", "warn");
    });
  }
  try {
    const session = await api("/api/auth/me");
    STATE.account = session.account;
    await showDemoBannerIfEnabled();
  } catch (error) {
    if (error.status === 401) {
      // Open public farming tools directly without forcing a login wall
      STATE.account = null;
    } else {
      document.getElementById("view").innerHTML = `
        <div class="card">
          <h2 class="page-title">Could not connect to Agripilot</h2>
          <p>${esc(error.message)}</p>
          <button class="btn btn-primary" onclick="window.location.reload()">Try again</button>
        </div>
      `;
      return;
    }
  }
  try {
    STATE.languages = await api("/api/languages");
    const lsel = document.getElementById("lang-select");
    lsel.innerHTML = STATE.languages.map((l) => `<option value="${esc(l.code)}" ${l.code === STATE.lang ? "selected" : ""}>${esc(l.native)} — ${esc(l.english)}</option>`).join("");
    lsel.onchange = () => loadLanguage(lsel.value);
    await refreshContext();
    await loadLanguage(STATE.lang);
  } catch (error) {
    document.getElementById("view").innerHTML = `
      <div class="card">
        <h2 class="page-title">Agripilot could not load</h2>
        <p>${esc(error.message)}</p>
        <button class="btn btn-primary" onclick="window.location.reload()">Try again</button>
      </div>
    `;
  }
}

boot();
