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

function initializeActivityDialog() {
  const dialog = document.querySelector("[data-activity-dialog]");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const close = dialog.querySelector("[data-activity-dialog-close]");
  const title = dialog.querySelector("#activity-dialog-title");
  const content = dialog.querySelector("[data-activity-dialog-content]");
  const status = dialog.querySelector("[data-activity-dialog-status]");
  const fallback = dialog.querySelector("[data-activity-dialog-fallback]");
  let pending;
  let opener;

  document.querySelectorAll(".pmt-activity-link").forEach((link) => {
    link.addEventListener("click", async (event) => {
      if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.ctrlKey ||
        event.metaKey ||
        event.shiftKey ||
        event.altKey
      )
        return;
      event.preventDefault();
      pending?.abort();
      const request = new AbortController();
      pending = request;
      opener = link;
      content.replaceChildren();
      title.textContent = link.textContent.trim();
      status.textContent = "Loading activity details...";
      fallback.hidden = true;
      fallback.href = link.href;
      if (!dialog.open) dialog.showModal();
      document.body.classList.add("pmt-dialog-open");
      close.focus();
      const url = new URL(link.href, window.location.href);
      url.searchParams.set("overlay", "1");
      try {
        const response = await fetch(url, { signal: request.signal, cache: "no-store" });
        if (!response.ok) throw new Error("Activity details unavailable");
        const html = await response.text();
        if (request.signal.aborted) return;
        const fragment = new DOMParser()
          .parseFromString(html, "text/html")
          .querySelector(".pmt-activity-overlay");
        if (!fragment) throw new Error("Activity details unavailable");
        const heading = fragment.querySelector("h2");
        if (heading) {
          title.textContent = heading.textContent;
          heading.remove();
        }
        content.replaceChildren(document.importNode(fragment, true));
        status.textContent = "";
      } catch {
        if (request.signal.aborted) return;
        status.textContent = "Unable to load activity details.";
        fallback.hidden = false;
      }
    });
  });
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener("close", () => {
    pending?.abort();
    document.body.classList.remove("pmt-dialog-open");
    if (opener?.isConnected) opener.focus({ preventScroll: true });
  });
}

initializeActivityDialog();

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
    const choices = [...(hierarchy[levelOne.value] || [])];
    const selected = levelTwo.dataset.selected || "";
    if (selected && !choices.includes(selected)) choices.push(selected);
    levelTwo.replaceChildren(new Option("Select purpose", ""));
    choices.forEach((choice) => levelTwo.add(new Option(choice, choice)));
    if (choices.includes(selected)) levelTwo.value = selected;
  }

  levelOne.addEventListener("change", () => {
    levelTwo.dataset.selected = "";
    render();
  });
  render();
}

initializePurposeHierarchy();

function initializePortfolioPurposeHierarchy() {
  const levelOne = document.querySelector("#filter-purpose1");
  const levelTwo = document.querySelector("#filter-purpose2");
  const source = document.querySelector("#portfolio-purpose-data");
  if (!levelOne || !levelTwo || !source) return;
  const hierarchy = JSON.parse(source.textContent);
  function render() {
    const choices = hierarchy[levelOne.value] || [];
    [...levelTwo.options].forEach((option) => {
      const unavailable = Boolean(
        levelOne.value && option.value && !choices.includes(option.value),
      );
      option.hidden = unavailable;
      option.disabled = unavailable;
    });
    if (levelTwo.selectedOptions[0]?.disabled) levelTwo.value = "";
  }
  levelOne.addEventListener("change", render);
  render();
}

initializePortfolioPurposeHierarchy();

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

const deletedActivity = document.querySelector("#deleted-activity-data");
if (deletedActivity) {
  const deletedId = JSON.parse(deletedActivity.textContent);
  const remaining = getLocalActivities().filter((activity) => activity.id !== deletedId);
  window.localStorage.setItem(LOCAL_ACTIVITY_KEY, JSON.stringify(remaining));
}

