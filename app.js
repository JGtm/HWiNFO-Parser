/**
 * Main app module.
 * Handles UI state, API calls, and wiring between modules.
 */

import { loadLocale, t, currentLocale } from "./i18n.js";
import { renderTempChart, renderCurveChart } from "./charts.js";

const API_BASE = "http://localhost:8000";

// ── State ──────────────────────────────────────────────────────────────────

let _profiles = {};
let _lastReport = null;
let _lastFile = null;

// ── Boot ───────────────────────────────────────────────────────────────────

async function boot() {
  const savedLocale = localStorage.getItem("locale") || "fr";
  await loadLocale(savedLocale);
  applyLocale();
  await fetchProfiles();
  bindEvents();
}

// ── Locale ─────────────────────────────────────────────────────────────────

function applyLocale() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });
  document.title = t("app.title");
}

// ── Profiles ────────────────────────────────────────────────────────────────

async function fetchProfiles() {
  try {
    const res = await fetch(`${API_BASE}/api/profiles`);
    _profiles = await res.json();
    populateProfileSelects();
  } catch (e) {
    console.warn("Could not fetch profiles:", e);
  }
}

function populateProfileSelects() {
  const cpuSelect = document.getElementById("cpu-profile");
  const gpuSelect = document.getElementById("gpu-profile");

  for (const [key, info] of Object.entries(_profiles)) {
    const opt = new Option(info.name, key);
    if (info.type === "cpu") cpuSelect.appendChild(opt);
    else gpuSelect.appendChild(opt);
  }

  cpuSelect.value = "amd_ryzen7_9850x3d";
  gpuSelect.value = "nvidia_rtx4080_super";
}

// ── Events ──────────────────────────────────────────────────────────────────

function bindEvents() {
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("file-input");
  const localeToggle = document.getElementById("locale-toggle");
  const exportBtn = document.getElementById("export-btn");

  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("drag-over");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("drag-over"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("drag-over");
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  });

  fileInput.addEventListener("change", () => {
    if (fileInput.files[0]) handleFile(fileInput.files[0]);
  });

  localeToggle.addEventListener("click", async () => {
    const next = currentLocale() === "fr" ? "en" : "fr";
    localStorage.setItem("locale", next);
    await loadLocale(next);
    applyLocale();
    localeToggle.textContent = next === "fr" ? "EN" : "FR";
    if (_lastReport) renderReport(_lastReport);
  });

  exportBtn.addEventListener("click", () => {
    if (_lastFile) exportFanControl(_lastFile);
  });
}

// ── Upload & Analysis ────────────────────────────────────────────────────────

async function handleFile(file) {
  if (!file.filename && !file.name.endsWith(".csv")) {
    showError(t("error.upload"));
    return;
  }
  _lastFile = file;

  setLoading(true);
  hideError();

  const cpuProfile = document.getElementById("cpu-profile").value;
  const gpuProfile = document.getElementById("gpu-profile").value;

  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(
      `${API_BASE}/api/analyze?cpu_profile=${cpuProfile}&gpu_profile=${gpuProfile}`,
      { method: "POST", body: formData }
    );

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || t("error.parse"));
    }

    const report = await res.json();
    _lastReport = report;
    renderReport(report);
  } catch (e) {
    showError(e.message || t("error.upload"));
  } finally {
    setLoading(false);
  }
}

// ── Export ───────────────────────────────────────────────────────────────────

async function exportFanControl(file) {
  const exportBtn = document.getElementById("export-btn");
  exportBtn.disabled = true;

  const cpuProfile = document.getElementById("cpu-profile").value;
  const gpuProfile = document.getElementById("gpu-profile").value;

  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(
      `${API_BASE}/api/export-fancontrol?cpu_profile=${cpuProfile}&gpu_profile=${gpuProfile}`,
      { method: "POST", body: formData }
    );
    if (!res.ok) throw new Error(t("error.upload"));

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "fancontrol_silence_profile.json";
    a.click();
    URL.revokeObjectURL(url);
  } catch (e) {
    showError(e.message);
  } finally {
    exportBtn.disabled = false;
  }
}

// ── Rendering ────────────────────────────────────────────────────────────────

function renderReport(report) {
  document.getElementById("results").hidden = false;
  document.getElementById("results").scrollIntoView({ behavior: "smooth" });

  renderSummary(report);
  renderInsights(report.insights);
  renderCurveTable(report.recommended_curve);
  renderTempChart("temp-chart", report.series);
  renderCurveChart("curve-chart", report.recommended_curve);
}

function renderSummary(report) {
  const grid = document.getElementById("summary-grid");
  grid.innerHTML = "";

  const fmt = (v) => (v != null ? `${v.toFixed(1)}${t("unit.celsius")}` : "—");
  const fmtPct = (v) => (v != null ? `${v.toFixed(1)}${t("unit.percent")}` : "—");

  const stats = [
    { key: "stat.cpu_p50", value: fmt(report.cpu?.p50), accent: false },
    { key: "stat.cpu_p75", value: fmt(report.cpu?.p75), accent: false },
    { key: "stat.cpu_p95", value: fmt(report.cpu?.p95), accent: true },
    { key: "stat.cpu_max", value: fmt(report.cpu?.max), accent: true },
    { key: "stat.gpu_p50", value: fmt(report.gpu?.p50), accent: false },
    { key: "stat.gpu_p75", value: fmt(report.gpu?.p75), accent: false },
    { key: "stat.gpu_p95", value: fmt(report.gpu?.p95), accent: true },
    { key: "stat.gpu_hotspot", value: fmt(report.gpu?.hotspot_max), accent: true },
    { key: "stat.gpu_0db", value: fmtPct(report.gpu?.fan_stopped_pct), accent: false },
    { key: "stat.samples", value: report.sample_count ?? "—", accent: false },
  ];

  for (const stat of stats) {
    const card = document.createElement("div");
    card.className = `stat-card${stat.accent ? " accent" : ""}`;
    card.innerHTML = `
      <div class="stat-label">${t(stat.key)}</div>
      <div class="stat-value">${stat.value}</div>
    `;
    grid.appendChild(card);
  }
}

function renderInsights(insights) {
  const list = document.getElementById("insights-list");
  list.innerHTML = "";

  for (const ins of insights) {
    const item = document.createElement("div");
    item.className = `insight insight--${ins.severity}`;

    const icon = t(`severity.${ins.severity}`);
    const msg = t(ins.message_key, ins.message_params);

    item.innerHTML = `<span class="insight-icon">${icon}</span><span>${msg}</span>`;
    list.appendChild(item);
  }
}

function renderCurveTable(curve) {
  const tbody = document.getElementById("curve-tbody");
  tbody.innerHTML = "";

  for (const pt of curve) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${pt.temp_c}${t("unit.celsius")}</td>
      <td>${pt.fan_pct}${t("unit.percent")}</td>
      <td>${t(pt.label_key)}</td>
    `;
    tbody.appendChild(tr);
  }
}

// ── UI Helpers ───────────────────────────────────────────────────────────────

function setLoading(loading) {
  const btn = document.getElementById("dropzone");
  const label = document.getElementById("upload-label");
  btn.classList.toggle("loading", loading);
  label.textContent = loading ? t("upload.analyzing") : t("upload.label");
}

function showError(msg) {
  const el = document.getElementById("error-box");
  el.textContent = msg;
  el.hidden = false;
}

function hideError() {
  document.getElementById("error-box").hidden = true;
}

// ── Start ────────────────────────────────────────────────────────────────────

boot();
