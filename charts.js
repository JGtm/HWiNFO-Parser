/**
 * Chart rendering module.
 * Handles temperature time-series and fan curve visualization.
 * Uses Chart.js loaded from CDN.
 */

import { t } from "./i18n.js";

let _tempChart = null;
let _curveChart = null;

const COLORS = {
  cpu: "#e05a2b",
  gpu: "#4f9cf9",
  gpu_hotspot: "#f7c94b",
};

/**
 * Render temperature time-series chart.
 * @param {string} canvasId
 * @param {object} series - { cpu_temp: {values, timestamps}, gpu_temp: {...}, ... }
 */
function renderTempChart(canvasId, series) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  if (_tempChart) {
    _tempChart.destroy();
    _tempChart = null;
  }

  const datasets = [];

  if (series.cpu_temp?.values?.length) {
    datasets.push({
      label: "CPU",
      data: _downsample(series.cpu_temp.values, 400),
      borderColor: COLORS.cpu,
      backgroundColor: COLORS.cpu + "22",
      fill: false,
      tension: 0.3,
      pointRadius: 0,
      borderWidth: 2,
    });
  }

  if (series.gpu_temp?.values?.length) {
    datasets.push({
      label: "GPU",
      data: _downsample(series.gpu_temp.values, 400),
      borderColor: COLORS.gpu,
      backgroundColor: COLORS.gpu + "22",
      fill: false,
      tension: 0.3,
      pointRadius: 0,
      borderWidth: 2,
    });
  }

  if (series.gpu_hotspot?.values?.length) {
    datasets.push({
      label: "GPU Hotspot",
      data: _downsample(series.gpu_hotspot.values, 400),
      borderColor: COLORS.gpu_hotspot,
      backgroundColor: COLORS.gpu_hotspot + "22",
      fill: false,
      tension: 0.3,
      pointRadius: 0,
      borderWidth: 1.5,
      borderDash: [4, 3],
    });
  }

  if (!datasets.length) return;

  _tempChart = new Chart(ctx, {
    type: "line",
    data: { datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          labels: { color: "#c8cdd6", font: { family: "monospace" } },
        },
        tooltip: {
          callbacks: {
            label: (ctx) => ` ${ctx.dataset.label}: ${ctx.parsed.y.toFixed(1)}°C`,
          },
        },
      },
      scales: {
        x: {
          type: "linear",
          title: { display: false },
          ticks: { color: "#6b7385", maxTicksLimit: 8 },
          grid: { color: "#2a2d35" },
        },
        y: {
          title: { display: true, text: "°C", color: "#6b7385" },
          ticks: { color: "#6b7385" },
          grid: { color: "#2a2d35" },
          min: 20,
        },
      },
    },
  });
}

/**
 * Render the recommended fan curve chart.
 * @param {string} canvasId
 * @param {Array<{temp_c, fan_pct, label_key}>} curvePoints
 */
function renderCurveChart(canvasId, curvePoints) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  if (_curveChart) {
    _curveChart.destroy();
    _curveChart = null;
  }

  const data = curvePoints.map((p) => ({ x: p.temp_c, y: p.fan_pct }));

  _curveChart = new Chart(ctx, {
    type: "line",
    data: {
      datasets: [
        {
          label: t("section.curve"),
          data,
          borderColor: "#4f9cf9",
          backgroundColor: "#4f9cf922",
          fill: true,
          tension: 0.2,
          pointRadius: 5,
          pointBackgroundColor: "#4f9cf9",
          borderWidth: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => ` ${ctx.parsed.y}% @ ${ctx.parsed.x}°C`,
          },
        },
      },
      scales: {
        x: {
          type: "linear",
          title: { display: true, text: "°C", color: "#6b7385" },
          ticks: { color: "#6b7385" },
          grid: { color: "#2a2d35" },
          min: 0,
          max: 100,
        },
        y: {
          title: { display: true, text: "%", color: "#6b7385" },
          ticks: { color: "#6b7385" },
          grid: { color: "#2a2d35" },
          min: 0,
          max: 100,
        },
      },
    },
  });
}

/** Downsample an array to at most maxPoints entries. */
function _downsample(arr, maxPoints) {
  if (arr.length <= maxPoints) return arr.map((v, i) => ({ x: i, y: v }));
  const step = Math.ceil(arr.length / maxPoints);
  return arr.filter((_, i) => i % step === 0).map((v, i) => ({ x: i * step, y: v }));
}

export { renderTempChart, renderCurveChart };
