const form = document.querySelector("#upload-form");
const fileInput = document.querySelector("#csv-file");
const fileName = document.querySelector("#file-name");
const cleanButton = document.querySelector("#clean-button");
const statusEl = document.querySelector("#status");
const results = document.querySelector("#results");
const reportEl = document.querySelector("#report");
const table = document.querySelector("#preview-table");
const downloadButton = document.querySelector("#download-button");

let cleanedCsv = "";

fileInput.addEventListener("change", () => {
  fileName.textContent = fileInput.files[0]?.name || "No file selected";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) {
    setStatus("Choose a CSV file first.", "error");
    return;
  }
  if (!file.name.toLowerCase().endsWith(".csv")) {
    setStatus("Please upload a .csv file.", "error");
    return;
  }

  const formData = new FormData();
  formData.append("file", file);

  cleanButton.disabled = true;
  setStatus("Cleaning CSV…", "");
  results.hidden = true;

  try {
    const response = await fetch("/api/clean", {
      method: "POST",
      body: formData,
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "CSV cleanup failed.");
    }

    cleanedCsv = payload.csv;
    renderReport(payload.report);
    renderTable(payload.columns, payload.preview);
    results.hidden = false;
    setStatus("CSV cleaned successfully.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    cleanButton.disabled = false;
  }
});

downloadButton.addEventListener("click", () => {
  if (!cleanedCsv) return;
  const blob = new Blob([cleanedCsv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "cleaned.csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
});

function setStatus(message, kind) {
  statusEl.textContent = message;
  statusEl.className = kind ? `status ${kind}` : "status";
}

function renderReport(report) {
  const metrics = [
    ["Original rows", report.original_rows],
    ["Cleaned rows", report.cleaned_rows],
    ["Original columns", report.original_columns],
    ["Cleaned columns", report.cleaned_columns],
    ["Empty rows removed", report.empty_rows_removed],
    ["Empty columns removed", report.empty_columns_removed],
    ["Duplicates removed", report.duplicate_rows_removed],
    ["Input encoding", report.input_encoding],
  ];

  reportEl.innerHTML = metrics
    .map(([label, value]) => `<div class="metric"><span>${escapeHtml(label)}</span><strong>${escapeHtml(String(value))}</strong></div>`)
    .join("");
}

function renderTable(columns, rows) {
  const head = `<thead><tr>${columns.map((column) => `<th>${escapeHtml(column)}</th>`).join("")}</tr></thead>`;
  const bodyRows = rows.length
    ? rows.map((row) => `<tr>${columns.map((column) => `<td>${escapeHtml(displayValue(row[column]))}</td>`).join("")}</tr>`).join("")
    : `<tr><td colspan="${columns.length || 1}">No rows after cleaning.</td></tr>`;
  table.innerHTML = `${head}<tbody>${bodyRows}</tbody>`;
}

function displayValue(value) {
  if (value === null || value === undefined) return "";
  return String(value);
}

function escapeHtml(value) {
  return value.replace(/[&<>'"]/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    "'": "&#39;",
    '"': "&quot;",
  })[char]);
}