async function syncLocalActivities() {
  const activities = getLocalActivities();
  if (!activities.length) return;
  try {
    const response = await fetch("/pmt/api/local-activities", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ activities }),
    });
    if (response.ok && (await response.json()).created.length) window.location.reload();
  } catch {
    return;
  }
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
      const swatch = document.createElement("span");
      swatch.style.background = pieColors[index % pieColors.length];
      const name = document.createElement("b");
      name.textContent = label;
      const number = document.createElement("strong");
      number.textContent = count;
      item.append(swatch, name, number);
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
  const mode = document.querySelector("#financialMode");
  const modeControl = document.querySelector("#financialModeControl");
  const records = document.querySelector("#financialRecords");
  const excluded = document.querySelector("#financialExcluded");
  const message = document.querySelector("#financialMessage");
  const bars = document.querySelector("#financialBars");

  function renderFinancial() {
    if (!bars || !metric || !group) return;
    const totals = {};
    const isTime = group.value === "year" || group.value === "month";
    let plotted = 0;
    modeControl.hidden = !isTime;
    bars.replaceChildren();
    if (from.value && to.value && from.value > to.value) {
      records.textContent = "0";
      excluded.textContent = activities.length;
      message.textContent = "The start month must be on or before the end month.";
      return;
    }
    activities.forEach((activity) => {
      const value = {
        saving: activity.estimated_saving_runrate,
        capex: activity.capex,
        opex: activity.opex,
        revenue: activity.revenue_impacted,
      }[metric.value];
      if (value === null || value === undefined || value === "" || !Number.isFinite(Number(value)))
        return;

      const impactMonth = String(activity.financial_impact_date || "").slice(0, 7);
      if ((isTime || from.value || to.value) && !/^\d{4}-(0[1-9]|1[0-2])$/.test(impactMonth))
        return;
      if (from.value && impactMonth < from.value) return;
      if (to.value && impactMonth > to.value) return;

      let label = "Unknown";
      if (group.value === "year") label = impactMonth.slice(0, 4) || "Unknown";
      if (group.value === "month") label = impactMonth || "Unknown";
      if (group.value === "division") label = activity.divisions_involved?.join(", ") || "Unknown";
      if (group.value === "function") label = activity.initiating_function || "Unknown";
      totals[label] = (totals[label] || 0) + Number(value);
      plotted += 1;
    });

    records.textContent = plotted.toLocaleString();
    excluded.textContent = (activities.length - plotted).toLocaleString();
    message.textContent = plotted ? "" : "No records with a valid value and selected date range.";
    const entries = Object.entries(totals).sort((first, second) =>
      isTime ? first[0].localeCompare(second[0]) : second[1] - first[1],
    );
    if (isTime && mode.value === "cumulative") {
      let total = 0;
      entries.forEach((entry) => {
        total += entry[1];
        entry[1] = total;
      });
    }
    const max = Math.max(...entries.map((entry) => entry[1]), 1);
    entries.forEach(([label, value]) => {
      const row = document.createElement("div");
      row.className = "pmt-financial-bar";
      const name = document.createElement("span");
      name.textContent = label;
      const track = document.createElement("div");
      const bar = document.createElement("i");
      bar.style.width = `${Math.max(0, (value / max) * 100)}%`;
      const amount = document.createElement("strong");
      amount.textContent = value.toLocaleString();
      track.append(bar);
      row.append(name, track, amount);
      bars.append(row);
    });
  }

  [metric, group, from, to, mode].forEach((element) =>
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
  const count = document.querySelector("[data-form-filter-count]");
  const clear = document.querySelector("[data-clear-form-filters]");
  const close = document.querySelector("[data-close-form-filters]");

  const phases = ["IL1.1", "IL1.2", "IL1.3", "IL2", "IL3", "IL4", "IL5"];
  const currentPhase = phases.indexOf(form.dataset.lifecycle);
  const requirementPhase = phases.indexOf(form.dataset.requirementPhase || form.dataset.lifecycle);
  form.querySelectorAll(".pmt-data-field").forEach((field) => {
    const lockPhase = phases.indexOf(field.dataset.lockFrom);
    if (form.dataset.mode !== "edit" || lockPhase < 0 || currentPhase < lockPhase) return;
    field.querySelectorAll("input, select, textarea").forEach((control) => {
      if (
        control.name &&
        control.type !== "file" &&
        (control.type !== "checkbox" || control.checked)
      ) {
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
    const activeCount = Number(Boolean(group.value)) + Number(Boolean(requirement.value));
    count.textContent = activeCount;
    count.hidden = activeCount === 0;
    count.setAttribute(
      "aria-label",
      `${activeCount} active ${activeCount === 1 ? "filter" : "filters"}`,
    );
    const conditions = {
      complex: form.querySelector("#complexity")?.value === "Complex",
      "cost-out": form.querySelector("#purpose1")?.value === "Cost-out",
      purchasing: form.querySelector("#function")?.value === "Purchasing",
      capex: Number(form.querySelector("#capex")?.value || 0) !== 0,
    };
    form.querySelectorAll("fieldset[data-field-section]").forEach((fieldset) => {
      const legend = fieldset.querySelector("legend")?.textContent?.trim() || "";
      fieldset.querySelectorAll(".pmt-data-field").forEach((field) => {
        const requiredPhase = phases.indexOf(field.dataset.requiredFrom);
        const required =
          requiredPhase >= 0 &&
          requirementPhase >= requiredPhase &&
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
      fieldset.hidden =
        Boolean(group.value && legend !== group.value) ||
        ![...fieldset.querySelectorAll(".pmt-data-field")].some((field) => !field.hidden);
    });
  }

  group.addEventListener("change", render);
  requirement.addEventListener("change", render);
  clear.addEventListener("click", () => {
    group.value = "";
    requirement.value = "";
    render();
  });
  close.addEventListener("click", () => {
    sharedFilters.open = false;
    sharedFilters.querySelector("summary").focus();
  });
  form.addEventListener("change", render);
  render();
}

initializeFormFilters();

function initializeMaturityReadiness() {
  const form = document.querySelector(".pmt-form[data-maturity-check]");
  const button = form?.querySelector("[data-maturity-advance]");
  const status = document.querySelector("[data-maturity-status]");
  if (!form || !button || !status) return;
  const heading = status.querySelector("[data-maturity-status-heading]");
  const list = status.querySelector("[data-maturity-error-list]");
  const retry = status.querySelector("[data-maturity-retry]");
  const target = form.querySelector('[name="target"]').value;
  const names = {
    title: "title",
    description: "description",
    complexity: "complexity",
    purpose_level_1: "purpose1",
    purpose_level_2: "purpose2",
    scope: "scope",
    initiating_function: "function",
    activity_initiator: "initiator",
    activity_driver: "driver",
    functions_involved: "functions",
    divisions_involved: "divisions",
    pmts_involved: "pmts",
    product_lines_involved: "productLines",
    requested_completion_date: "requestedDate",
    attachments: "businessCase",
    revenue_impacted: "revenue",
    pctm_impacted: "pctm",
    estimated_saving_runrate: "saving",
    capex_owner: "capexOwner",
    cost_of_hours: "coh",
    planned_start_date: "plannedStart",
    planned_completion_date: "plannedCompletion",
    activity_status: "activityStatus",
    mpi_relevance: "mpiRelevance",
  };
  let pending;
  let timer;

  function showResult(errors) {
    form.querySelectorAll(".pmt-data-field.is-missing").forEach((field) => {
      field.classList.remove("is-missing");
      field.querySelectorAll('[data-maturity-invalid="true"]').forEach((control) => {
        control.removeAttribute("aria-invalid");
        delete control.dataset.maturityInvalid;
      });
    });
    Object.keys(errors).forEach((key) => {
      const control = names[key] ? form.querySelector(`[name="${names[key]}"]`) : null;
      const field =
        control?.closest(".pmt-data-field") || form.querySelector(`[data-maturity-field="${key}"]`);
      if (!field) return;
      field.classList.add("is-missing");
      field.querySelectorAll("input, select, textarea").forEach((input) => {
        input.setAttribute("aria-invalid", "true");
        input.dataset.maturityInvalid = "true";
      });
    });
    list.replaceChildren();
    Object.values(errors).forEach((message) => {
      const item = document.createElement("li");
      item.textContent = message;
      list.append(item);
    });
    const ready = Object.keys(errors).length === 0;
    button.disabled = !ready;
    heading.textContent = ready
      ? `Required information for ${target} is present.`
      : `Required for ${target}:`;
    status.classList.toggle("alert-success", ready);
    status.classList.toggle("alert-warning", !ready);
  }

  async function check() {
    const controller = new AbortController();
    pending = controller;
    const data = new FormData(form);
    const file = form.querySelector("#businessCase")?.files?.[0];
    data.delete("businessCase");
    data.set("attachment_selected", file ? "1" : "0");
    data.set("attachment_size", String(file?.size || 0));
    try {
      const response = await fetch(form.dataset.maturityCheck, {
        method: "POST",
        body: data,
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("Readiness check failed");
      const result = await response.json();
      if (controller.signal.aborted) return;
      retry.classList.add("d-none");
      showResult(result.errors);
    } catch {
      if (controller.signal.aborted) return;
      button.disabled = true;
      heading.textContent = "Unable to check maturity requirements.";
      list.replaceChildren();
      status.classList.remove("alert-success");
      status.classList.add("alert-warning");
      retry.classList.remove("d-none");
    }
  }

  function schedule() {
    clearTimeout(timer);
    pending?.abort();
    button.disabled = true;
    retry.classList.add("d-none");
    heading.textContent = "Checking maturity requirements...";
    timer = setTimeout(check, 250);
  }

  form.addEventListener("input", schedule);
  form.addEventListener("change", schedule);
  retry.addEventListener("click", schedule);
  schedule();
}

initializeMaturityReadiness();

document.querySelectorAll("[data-multiselect]").forEach((dropdown) => {
  const summary = dropdown.querySelector("summary");
  const update = () => {
    const selected = [...dropdown.querySelectorAll('input[type="checkbox"]:checked')].map((input) =>
      input.closest("label").textContent.trim(),
    );
    summary.textContent = selected.join(", ") || summary.dataset.placeholder;
  };
  dropdown.addEventListener("change", update);
  update();
});

document.querySelectorAll("[data-id-search]").forEach((control) => {
  const input = control.querySelector("input");
  const list = control.querySelector("[role='listbox']");
  let timer;
  let active = -1;
  let request = 0;

  const close = () => {
    list.hidden = true;
    input.setAttribute("aria-expanded", "false");
    active = -1;
  };
  const open = (id) => {
    const url = new URL(control.dataset.openUrl, window.location.href);
    url.searchParams.set("id", id);
    window.location.href = url.href;
  };
  const highlight = (index) => {
    const items = [...list.querySelectorAll("[data-id]")];
    active = items.length ? (index + items.length) % items.length : -1;
    items.forEach((item, i) => item.setAttribute("aria-selected", String(i === active)));
    items[active]?.scrollIntoView({ block: "nearest" });
  };
  const render = (matches) => {
    list.replaceChildren();
    if (!matches.length) {
      const empty = document.createElement("li");
      empty.className = "pmt-id-search__empty";
      empty.textContent = "No matching activities";
      list.append(empty);
    }
    matches.forEach((match) => {
      const item = document.createElement("li");
      item.setAttribute("role", "option");
      item.dataset.id = match.id;
      item.textContent = match.id;
      const title = document.createElement("small");
      title.textContent = match.title;
      item.append(title);
      list.append(item);
    });
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
    active = -1;
  };
  const search = async () => {
    const query = input.value.trim();
    if (!query) return close();
    const current = ++request;
    try {
      const url = new URL(control.dataset.searchUrl, window.location.href);
      url.searchParams.set("q", query);
      const response = await fetch(url, { headers: { Accept: "application/json" } });
      if (!response.ok || current !== request) return;
      render(await response.json());
    } catch {
      close();
    }
  };

  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(search, 200);
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      highlight(active + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      highlight(active - 1);
    } else if (event.key === "Escape") {
      close();
    } else if (event.key === "Enter" && active >= 0) {
      event.preventDefault();
      open(list.querySelectorAll("[data-id]")[active].dataset.id);
    }
  });
  list.addEventListener("mousedown", (event) => {
    const item = event.target.closest("[data-id]");
    if (item) open(item.dataset.id);
  });
  document.addEventListener("click", (event) => {
    if (!control.contains(event.target)) close();
  });
});

const filterForm = sharedFilters?.querySelector("form.pmt-top-filter__panel");
if (filterForm) {
  const STATE_KEY = "pmtFilterState";
  const fields = [...filterForm.querySelectorAll(".pmt-top-filter__field")];
  const markFilters = () =>
    fields.forEach((field) => {
      const active = [...field.querySelectorAll("input, select")].some((control) =>
        control.type === "checkbox" ? control.checked : control.value.trim() !== "",
      );
      field.classList.toggle("is-filtered", active);
    });
  markFilters();

  const saved = sessionStorage.getItem(STATE_KEY);
  if (saved) {
    sessionStorage.removeItem(STATE_KEY);
    const { id, start, end } = JSON.parse(saved);
    sharedFilters.open = true;
    const control = id && document.getElementById(id);
    if (control) {
      control.focus({ preventScroll: true });
      if (start != null && control.setSelectionRange) control.setSelectionRange(start, end);
    }
  }

  let timer;
  const submit = (delay) => {
    markFilters();
    clearTimeout(timer);
    timer = setTimeout(() => {
      const active = document.activeElement;
      sessionStorage.setItem(
        STATE_KEY,
        JSON.stringify({
          id: filterForm.contains(active) ? active.id : "",
          start: active.selectionStart ?? null,
          end: active.selectionEnd ?? null,
        }),
      );
      filterForm.requestSubmit();
    }, delay);
  };
  filterForm.addEventListener("input", (event) => {
    if (event.target.matches("input[type='text'], input:not([type])")) submit(400);
  });
  filterForm.addEventListener("change", (event) => {
    if (!event.target.matches("input[type='text'], input:not([type])")) submit(0);
  });
}
