import "./styles/main.scss";

const THEME_KEY = "GF-PMTT-theme";
const LIGHT_THEME = "light";
const DARK_THEME = "dark";

function preferredTheme() {
  const savedTheme = window.localStorage.getItem(THEME_KEY);
  if ([LIGHT_THEME, DARK_THEME].includes(savedTheme)) {
    return savedTheme;
  }

  return window.matchMedia("(prefers-color-scheme: dark)").matches ? DARK_THEME : LIGHT_THEME;
}

function applyTheme(theme) {
  const toggle = document.querySelector("[data-theme-toggle]");
  const isDark = theme === DARK_THEME;

  document.documentElement.dataset.bsTheme = theme;
  if (toggle) {
    toggle.setAttribute("aria-pressed", String(isDark));
    toggle.setAttribute("aria-label", isDark ? "Switch to light theme" : "Switch to dark theme");
  }
}

function initializeTheme() {
  const toggle = document.querySelector("[data-theme-toggle]");
  applyTheme(preferredTheme());

  toggle?.addEventListener("click", () => {
    const nextTheme =
      document.documentElement.dataset.bsTheme === DARK_THEME ? LIGHT_THEME : DARK_THEME;
    window.localStorage.setItem(THEME_KEY, nextTheme);
    applyTheme(nextTheme);
  });
}

initializeTheme();

const sharedFilters = document.querySelector("[data-shared-filters]");
if (sharedFilters) {
  document.addEventListener("pointerdown", (event) => {
    if (!sharedFilters.contains(event.target)) sharedFilters.open = false;
  });
  sharedFilters.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && sharedFilters.open) {
      sharedFilters.open = false;
      sharedFilters.querySelector("summary").focus();
    }
  });
}

function initializePurposeHierarchy() {
  const levelOne = document.querySelector("#purpose1");
  const levelTwo = document.querySelector("[data-purpose2]");
  const source = document.querySelector("#purpose-data");
  if (!levelOne || !levelTwo || !source) return;

  const hierarchy = JSON.parse(source.textContent);
  function render() {
    const choices = hierarchy[levelOne.value] || [];
    levelTwo.replaceChildren(new Option("Select purpose", ""));
    choices.forEach((choice) => levelTwo.add(new Option(choice, choice)));
    const selected = levelTwo.dataset.selected || "";
    if (choices.includes(selected)) levelTwo.value = selected;
  }

  levelOne.addEventListener("change", () => {
    levelTwo.dataset.selected = "";
    render();
  });
  render();
}

initializePurposeHierarchy();

const LOCAL_ACTIVITY_KEY = "GF-PMTT-local-activities";

function getLocalActivities() {
  try {
    const value = JSON.parse(window.localStorage.getItem(LOCAL_ACTIVITY_KEY) || "[]");
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
}

function persistCreatedActivity() {
  const source = document.querySelector("#created-activity-data");
  if (!source) return;
  const activity = JSON.parse(source.textContent);
  const activities = getLocalActivities();
  const existing = activities.findIndex((item) => item.id === activity.id);
  if (existing < 0) activities.push(activity);
  else activities[existing] = activity;
  window.localStorage.setItem(LOCAL_ACTIVITY_KEY, JSON.stringify(activities));
}

persistCreatedActivity();

async function syncLocalActivities() {
  const activities = getLocalActivities();
  if (!activities.length) return;
  await fetch("/pmt/api/local-activities", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ activities }),
  }).catch(() => undefined);
}

syncLocalActivities();

