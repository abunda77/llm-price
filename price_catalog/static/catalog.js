(() => {
  const form = document.querySelector("#filters");
  const search = document.querySelector("#search");
  const suggestions = document.querySelector("#suggestions");
  const rows = document.querySelector("#model-rows");
  const status = document.querySelector("#results-status");
  const compareButton = document.querySelector("#compare-button");
  const compareCount = document.querySelector("#compare-count");
  const detailDialog = document.querySelector("#detail-dialog");
  const detailContent = document.querySelector("#detail-content");
  const compareDialog = document.querySelector("#compare-dialog");
  const compareContent = document.querySelector("#compare-content");
  if (!form || !search || !suggestions || !rows || !status) return;

  const selectedModels = new Set();
  let activeIndex = -1;
  let debounceTimer;
  let requestNumber = 0;
  let currentSuggestions = [];

  function parameters() {
    return new URLSearchParams(new FormData(form));
  }

  function setSuggestionsVisible(visible) {
    suggestions.hidden = !visible;
    search.setAttribute("aria-expanded", String(visible));
    if (!visible) {
      search.removeAttribute("aria-activedescendant");
      activeIndex = -1;
    }
  }

  function showSuggestions(items) {
    currentSuggestions = items;
    activeIndex = -1;
    suggestions.replaceChildren();
    for (const [index, item] of items.entries()) {
      const option = document.createElement("li");
      option.id = `suggestion-${index}`;
      option.setAttribute("role", "option");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "suggestion-option";
      const name = document.createElement("strong");
      name.textContent = item.name;
      const id = document.createElement("small");
      id.textContent = item.id;
      button.append(name, id);
      if (item.description) {
        const description = document.createElement("span");
        description.textContent = item.description;
        button.append(description);
      }
      button.addEventListener("mousedown", (event) => event.preventDefault());
      button.addEventListener("click", () => selectSuggestion(item));
      option.append(button);
      suggestions.append(option);
    }
    setSuggestionsVisible(items.length > 0);
  }

  function selectSuggestion(item) {
    search.value = item.id;
    setSuggestionsVisible(false);
    loadModels();
  }

  function formatPrice(value) {
    if (value === null || value === undefined || value === "") return "Not available";
    const numeric = Number(value) * 1_000_000;
    if (!Number.isFinite(numeric)) return "Not available";
    return `$${numeric.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }

  function addCell(row, value, className) {
    const cell = document.createElement("td");
    if (className) cell.className = className;
    cell.textContent = value;
    row.append(cell);
  }

  function renderModels(models) {
    rows.replaceChildren();
    if (!models.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 7;
      cell.className = "empty-state";
      cell.textContent = "Tidak ada model yang cocok.";
      row.append(cell);
      rows.append(row);
      status.textContent = "0 model";
      return;
    }

    for (const model of models) {
      const row = document.createElement("tr");
      const identity = document.createElement("td");
      const name = document.createElement("strong");
      name.textContent = model.name;
      const id = document.createElement("small");
      id.textContent = model.id;
      identity.append(name, id);
      row.append(identity);
      addCell(row, model.description || "—");
      addCell(row, model.context_length ? Number(model.context_length).toLocaleString() : "—");
      addCell(row, formatPrice(model.prompt_price), "price-cell");
      addCell(row, formatPrice(model.completion_price), "price-cell");

      const compareCell = document.createElement("td");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.className = "model-compare";
      checkbox.value = model.id;
      checkbox.checked = selectedModels.has(model.id);
      checkbox.setAttribute("aria-label", `Pilih ${model.name} untuk perbandingan`);
      compareCell.append(checkbox);
      row.append(compareCell);

      const actionCell = document.createElement("td");
      const viewButton = document.createElement("button");
      viewButton.type = "button";
      viewButton.className = "button button-quiet view-model";
      viewButton.dataset.modelId = model.id;
      viewButton.textContent = "View";
      actionCell.append(viewButton);
      row.append(actionCell);
      rows.append(row);
    }
    status.textContent = `${models.length} model`;
    updateCompareCount();
  }

  async function loadModels() {
    const query = parameters();
    try {
      const response = await fetch(`/api/models?${query.toString()}`, {
        headers: { Accept: "application/json" },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Gagal memuat model.");
      renderModels(data.models);
    } catch (error) {
      status.textContent = error.message;
    }
  }

  async function loadSuggestions(query, requestId) {
    if (!query.trim()) {
      showSuggestions([]);
      return;
    }
    try {
      const response = await fetch(`/api/suggest?q=${encodeURIComponent(query)}`, {
        headers: { Accept: "application/json" },
      });
      const items = await response.json();
      if (requestId === requestNumber && response.ok) showSuggestions(items);
    } catch (_error) {
      if (requestId === requestNumber) showSuggestions([]);
    }
  }

  function updateCompareCount() {
    if (compareCount) compareCount.textContent = `${selectedModels.size} dari 2 dipilih`;
    if (compareButton) compareButton.disabled = selectedModels.size !== 2;
  }

  function appendDetailField(container, label, value) {
    const row = document.createElement("div");
    row.className = "detail-field";
    const heading = document.createElement("strong");
    heading.textContent = label;
    const content = document.createElement("span");
    content.textContent = value || "Not available";
    row.append(heading, content);
    container.append(row);
  }

  function renderDetail(model) {
    detailContent.replaceChildren();
    const heading = document.createElement("p");
    heading.className = "model-id";
    heading.textContent = model.id;
    detailContent.append(heading);
    appendDetailField(detailContent, "Description", model.description);
    appendDetailField(detailContent, "Input price (USD / 1M tokens)", formatPrice(model.prompt_price));
    appendDetailField(detailContent, "Output price (USD / 1M tokens)", formatPrice(model.completion_price));
    appendDetailField(detailContent, "Context length", model.context_length ? Number(model.context_length).toLocaleString() : null);
    appendDetailField(detailContent, "Input modalities", (model.input_modalities || []).join(", "));
    appendDetailField(detailContent, "Output modalities", (model.output_modalities || []).join(", "));
  }

  function openModelPath(modelId) {
    return modelId.split("/").map(encodeURIComponent).join("/");
  }

  async function showDetail(modelId) {
    detailContent.textContent = "Memuat detail…";
    detailDialog.showModal();
    try {
      const response = await fetch(`/api/models/${openModelPath(modelId)}`, { headers: { Accept: "application/json" } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Detail model tidak tersedia.");
      document.querySelector("#detail-title").textContent = data.name;
      renderDetail(data);
    } catch (error) {
      detailContent.textContent = error.message;
    }
  }

  function renderComparison(models) {
    compareContent.replaceChildren();
    const table = document.createElement("table");
    table.className = "comparison-table";
    const head = document.createElement("thead");
    const headingRow = document.createElement("tr");
    for (const label of ["Informasi", models[0].name, models[1].name]) {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = label;
      headingRow.append(cell);
    }
    head.append(headingRow);
    table.append(head);
    const body = document.createElement("tbody");
    const fields = [
      ["Model ID", (model) => model.id],
      ["Description", (model) => model.description],
      ["Input price (USD / 1M tokens)", (model) => formatPrice(model.prompt_price)],
      ["Output price (USD / 1M tokens)", (model) => formatPrice(model.completion_price)],
      ["Context length", (model) => model.context_length ? Number(model.context_length).toLocaleString() : null],
      ["Input modalities", (model) => (model.input_modalities || []).join(", ")],
      ["Output modalities", (model) => (model.output_modalities || []).join(", ")],
    ];
    for (const [label, valueFor] of fields) {
      const row = document.createElement("tr");
      for (const value of [label, valueFor(models[0]), valueFor(models[1])]) {
        const cell = document.createElement("td");
        cell.textContent = value || "Not available";
        row.append(cell);
      }
      body.append(row);
    }
    table.append(body);
    compareContent.append(table);
  }

  rows.addEventListener("click", (event) => {
    const button = event.target.closest(".view-model");
    if (button) showDetail(button.dataset.modelId);
  });

  rows.addEventListener("change", (event) => {
    const checkbox = event.target.closest(".model-compare");
    if (!checkbox) return;
    if (checkbox.checked && selectedModels.size >= 2) {
      checkbox.checked = false;
      status.textContent = "Pilih maksimal dua model.";
      return;
    }
    if (checkbox.checked) selectedModels.add(checkbox.value);
    else selectedModels.delete(checkbox.value);
    updateCompareCount();
  });

  if (compareButton) {
    compareButton.addEventListener("click", async () => {
      if (selectedModels.size !== 2) return;
      const query = new URLSearchParams();
      for (const id of selectedModels) query.append("model_id", id);
      compareContent.textContent = "Memuat perbandingan…";
      compareDialog.showModal();
      try {
        const response = await fetch(`/api/compare?${query.toString()}`, { headers: { Accept: "application/json" } });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Perbandingan tidak tersedia.");
        renderComparison(data.models);
      } catch (error) {
        compareContent.textContent = error.message;
      }
    });
  }

  document.querySelectorAll("[data-close-dialog]").forEach((button) => {
    button.addEventListener("click", () => document.getElementById(button.dataset.closeDialog).close());
  });

  search.addEventListener("input", () => {
    const query = search.value;
    const requestId = ++requestNumber;
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      loadSuggestions(query, requestId);
      loadModels();
    }, 180);
  });

  search.addEventListener("keydown", (event) => {
    if (suggestions.hidden || currentSuggestions.length === 0) {
      if (event.key === "Escape") setSuggestionsVisible(false);
      return;
    }
    if (event.key === "ArrowDown") {
      event.preventDefault();
      activeIndex = (activeIndex + 1) % currentSuggestions.length;
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      activeIndex = (activeIndex - 1 + currentSuggestions.length) % currentSuggestions.length;
    } else if (event.key === "Enter" && activeIndex >= 0) {
      event.preventDefault();
      selectSuggestion(currentSuggestions[activeIndex]);
      return;
    } else if (event.key === "Escape") {
      setSuggestionsVisible(false);
      return;
    } else {
      return;
    }
    [...suggestions.querySelectorAll('[role="option"]')].forEach((option, index) => {
      option.setAttribute("aria-selected", String(index === activeIndex));
    });
    search.setAttribute("aria-activedescendant", `suggestion-${activeIndex}`);
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    setSuggestionsVisible(false);
    loadModels();
  });
  for (const input of form.querySelectorAll('input[type="number"], select')) {
    input.addEventListener("input", loadModels);
    input.addEventListener("change", loadModels);
  }
  document.addEventListener("click", (event) => {
    if (!form.contains(event.target)) setSuggestionsVisible(false);
  });

  updateCompareCount();
})();
