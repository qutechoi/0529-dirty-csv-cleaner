const form = document.querySelector("#upload-form");
const fileInput = document.querySelector("#csv-file");
const fileName = document.querySelector("#file-name");
const analyzeButton = document.querySelector("#analyze-button");
const applyButton = document.querySelector("#apply-button");
const statusEl = document.querySelector("#status");
const analysis = document.querySelector("#analysis");
const results = document.querySelector("#results");
const profileReport = document.querySelector("#profile-report");
const resultReport = document.querySelector("#result-report");
const planSteps = document.querySelector("#plan-steps");
const planSummary = document.querySelector("#plan-summary");
const qualityBefore = document.querySelector("#quality-before");
const qualityAfter = document.querySelector("#quality-after");
const changeSummary = document.querySelector("#change-summary");
const table = document.querySelector("#preview-table");
const downloadCsvButton = document.querySelector("#download-csv-button");
const downloadRecipeButton = document.querySelector("#download-recipe-button");

let sourceCsv = "";
let plan = null;
let cleanedCsv = "";
let recipe = null;

fileInput.addEventListener("change", () => {
  fileName.textContent = fileInput.files[0]?.name || "No file selected";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) return setStatus("Choose a CSV file first.", "error");
  if (!file.name.toLowerCase().endsWith(".csv")) return setStatus("Please upload a .csv file.", "error");

  const formData = new FormData();
  formData.append("file", file);

  analyzeButton.disabled = true;
  analysis.hidden = true;
  results.hidden = true;
  setStatus("Agent is profiling the dataset…", "");

  try {
    const response = await fetch("/api/analyze", { method: "POST", body: formData });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "CSV analysis failed.");

    sourceCsv = payload.source_csv;
    plan = payload.plan;
    renderAnalysis(payload);
    analysis.hidden = false;
    setStatus("Analysis complete. Review the plan before applying it.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    analyzeButton.disabled = false;
  }
});

applyButton.addEventListener("click", async () => {
  if (!plan || !sourceCsv) return;
  const steps = plan.steps.map((step) => ({
    ...step,
    enabled: document.querySelector(`#step-${cssEscape(step.id)}`)?.checked ?? true,
  }));

  applyButton.disabled = true;
  setStatus("Applying selected deterministic recipe steps…", "");

  try {
    const response = await fetch("/api/apply-plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ csv: sourceCsv, steps }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Could not apply cleaning plan.");

    cleanedCsv = payload.csv;
    recipe = payload.recipe;
    renderResult(payload);
    results.hidden = false;
    setStatus("Cleaning complete. Download cleaned.csv or the reusable recipe.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    applyButton.disabled = false;
  }
});

downloadCsvButton.addEventListener("click", () => downloadText("cleaned.csv", cleanedCsv, "text/csv;charset=utf-8"));
downloadRecipeButton.addEventListener("click", () => downloadText("recipe.json", JSON.stringify(recipe, null, 2), "application/json;charset=utf-8"));

function renderAnalysis(payload) {
  qualityBefore.textContent = `${payload.quality.before}/100`;
  planSummary.textContent = payload.plan.summary;
  profileReport.innerHTML = renderMetrics([
    ["Rows", payload.profile.row_count],
    ["Columns", payload.profile.column_count],
    ["Duplicates", payload.profile.duplicate_row_count],
    ["Empty rows", payload.profile.empty_row_count],
    ["Empty columns", payload.profile.empty_column_count],
    ["Whitespace cells", payload.profile.whitespace_cell_count],
    ["Issues", payload.profile.issues.length],
    ["Encoding", payload.profile.input_encoding],
  ]);
  planSteps.innerHTML = payload.plan.steps.map(renderStep).join("") || "<p>No cleanup steps needed.</p>";
}

function renderStep(step, index) {
  return `
    <label class="step-card" for="step-${escapeHtml(step.id)}">
      <input id="step-${escapeHtml(step.id)}" type="checkbox" checked />
      <span class="step-index">${index + 1}</span>
      <span>
        <strong>${escapeHtml(step.title)}</strong>
        <small>${escapeHtml(step.reason)}</small>
        <code>${escapeHtml(step.op)}</code>
      </span>
    </label>
  `;
}

function renderResult(payload) {
  qualityAfter.textContent = `${payload.report.quality_after}/100`;
  changeSummary.textContent = [
    `${payload.report.steps_applied.length} steps applied`,
    `${payload.report.empty_rows_removed} empty rows removed`,
    `${payload.report.empty_columns_removed} empty columns removed`,
    `${payload.report.duplicate_rows_removed} duplicates removed`,
  ].join(" · ");
  resultReport.innerHTML = renderMetrics([
    ["Original rows", payload.report.original_rows],
    ["Cleaned rows", payload.report.cleaned_rows],
    ["Original columns", payload.report.original_columns],
    ["Cleaned columns", payload.report.cleaned_columns],
    ["Empty rows removed", payload.report.empty_rows_removed],
    ["Empty columns removed", payload.report.empty_columns_removed],
    ["Duplicates removed", payload.report.duplicate_rows_removed],
    ["Steps applied", payload.report.steps_applied.length],
  ]);
  renderTable(payload.columns, payload.preview);
}

function renderMetrics(metrics) {
  return metrics.map(([label, value]) => `<div class="metric"><span>${escapeHtml(label)}</span><strong>${escapeHtml(String(value))}</strong></div>`).join("");
}

function renderTable(columns, rows) {
  const head = `<thead><tr>${columns.map((column) => `<th>${escapeHtml(column)}</th>`).join("")}</tr></thead>`;
  const bodyRows = rows.length
    ? rows.map((row) => `<tr>${columns.map((column) => `<td>${escapeHtml(displayValue(row[column]))}</td>`).join("")}</tr>`).join("")
    : `<tr><td colspan="${columns.length || 1}">No rows after cleaning.</td></tr>`;
  table.innerHTML = `${head}<tbody>${bodyRows}</tbody>`;
}

function downloadText(filename, text, type) {
  if (!text) return;
  const blob = new Blob([text], { type });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function setStatus(message, kind) {
  statusEl.textContent = message;
  statusEl.className = kind ? `status ${kind}` : "status";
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

function cssEscape(value) {
  if (window.CSS && CSS.escape) return CSS.escape(value);
  return value.replace(/[^a-zA-Z0-9_-]/g, "\\$&");
}