function initializePortfolioDashboard() {
  const source = document.querySelector("#portfolio-dashboard-data");
  if (!source) return;

  const activities = JSON.parse(source.textContent);
  const pieColors = ["#11497b", "#47a6ff", "#4aa22c", "#f6aa33", "#e33353", "#bfd3e3"];

  function counts(field) {
    const result = {};
    activities.forEach((activity) => {
      const value = activity[field] || "Unknown";
      result[value] = (result[value] || 0) + 1;
    });
    return result;
  }

  function drawPie(pie, legend, data, onSliceClick) {
    const entries = Object.entries(data);
    const total = entries.reduce((sum, entry) => sum + entry[1], 0);
    let position = 0;
    const segments = entries.map((entry, index) => {
      const start = position;
      position += total ? (entry[1] / total) * 360 : 0;
      return `${pieColors[index % pieColors.length]} ${start}deg ${position}deg`;
    });
    pie.style.background = segments.length ? `conic-gradient(${segments.join(",")})` : "#e9f1f7";
    legend.replaceChildren();
    entries.forEach(([label, count], index) => {
      const item = document.createElement("button");
      item.type = "button";
      item.className = "pmt-pie-legend-item";
      item.innerHTML = `<span style="background:${pieColors[index % pieColors.length]}"></span><b>${label}</b><strong>${count}</strong>`;
      item.addEventListener("click", () => onSliceClick?.(label));
      legend.append(item);
    });
  }

  const functionPie = document.querySelector('[data-pie="function"]');
  const functionLegend = document.querySelector('[data-legend="function"]');
  if (functionPie && functionLegend)
    drawPie(functionPie, functionLegend, counts("initiating_function"));

  const purposePie = document.querySelector('[data-pie="purpose"]');
  const purposeLegend = document.querySelector('[data-legend="purpose"]');
  const purposeBack = document.querySelector(".pmt-pie-back");
  let selectedPurpose = "";

  function renderPurposePie() {
    const data = {};
    activities.forEach((activity) => {
      const value = selectedPurpose
        ? activity.purpose_level_1 === selectedPurpose
          ? activity.purpose_level_2 || "Unknown"
          : null
        : activity.purpose_level_1 || "Unknown";
      if (value) data[value] = (data[value] || 0) + 1;
    });
    drawPie(purposePie, purposeLegend, data, (label) => {
      if (!selectedPurpose) {
        selectedPurpose = label;
        purposeBack.hidden = false;
        renderPurposePie();
      }
    });
  }

  purposeBack?.addEventListener("click", () => {
    selectedPurpose = "";
    purposeBack.hidden = true;
    renderPurposePie();
  });
  if (purposePie && purposeLegend) renderPurposePie();

  const metric = document.querySelector("#financialMetric");
  const group = document.querySelector("#financialGroup");
  const from = document.querySelector("#financialFrom");
  const to = document.querySelector("#financialTo");
  const bars = document.querySelector("#financialBars");

  function renderFinancial() {
    if (!bars || !metric || !group) return;
    const totals = {};
    activities.forEach((activity) => {
      const value = {
        saving: activity.estimated_saving_runrate,
        capex: activity.capex,
        opex: activity.opex,
        revenue: activity.revenue_impacted,
      }[metric.value];
      if (value === null || value === undefined || value === "") return;

      const impactMonth = String(activity.financial_impact_date || "").slice(0, 7);
      if (from?.value && impactMonth && impactMonth < from.value) return;
      if (to?.value && impactMonth && impactMonth > to.value) return;

      let label = "Unknown";
      if (group.value === "year") label = impactMonth.slice(0, 4) || "Unknown";
      if (group.value === "month") label = impactMonth || "Unknown";
      if (group.value === "division") label = activity.divisions_involved?.join(", ") || "Unknown";
      if (group.value === "function") label = activity.initiating_function || "Unknown";
      totals[label] = (totals[label] || 0) + Number(value);
    });

    const entries = Object.entries(totals).sort((a, b) => b[1] - a[1]);
    const max = Math.max(...entries.map((entry) => entry[1]), 1);
    bars.innerHTML = entries
      .map(
        ([label, value]) =>
          `<div class="pmt-financial-bar"><span>${label}</span><div><i style="width:${(value / max) * 100}%"></i></div><strong>${value.toLocaleString()}</strong></div>`,
      )
      .join("");
  }

  [metric, group, from, to].forEach((element) =>
    element?.addEventListener("change", renderFinancial),
  );
  renderFinancial();
}

initializePortfolioDashboard();

function initializeFormFilters() {
  const group = document.querySelector("#formGroupFilter");
  const requirement = document.querySelector("#formRequirementFilter");
  const form = document.querySelector(".pmt-form");
  if (!group || !requirement || !form) return;

  const phases = ["IL1.1", "IL1.2", "IL1.3", "IL2", "IL3", "IL4", "IL5"];
  const currentPhase = phases.indexOf(form.dataset.lifecycle);
  form.querySelectorAll(".pmt-data-field").forEach((field) => {
    const lockPhase = phases.indexOf(field.dataset.lockFrom);
    if (form.dataset.mode !== "edit" || lockPhase < 0 || currentPhase < lockPhase) return;
    field.querySelectorAll("input, select, textarea").forEach((control) => {
      if (control.name && (control.type !== "checkbox" || control.checked)) {
        const hidden = document.createElement("input");
        hidden.type = "hidden";
        hidden.name = control.name;
        hidden.value = control.value;
        form.append(hidden);
      }
      control.disabled = true;
    });
  });

  function render() {
    const conditions = {
      complex: form.querySelector("#complexity")?.value === "Complex",
      "cost-out": form.querySelector("#purpose1")?.value === "Cost-out",
      purchasing: form.querySelector("#function")?.value === "Purchasing",
      capex: Number(form.querySelector("#capex")?.value || 0) !== 0,
    };
    document.querySelectorAll(".pmt-form fieldset").forEach((fieldset) => {
      const legend = fieldset.querySelector("legend")?.textContent?.trim() || "";
      fieldset.hidden = Boolean(group.value && legend !== group.value);
      fieldset.querySelectorAll(".pmt-data-field").forEach((field) => {
        const requiredPhase = phases.indexOf(field.dataset.requiredFrom);
        const required =
          requiredPhase >= 0 &&
          currentPhase >= requiredPhase &&
          (!field.dataset.requiredIf || conditions[field.dataset.requiredIf]);
        const marker = field.querySelector(".field-required");
        if (marker) marker.hidden = !required;
        field.querySelectorAll("input, select, textarea").forEach((control) => {
          if (control.type !== "checkbox") control.setAttribute("aria-required", String(required));
        });
        field.hidden = Boolean(
          requirement.value && (requirement.value === "required") !== Boolean(required),
        );
      });
    });
  }

  group.addEventListener("change", render);
  requirement.addEventListener("change", render);
  form.addEventListener("change", render);
  render();
}

initializeFormFilters();

const whereUsedForm = document.querySelector('form[action="/pmt/where-used"]');
whereUsedForm?.addEventListener("submit", () => {
  const input = whereUsedForm.querySelector("#activity_id");
  const requests = JSON.parse(window.localStorage.getItem("GF-PMTT-analysis-requests") || "[]");
  requests.push({ id: input?.value || "", started_at: new Date().toISOString() });
  window.localStorage.setItem("GF-PMTT-analysis-requests", JSON.stringify(requests));
});
