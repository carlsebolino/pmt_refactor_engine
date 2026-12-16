import "./styles/main.scss";
import Chart from "chart.js/auto";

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
  const filterSource = document.querySelector("#portfolio-filter-summary-data");
  const portfolioFilters = filterSource ? JSON.parse(filterSource.textContent) : {};
  const purposeSource = document.querySelector("#portfolio-purpose-data");
  const purposeHierarchy = purposeSource ? JSON.parse(purposeSource.textContent) : {};
  const filterLabels = {
    search: "Search",
    lifecycle: "Lifecycle",
    priority: "Priority",
    complexity: "Complexity",
    initiating_function: "Initiating function",
    activity_status: "Activity status",
    product_numbers: "Product number",
    purchasing_function: "Purchasing function",
    category_manager: "Category manager",
    driver: "Activity driver",
    functions: "Functions involved",
    divisions: "Divisions involved",
    pmts: "PMTs involved",
    product_lines: "Product lines involved",
    purpose1: "Purpose Level 1",
    purpose2: "Purpose Level 2",
  };
  const filterSummary = document.querySelector("[data-dashboard-filter-summary]");
  const filterSentence = document.querySelector("[data-dashboard-filter-sentence]");
  const filterList = document.querySelector("[data-dashboard-filter-list]");
  const chartColors = [
    "#11497b",
    "#47a6ff",
    "#4aa22c",
    "#f6aa33",
    "#e33353",
    "#00a9ce",
    "#7b6e52",
    "#687c8b",
    "#b0c84a",
    "#d16b32",
  ];
  const dimensionLabels = {
    lifecycle: "Lifecycle",
    activity_status: "Activity status",
    prioritization_status: "Priority",
    complexity: "Complexity",
    initiating_function: "Initiating function",
    purpose_level_1: "Purpose Level 1",
    purpose_level_2: "Purpose Level 2",
    divisions_involved: "Division",
    functions_involved: "Function involved",
    pmts_involved: "PMT",
    product_lines_involved: "Product line",
  };
  const measureLabels = {
    activities: "Activities",
    saving: "Savings",
    capex: "CAPEX",
    opex: "OPEX",
    revenue: "Revenue",
  };
  const monthFor = (value) => {
    const month = String(value || "").slice(0, 7);
    return /^\d{4}-(0[1-9]|1[0-2])$/.test(month) ? month : "";
  };
  const observedMonths = [
    ...new Set(
      activities.map((activity) => monthFor(activity.financial_impact_date)).filter(Boolean),
    ),
  ].sort();
  const dateMonths = [];
  if (observedMonths.length) {
    const [firstYear, firstMonth] = observedMonths[0].split("-").map(Number);
    const [lastYear, lastMonth] = observedMonths.at(-1).split("-").map(Number);
    const firstOrdinal = firstYear * 12 + firstMonth - 1;
    const lastOrdinal = lastYear * 12 + lastMonth - 1;
    for (let ordinal = firstOrdinal; ordinal <= lastOrdinal; ordinal += 1) {
      const year = Math.floor(ordinal / 12);
      const month = (ordinal % 12) + 1;
      dateMonths.push(`${year}-${String(month).padStart(2, "0")}`);
    }
  }
  const startRange = document.querySelector("[data-date-range-start]");
  const endRange = document.querySelector("[data-date-range-end]");
  const dateStatus = document.querySelector("[data-date-range-status]");
  const dateRangeLabel = document.querySelector("[data-date-range-label]");
  const rangeSelection = document.querySelector("[data-month-range-selection]");
  const rangeTrack = document.querySelector(".pmt-month-range__track");
  const startLabel = document.querySelector("[data-date-range-start-label]");
  const endLabel = document.querySelector("[data-date-range-end-label]");
  const dateReset = document.querySelector("[data-date-range-reset]");
  const dateKey = "GF-PMTT-dashboard-date-range";
  let startIndex = 0;
  let endIndex = Math.max(0, dateMonths.length - 1);

  function readPreference(key) {
    try {
      return JSON.parse(window.localStorage.getItem(key) || "null");
    } catch {
      return null;
    }
  }

  function savePreference(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      return;
    }
  }

  const savedRange = readPreference(dateKey);
  if (savedRange && dateMonths.length) {
    const savedStart = dateMonths.indexOf(savedRange.start);
    const savedEnd = dateMonths.indexOf(savedRange.end);
    if (savedStart >= 0) startIndex = savedStart;
    if (savedEnd >= 0) endIndex = savedEnd;
    if (startIndex > endIndex) startIndex = endIndex;
  }

  function monthLabel(month) {
    if (!month) return "No dates";
    const [year, value] = month.split("-").map(Number);
    return new Intl.DateTimeFormat(undefined, { month: "short", year: "numeric" }).format(
      new Date(year, value - 1, 1),
    );
  }

  function updateDateControls() {
    if (!startRange || !endRange) return;
    const lastIndex = Math.max(0, dateMonths.length - 1);
    startRange.min = "0";
    startRange.max = String(lastIndex);
    endRange.min = "0";
    endRange.max = String(lastIndex);
    startRange.value = String(startIndex);
    endRange.value = String(endIndex);
    startRange.setAttribute("aria-valuetext", monthLabel(dateMonths[startIndex]));
    endRange.setAttribute("aria-valuetext", monthLabel(dateMonths[endIndex]));
    const trackWidth = rangeTrack.clientWidth;
    const startPosition = lastIndex ? (startIndex / lastIndex) * trackWidth : 0;
    const endPosition = lastIndex ? (endIndex / lastIndex) * trackWidth : 0;
    rangeSelection.style.left = `${startPosition}px`;
    rangeSelection.style.width = `${endPosition - startPosition}px`;
    dateRangeLabel.textContent = dateMonths.length
      ? `${monthLabel(dateMonths[startIndex])} - ${monthLabel(dateMonths[endIndex])}`
      : "No dates available";
    startRange.disabled = !dateMonths.length;
    endRange.disabled = !dateMonths.length;
    dateReset.disabled = !dateMonths.length || (startIndex === 0 && endIndex === lastIndex);
    startLabel.textContent = monthLabel(dateMonths[startIndex]);
    endLabel.textContent = monthLabel(dateMonths[endIndex]);
    const narrowed = startIndex !== 0 || endIndex !== lastIndex;
    dateStatus.textContent = !dateMonths.length
      ? "No valid financial impact dates are available."
      : narrowed
        ? `${monthLabel(dateMonths[startIndex])} to ${monthLabel(dateMonths[endIndex])}; activities without a valid impact month are excluded.`
        : "All dates are shown, including activities without a valid impact month.";
  }

  function filteredActivities() {
    const narrowed =
      dateMonths.length > 0 && (startIndex !== 0 || endIndex !== dateMonths.length - 1);
    if (!narrowed) return activities;
    const firstMonth = dateMonths[startIndex];
    const lastMonth = dateMonths[endIndex];
    return activities.filter((activity) => {
      const month = monthFor(activity.financial_impact_date);
      return month && month >= firstMonth && month <= lastMonth;
    });
  }

  function activePortfolioFilters() {
    return Object.entries(portfolioFilters).flatMap(([name, value]) => {
      if (name === "search_fields" || !filterLabels[name]) return [];
      const selectedValues = Array.isArray(value)
        ? value.filter(Boolean)
        : String(value || "").trim()
          ? [String(value).trim()]
          : [];
      if (!selectedValues.length) return [];
      const label =
        name === "search" && portfolioFilters.search_fields?.length
          ? `Search (${portfolioFilters.search_fields.join(", ")})`
          : filterLabels[name];
      return [{ name, label, values: selectedValues, value: naturalJoin(selectedValues) }];
    });
  }

  function naturalJoin(values) {
    if (values.length < 2) return values[0] || "";
    if (values.length === 2) return `${values[0]} and ${values[1]}`;
    return `${values.slice(0, -1).join(", ")}, and ${values.at(-1)}`;
  }

  function renderFilterSummary(selectedActivities, rangeDescription = "") {
    if (!filterSummary) return;
    const activeFilters = activePortfolioFilters();
    const hasDateRange = Boolean(rangeDescription);
    filterSummary.hidden = !activeFilters.length && !hasDateRange;
    const resultCount = document.querySelector("[data-portfolio-result-count]");
    if (resultCount) resultCount.hidden = !filterSummary.hidden;
    filterList.replaceChildren();
    activeFilters.forEach(({ label, value }) => {
      const item = document.createElement("li");
      item.textContent = `${label}: ${value}`;
      filterList.append(item);
    });
    if (hasDateRange) {
      const item = document.createElement("li");
      item.textContent = `Date range: ${rangeDescription}`;
      filterList.append(item);
    }

    const count = selectedActivities.length;
    const filterValues = Object.fromEntries(activeFilters.map((filter) => [filter.name, filter]));
    const purpose1 = filterValues.purpose1?.values || [];
    const purpose2 = filterValues.purpose2?.values || [];
    const purposeDescription = purpose2.length
      ? naturalJoin(
          purpose2.map((value) => {
            const parent =
              purpose1.find((selected) => purposeHierarchy[selected]?.includes(value)) ||
              Object.entries(purposeHierarchy).find(([, values]) => values.includes(value))?.[0];
            return parent ? `${parent}: ${value}` : value;
          }),
        )
      : naturalJoin(purpose1);
    const complexity = filterValues.complexity?.value || "";
    const activityNoun = count === 1 ? "activity" : "activities";
    const typeDescription = purposeDescription || complexity;
    const complexityPrefix = complexity && purposeDescription ? `${complexity} ` : "";
    let sentence = `${count} ${complexityPrefix}${typeDescription ? `${typeDescription} ` : ""}${activityNoun}`;
    const relations = [];
    const addRelation = (name, prefix, suffix = "") => {
      const selected = filterValues[name];
      if (selected) relations.push(`${prefix}${selected.value}${suffix}`);
    };

    addRelation("functions", "within ");
    addRelation("initiating_function", "from ");
    addRelation("divisions", "in ");
    addRelation("pmts", "managed by ");
    const productLines = filterValues.product_lines;
    if (productLines) {
      const noun = productLines.values.length === 1 ? "product line" : "product lines";
      relations.push(`for ${noun} ${productLines.value}`);
    }
    addRelation("lifecycle", "at ");
    addRelation("priority", "with priority ");
    addRelation("activity_status", "with status ");
    addRelation("product_numbers", "affecting product numbers ");
    addRelation("purchasing_function", "handled by ");
    addRelation("category_manager", "managed by ");
    addRelation("driver", "driven by ");
    const search = filterValues.search;
    if (search) {
      const fields = portfolioFilters.search_fields?.length
        ? naturalJoin(portfolioFilters.search_fields)
        : "ID, title, or description";
      relations.push(`matching “${search.value}” in ${fields}`);
    }
    if (hasDateRange) relations.push(rangeDescription);

    if (relations.length === 1) sentence += ` ${relations[0]}`;
    else if (relations.length > 1) sentence += `, ${relations.join(", ")}`;
    filterSentence.textContent = `${sentence}.`;
  }

  const widgets = [...document.querySelectorAll("[data-dashboard-widget]")];
  if (!widgets.length) {
    renderFilterSummary(activities);
    return;
  }

  const chartKey = "GF-PMTT-dashboard-widgets";
  const chartPreference = readPreference(chartKey) || {};
  const chartInstances = new Map();

  function renderWidget(widget, selectedActivities, index) {
    const dimension = widget.querySelector("[data-chart-dimension]");
    const measure = widget.querySelector("[data-chart-measure]");
    const type = widget.querySelector("[data-chart-type]");
    const canvas = widget.querySelector("[data-dashboard-canvas]");
    const title = widget.querySelector("[data-dashboard-title]");
    const empty = widget.querySelector("[data-dashboard-empty]");
    const table = widget.querySelector("[data-dashboard-table]");
    const tableLabel = widget.querySelector("[data-dashboard-data-label]");
    const tableValueLabel = widget.querySelector("[data-dashboard-value-label]");
    const saved = chartPreference[index];
    if (
      saved?.dimension &&
      [...dimension.options].some((option) => option.value === saved.dimension)
    )
      dimension.value = saved.dimension;
    if (saved?.type && [...type.options].some((option) => option.value === saved.type))
      type.value = saved.type;
    if (saved?.measure && [...measure.options].some((option) => option.value === saved.measure))
      measure.value = saved.measure;

    const dimensionLabel = dimensionLabels[dimension.value] || dimension.value;
    const measureLabel = measureLabels[measure.value];
    const valueLabel = measure.value === "activities" ? "Activities" : `${measureLabel} total`;
    title.textContent = `${measureLabel} by ${dimensionLabel}`;
    tableLabel.textContent = dimensionLabel;
    tableValueLabel.textContent = valueLabel;
    canvas.setAttribute("aria-label", `${measureLabel} by ${dimensionLabel} chart`);
    const totals = new Map();
    selectedActivities.forEach((activity) => {
      const amount =
        measure.value === "activities"
          ? 1
          : {
              saving: activity.estimated_saving_runrate,
              capex: activity.capex,
              opex: activity.opex,
              revenue: activity.revenue_impacted,
            }[measure.value];
      if (
        amount === null ||
        amount === undefined ||
        amount === "" ||
        !Number.isFinite(Number(amount))
      )
        return;
      const raw = activity[dimension.value];
      const values = Array.isArray(raw) ? raw : [raw];
      const labels = values.filter(
        (value) => value !== null && value !== undefined && String(value),
      );
      let categories = labels.length ? labels.map(String) : ["Unassigned"];
      if (measure.value !== "activities" && categories.length > 1) {
        const unallocatedLabels = {
          divisions_involved: "Multiple divisions (unallocated)",
          functions_involved: "Multiple functions (unallocated)",
          pmts_involved: "Multiple PMTs (unallocated)",
          product_lines_involved: "Multiple product lines (unallocated)",
        };
        categories = [unallocatedLabels[dimension.value] || "Multiple values (unallocated)"];
      }
      categories.forEach((category) => {
        totals.set(category, (totals.get(category) || 0) + Number(amount));
      });
    });
    const entries = [...totals.entries()].sort(
      (first, second) => second[1] - first[1] || first[0].localeCompare(second[0]),
    );
    const existing = chartInstances.get(canvas);
    if (existing) existing.destroy();
    canvas.hidden = entries.length === 0;
    empty.hidden = entries.length > 0;
    empty.textContent =
      measure.value === "activities"
        ? "No matching activities."
        : `No ${measureLabel.toLowerCase()} values in this date range.`;
    table.replaceChildren();
    entries.forEach(([name, count]) => {
      const row = document.createElement("tr");
      const nameCell = document.createElement("th");
      nameCell.scope = "row";
      nameCell.textContent = name;
      const countCell = document.createElement("td");
      countCell.textContent = Number(count).toLocaleString();
      row.append(nameCell, countCell);
      table.append(row);
    });
    if (!entries.length) return;

    const textColor = getComputedStyle(document.documentElement)
      .getPropertyValue("--bs-body-color")
      .trim();
    const isBar = type.value === "bar";
    const chart = new Chart(canvas, {
      type: type.value,
      data: {
        labels: entries.map(([name]) => name),
        datasets: [
          {
            data: entries.map(([, value]) => value),
            backgroundColor: entries.map(
              (_, colorIndex) => chartColors[colorIndex % chartColors.length],
            ),
            borderColor: getComputedStyle(document.documentElement)
              .getPropertyValue("--app-surface")
              .trim(),
            borderWidth: type.value === "doughnut" || type.value === "pie" ? 2 : 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: "y",
        plugins: {
          legend: {
            display: !isBar,
            position: "bottom",
            labels: { color: textColor, boxWidth: 12, padding: 14 },
          },
        },
        scales: isBar
          ? {
              x: {
                beginAtZero: true,
                ticks: {
                  precision: measure.value === "activities" ? 0 : undefined,
                  color: textColor,
                  callback: (value) => Number(value).toLocaleString(),
                },
                grid: { color: "#bfd3e355" },
              },
              y: { ticks: { color: textColor }, grid: { display: false } },
            }
          : {},
      },
    });
    chartInstances.set(canvas, chart);
  }

  const metric = document.querySelector("#financialMetric");
  const interval = document.querySelector("#financialInterval");
  const split = document.querySelector("#financialSplit");
  const mode = document.querySelector("#financialMode");
  const records = document.querySelector("#financialRecords");
  const excluded = document.querySelector("#financialExcluded");
  const message = document.querySelector("#financialMessage");
  const financialCanvas = document.querySelector("#financialChart");
  const financialTable = document.querySelector("#financialTable");
  let financialChart;

  function renderFinancial(selectedActivities) {
    const totals = new Map();
    const plottedPeriods = new Set();
    let plotted = 0;
    selectedActivities.forEach((activity) => {
      const amount = {
        saving: activity.estimated_saving_runrate,
        capex: activity.capex,
        opex: activity.opex,
        revenue: activity.revenue_impacted,
      }[metric.value];
      if (
        amount === null ||
        amount === undefined ||
        amount === "" ||
        !Number.isFinite(Number(amount))
      )
        return;
      const impactMonth = monthFor(activity.financial_impact_date);
      if (!impactMonth) return;
      const period = interval.value === "year" ? impactMonth.slice(0, 4) : impactMonth;
      const divisions = Array.isArray(activity.divisions_involved)
        ? activity.divisions_involved
        : [];
      const category =
        split.value === "division"
          ? divisions.length > 1
            ? "Multiple divisions (unallocated)"
            : divisions[0] || "Unassigned"
          : activity.initiating_function || "Unassigned";
      if (!totals.has(period)) totals.set(period, new Map());
      const periodTotals = totals.get(period);
      periodTotals.set(category, (periodTotals.get(category) || 0) + Number(amount));
      plottedPeriods.add(period);
      plotted += 1;
    });

    const periods = [...plottedPeriods].sort();
    const categories = [
      ...new Set([...totals.values()].flatMap((values) => [...values.keys()])),
    ].sort();
    const cumulative = mode.value === "cumulative";
    const datasets = categories.map((category, colorIndex) => {
      let runningTotal = 0;
      return {
        label: category,
        data: periods.map((period) => {
          const value = totals.get(period)?.get(category) || 0;
          runningTotal += value;
          return cumulative ? runningTotal : value;
        }),
        backgroundColor: chartColors[colorIndex % chartColors.length],
        borderColor: chartColors[colorIndex % chartColors.length],
        borderWidth: 1,
      };
    });
    records.textContent = plotted.toLocaleString();
    excluded.textContent = (selectedActivities.length - plotted).toLocaleString();
    message.textContent = plotted ? "" : "No records with a valid value and selected date range.";
    financialTable.replaceChildren();
    periods.forEach((period, periodIndex) => {
      categories.forEach((category, categoryIndex) => {
        const row = document.createElement("tr");
        const periodCell = document.createElement("td");
        periodCell.textContent = period;
        const categoryCell = document.createElement("td");
        categoryCell.textContent = category;
        const amountCell = document.createElement("td");
        amountCell.textContent = Number(datasets[categoryIndex].data[periodIndex]).toLocaleString();
        row.append(periodCell, categoryCell, amountCell);
        financialTable.append(row);
      });
    });
    if (financialChart) financialChart.destroy();
    financialCanvas.hidden = periods.length === 0;
    if (!periods.length) return;

    const textColor = getComputedStyle(document.documentElement)
      .getPropertyValue("--bs-body-color")
      .trim();
    financialChart = new Chart(financialCanvas, {
      type: "bar",
      data: { labels: periods, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom", labels: { color: textColor, boxWidth: 12, padding: 14 } },
          tooltip: {
            callbacks: {
              label: (context) => `${context.dataset.label}: ${context.parsed.y.toLocaleString()}`,
            },
          },
        },
        scales: {
          x: { stacked: true, ticks: { color: textColor }, grid: { display: false } },
          y: {
            stacked: true,
            beginAtZero: true,
            ticks: { color: textColor },
            grid: { color: "#bfd3e355" },
          },
        },
      },
    });
  }

  function renderDashboard() {
    updateDateControls();
    const selectedActivities = filteredActivities();
    widgets.forEach((widget, index) => renderWidget(widget, selectedActivities, index));
    renderFinancial(selectedActivities);
    const count = document.querySelector("[data-dashboard-activity-count]");
    if (count)
      count.textContent = `${selectedActivities.length} activities in the selected date range`;
    const narrowedDateRange =
      dateMonths.length > 0 && (startIndex !== 0 || endIndex !== dateMonths.length - 1);
    const rangeDescription = narrowedDateRange
      ? `from ${monthLabel(dateMonths[startIndex])} to ${monthLabel(dateMonths[endIndex])}`
      : "";
    renderFilterSummary(selectedActivities, rangeDescription);
  }

  widgets.forEach((widget, index) => {
    widget
      .querySelectorAll("[data-chart-dimension], [data-chart-measure], [data-chart-type]")
      .forEach((control) => {
        control.addEventListener("change", () => {
          chartPreference[index] = {
            dimension: widget.querySelector("[data-chart-dimension]").value,
            measure: widget.querySelector("[data-chart-measure]").value,
            type: widget.querySelector("[data-chart-type]").value,
          };
          savePreference(chartKey, chartPreference);
          renderDashboard();
        });
      });
  });
  [metric, interval, split, mode].forEach((control) =>
    control.addEventListener("change", renderDashboard),
  );
  function activateRangeHandle(activeHandle) {
    startRange.style.zIndex = activeHandle === startRange ? "4" : "2";
    endRange.style.zIndex = activeHandle === endRange ? "4" : "2";
  }
  [startRange, endRange].forEach((handle) => {
    handle.addEventListener("pointerdown", () => activateRangeHandle(handle));
    handle.addEventListener("focus", () => activateRangeHandle(handle));
  });
  startRange?.addEventListener("input", () => {
    startIndex = Math.min(Number(startRange.value), endIndex);
    startRange.value = String(startIndex);
    savePreference(dateKey, { start: dateMonths[startIndex], end: dateMonths[endIndex] });
    renderDashboard();
  });
  endRange?.addEventListener("input", () => {
    endIndex = Math.max(Number(endRange.value), startIndex);
    endRange.value = String(endIndex);
    savePreference(dateKey, { start: dateMonths[startIndex], end: dateMonths[endIndex] });
    renderDashboard();
  });
  dateReset?.addEventListener("click", () => {
    startIndex = 0;
    endIndex = Math.max(0, dateMonths.length - 1);
    savePreference(dateKey, { start: dateMonths[startIndex], end: dateMonths[endIndex] });
    renderDashboard();
  });
  new MutationObserver(renderDashboard).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-bs-theme"],
  });
  renderDashboard();
}

initializePortfolioDashboard();

function initializeFormFilters() {
  const group = document.querySelector("#formGroupFilter");
  const requirement = document.querySelector("#formRequirementFilter");
  const form = document.querySelector(".pmt-form");
  if (!group || !requirement || !form) return;
  const count = document.querySelector("[data-form-filter-count]");
  const summary = document.querySelector("[data-form-filter-summary]");
  const summarySentence = document.querySelector("[data-form-filter-sentence]");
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
    summary.hidden = activeCount === 0;
    if (activeCount) {
      const requirementText = requirement.value ? `${requirement.value} fields` : "fields";
      const sectionText = group.value ? ` in ${group.value}` : "";
      summarySentence.textContent = `Showing ${requirementText}${sectionText}.`;
    } else {
      summarySentence.textContent = "";
    }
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
