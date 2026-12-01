"use strict";

const $ = (id) => document.getElementById(id);
let token = localStorage.getItem("app_token") || "";
let pollTimer = null;

function showToast(message, isError = false) {
  const toast = $("toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => toast.classList.add("hidden"), 4000);
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...options.headers };
  if (token) headers["Authorization"] = "Bearer " + token;
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401) {
    const used = await response.clone().json().catch(() => ({}));
    if (used.detail && used.detail.includes("Mot de passe")) {
      localStorage.removeItem("app_token");
      token = "";
      $("login-overlay").classList.remove("hidden");
    }
    throw new Error(used.detail || "Non autorisé");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Erreur " + response.status);
  return data;
}

function fmt(value, suffix = "") {
  return value === null || value === undefined ? "--" + suffix : value + suffix;
}

function setChip(id, text, cls) {
  const chip = $(id);
  chip.textContent = text;
  chip.className = "chip" + (cls ? " " + cls : "");
}

function renderStatus(s) {
  $("car-model").textContent = s.model || "Nissan Leaf";
  $("demo-badge").classList.toggle("hidden", !s.demo);

  const level = s.battery_level;
  $("battery-level").textContent = level === null ? "--%" : level + "%";
  const offset = 326.7 * (1 - (level ?? 0) / 100);
  $("gauge-arc").style.strokeDashoffset = offset;

  $("range-off").textContent = fmt(s.range_hvac_off, " km");
  $("range-on").textContent = s.range_hvac_on === null ? "-- km" : s.range_hvac_on + " km";

  if (s.plugged_in) {
    setChip("plug-chip", "🔌 Branchée", "on");
    setChip("charge-chip", s.charging ? "⚡ En charge" : "En pause", s.charging ? "on" : "");
  } else {
    setChip("plug-chip", "Débranchée", "warn");
    setChip("charge-chip", "—", "");
  }

  const on = !!s.hvac_status;
  const label = $("climate-state-label");
  label.textContent = on ? "Allumée" : "Éteinte";
  label.className = "state " + (on ? "on" : "off");
  $("temp-interior").textContent = fmt(s.internal_temperature, "°C");
  $("temp-exterior").textContent = fmt(s.external_temperature, "°C");
  if (s.next_target_temperature !== null && s.next_target_temperature !== undefined) {
    $("target-temp").value = s.next_target_temperature;
  }
  $("target-value").textContent = $("target-temp").value + " °C";

  const next = $("hvac-next");
  if (s.next_hvac_start) {
    const when = new Date(s.next_hvac_start);
    next.textContent = "Prochain démarrage programmé : " + when.toLocaleString("fr-FR");
    next.classList.remove("hidden");
  } else {
    next.classList.add("hidden");
  }

  if (s.last_updated) {
    const when = new Date(s.last_updated);
    $("last-updated").textContent = "Dernière mise à jour : " + when.toLocaleString("fr-FR");
  }

  schedulePoll(on ? 10000 : 30000);
}

function schedulePoll(ms) {
  clearTimeout(pollTimer);
  pollTimer = setTimeout(refreshStatus, ms);
}

async function refreshStatus() {
  try {
    renderStatus(await api("/api/status"));
  } catch (error) {
    if ($("login-overlay").classList.contains("hidden")) {
      showToast(error.message, true);
    }
    schedulePoll(30000);
  }
}

function withButton(button, action) {
  return async () => {
    button.disabled = true;
    try {
      await action();
    } catch (error) {
      showToast(error.message, true);
    } finally {
      button.disabled = false;
    }
  };
}

$("btn-start").addEventListener("click", withButton($("btn-start"), async () => {
  const temperature = parseInt($("target-temp").value, 10);
  await api("/api/climate/start", { method: "POST", body: JSON.stringify({ temperature }) });
  showToast("Climatisation démarrée à " + temperature + " °C");
  setTimeout(refreshStatus, 3000);
  schedulePoll(10000);
}));

$("btn-stop").addEventListener("click", withButton($("btn-stop"), async () => {
  await api("/api/climate/stop", { method: "POST" });
  showToast("Climatisation arrêtée");
  refreshStatus();
}));

$("btn-fetch").addEventListener("click", withButton($("btn-fetch"), async () => {
  showToast("Interrogation de Nissan…");
  renderStatus(await api("/api/refresh"));
  showToast("Données actualisées");
}));

$("btn-wake").addEventListener("click", withButton($("btn-wake"), async () => {
  showToast("Réveil de la voiture (jusqu'à 1 minute)…");
  renderStatus(await api("/api/refresh"));
  showToast("Voiture réveillée, données à jour");
}));

$("target-temp").addEventListener("input", () => {
  $("target-value").textContent = $("target-temp").value + " °C";
});

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const password = $("login-password").value;
  try {
    const result = await api("/api/login", {
      method: "POST",
      body: JSON.stringify({ password }),
    });
    if (result.token) {
      token = result.token;
      localStorage.setItem("app_token", token);
    }
    $("login-overlay").classList.add("hidden");
    $("login-error").classList.add("hidden");
    refreshStatus();
  } catch {
    $("login-error").classList.remove("hidden");
  }
});

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

(async () => {
  try {
    const health = await fetch("/api/health").then((r) => r.json());
    if (health.demo) {
      $("demo-badge").classList.remove("hidden");
    }
  } catch {}
  refreshStatus();
})();
