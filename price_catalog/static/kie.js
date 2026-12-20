(() => {
  const form = document.querySelector("#filters");
  const search = document.querySelector("#search");
  const suggestions = document.querySelector("#suggestions");
  const rows = document.querySelector("#model-rows");
  const status = document.querySelector("#results-status");
  const results = document.querySelector("#results");
  const compareButton = document.querySelector("#compare-button");
  const compareCount = document.querySelector("#compare-count");
  const detailDialog = document.querySelector("#detail-dialog");
  const detailContent = document.querySelector("#detail-content");
  const compareDialog = document.querySelector("#compare-dialog");
  const compareContent = document.querySelector("#compare-content");
  const pagination = document.querySelector("#pagination");
  const prevPage = document.querySelector("#prev-page");
  const nextPage = document.querySelector("#next-page");
  const pageInfo = document.querySelector("#page-info");
  if (!form || !search || !suggestions || !rows || !status || !pagination) return;

  const selectedModels = new Set();
  let activeIndex = -1;
  let debounceTimer;
  let requestNumber = 0;
  let modelsRequestNumber = 0;
  let currentPage = Number(pagination.dataset.page) || 1;
  let currentSuggestions = [];

  function parameters(page = currentPage) {
    const query = new URLSearchParams(new FormData(form));
    query.set("page", String(page));
    return query;
  }

  function setSuggestionsVisible(visible) {
    suggestions.hidden = !visible;
    search.setAttribute("aria-expanded", String(visible));
    if (!visible) {
      activeIndex = -1;
      search.removeAttribute("aria-activedescendant");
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
    loadModels(1);
  }

  function formatPrice(value) {
    if (value === null || value === undefined || value === "") return "Not available";
    const numeric = Number(value);
    if (!Number.isFinite(numeric)) return "Not available";
    return `$${numeric.toLocaleString(undefined, { maximumFractionDigits: 6 })}`;
  }

  function lowestCellContent(lowest) {
    if (!lowest || !lowest.length) return "—";
    return lowest.map((item) => `${formatPrice(item.usd_price)} ${item.unit}`).join(" · ");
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
      updateCompareCount();
      return;
    }

    for (const model of models) {
      const row = document.createElement("tr");
      row.dataset.modelId = model.id;
      row.classList.toggle("is-selected", selectedModels.has(model.id));

      const identity = document.createElement("td");
      identity.dataset.label = "Model";
      const identityBody = document.createElement("div");
      identityBody.className = "model-cell";
      const name = document.createElement("strong");
      name.textContent = model.name;
      const id = document.createElement("small");
      id.textContent = model.id;
      identityBody.append(name, id);
      identity.append(identityBody);
      row.append(identity);

      for (const [label, content] of [
        ["Tipe", (model.types || []).join(", ")],
        ["Provider", model.provider || "—"],
      ]) {
        const cell = document.createElement("td");
        cell.dataset.label = label;
        const body = document.createElement("span");
        body.className = "desc";
        body.textContent = content;
        cell.append(body);
        row.append(cell);
      }

      const priceCell = document.createElement("td");
      priceCell.dataset.label = "Harga terendah";
      priceCell.className = "col-num";
      for (const line of (model.lowest || []).length ? model.lowest : [null]) {
        const value = document.createElement("span");
        value.className = "num kie-price";
        value.textContent = line ? `${formatPrice(line.usd_price)} ${line.unit}` : "—";
        priceCell.append(value);
      }
      row.append(priceCell);

      const variantCell = document.createElement("td");
      variantCell.dataset.label = "Varian";
      variantCell.className = "col-num";
      const variantValue = document.createElement("span");
      variantValue.className = "num";
      variantValue.textContent = String(model.variant_count ?? "—");
      variantCell.append(variantValue);
      row.append(variantCell);

      const compareCell = document.createElement("td");
      compareCell.dataset.label = "Bandingkan";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.className = "model-compare";
      checkbox.value = model.id;
      checkbox.checked = selectedModels.has(model.id);
      checkbox.setAttribute("aria-label", `Pilih ${model.name} untuk perbandingan`);
      compareCell.append(checkbox);
      row.append(compareCell);

      const actionCell = document.createElement("td");
      actionCell.dataset.label = "Detail";
      const viewButton = document.createElement("button");
      viewButton.type = "button";
      viewButton.className = "button button-quiet button-small view-model";
      viewButton.dataset.modelId = model.id;
      viewButton.textContent = "Detail";
      actionCell.append(viewButton);
      row.append(actionCell);

      rows.append(row);
    }
    updateCompareCount();
  }

  function updatePagination(page, pages, total, perPage) {
    currentPage = page;
    pagination.dataset.page = String(page);
    pagination.dataset.pages = String(pages);
    pagination.dataset.total = String(total);
    pagination.dataset.perPage = String(perPage);
    if (prevPage) prevPage.disabled = page <= 1;
    if (nextPage) nextPage.disabled = page >= pages;
    if (pageInfo) pageInfo.textContent = `Halaman ${page} dari ${pages}`;
    if (total) {
      const start = (page - 1) * perPage + 1;
      const end = Math.min(page * perPage, total);
      status.textContent = `Menampilkan ${start}–${end} dari ${total} model`;
    } else {
      status.textContent = "0 model";
    }
  }

  function setLoading(loading) {
    if (!results) return;
    results.classList.toggle("is-loading", loading);
    results.setAttribute("aria-busy", String(loading));
  }

  async function loadModels(page = currentPage) {
    const query = parameters(page);
    const requestId = ++modelsRequestNumber;
    setLoading(true);
    try {
      const response = await fetch(`/kie/api/models?${query.toString()}`, {
        headers: { Accept: "application/json" },
      });
      const data = await response.json();
      if (requestId !== modelsRequestNumber) return;
      if (!response.ok) throw new Error(data.error || "Gagal memuat model.");
      renderModels(data.models);
      updatePagination(data.page, data.pages, data.total, data.per_page);
    } catch (error) {
      if (requestId === modelsRequestNumber) status.textContent = error.message;
    } finally {
      if (requestId === modelsRequestNumber) setLoading(false);
    }
  }

  async function loadSuggestions(query, requestId) {
    if (!query.trim()) {
      showSuggestions([]);
      return;
    }
    try {
      const response = await fetch(`/kie/api/suggest?q=${encodeURIComponent(query)}`, {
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
    if (!value) content.classList.add("is-na");
    row.append(heading, content);
    container.append(row);
  }

  function setNote(container, message, isError) {
    container.replaceChildren();
    const note = document.createElement("p");
    note.className = isError ? "dialog__note dialog__note--error" : "dialog__note";
    note.textContent = message;
    container.append(note);
  }

  function variantTable(variants) {
    const table = document.createElement("table");
    table.className = "variant-table";
    const head = document.createElement("thead");
    const headRow = document.createElement("tr");
    for (const label of ["Varian", "Harga USD", "Unit", "Kredit", "Diskon", "falPrice", "Halaman"]) {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = label;
      headRow.append(cell);
    }
    head.append(headRow);
    table.append(head);
    const body = document.createElement("tbody");
    for (const variant of variants) {
      const row = document.createElement("tr");
      const values = [
        variant.variant || "—",
        formatPrice(variant.usd_price),
        variant.canonical_unit,
        `${variant.credit_price} kredit`,
        variant.discount_rate ? `${variant.discount_rate}%` : "—",
        variant.fal_price ? formatPrice(variant.fal_price) : "—",
      ];
      for (const value of values) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      const linkCell = document.createElement("td");
      if (variant.anchor) {
        const link = document.createElement("a");
        link.href = variant.anchor;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "Buka";
        linkCell.append(link);
      }
      row.append(linkCell);
      body.append(row);
    }
    table.append(body);
    return table;
  }

  function renderDetail(model) {
    detailContent.replaceChildren();
    const heading = document.createElement("p");
    heading.className = "model-id";
    heading.textContent = model.id;
    detailContent.append(heading);
    appendDetailField(detailContent, "Provider", model.provider);
    appendDetailField(detailContent, "Tipe", (model.types || []).join(", "));
    appendDetailField(detailContent, "Jumlah varian", String(model.variant_count ?? ""));
    appendDetailField(detailContent, "Unit", (model.units || []).join(", "));
    detailContent.append(variantTable(model.variants || []));
  }

  async function showDetail(modelId) {
    setNote(detailContent, "Memuat detail…", false);
    detailDialog.showModal();
    try {
      const response = await fetch(`/kie/api/models/${encodeURIComponent(modelId)}`, {
        headers: { Accept: "application/json" },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Detail model tidak tersedia.");
      document.querySelector("#detail-title").textContent = data.name;
      renderDetail(data);
    } catch (error) {
      setNote(detailContent, error.message, true);
    }
  }

  function renderComparison(models) {
    compareContent.replaceChildren();
    const summary = document.createElement("table");
    summary.className = "comparison-table";
    const head = document.createElement("thead");
    const headingRow = document.createElement("tr");
    for (const label of ["Informasi", models[0].name, models[1].name]) {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = label;
      headingRow.append(cell);
    }
    head.append(headingRow);
    summary.append(head);
    const body = document.createElement("tbody");
    const fields = [
      ["ID model", (model) => model.id],
      ["Provider", (model) => model.provider],
      ["Tipe", (model) => (model.types || []).join(", ")],
      ["Harga terendah", (model) => lowestCellContent(model.lowest)],
      ["Jumlah varian", (model) => String(model.variant_count ?? "")],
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
    summary.append(body);
    compareContent.append(summary);
    for (const model of models) {
      const title = document.createElement("h3");
      title.className = "dialog__subtitle";
      title.textContent = `Varian ${model.name}`;
      compareContent.append(title, variantTable(model.variants || []));
    }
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
    const row = checkbox.closest("tr");
    if (row) row.classList.toggle("is-selected", checkbox.checked);
    updateCompareCount();
  });

  if (compareButton) {
    compareButton.addEventListener("click", async () => {
      if (selectedModels.size !== 2) return;
      const query = new URLSearchParams();
      for (const id of selectedModels) query.append("model_id", id);
      setNote(compareContent, "Memuat perbandingan…", false);
      compareDialog.showModal();
      try {
        const response = await fetch(`/kie/api/compare?${query.toString()}`, {
          headers: { Accept: "application/json" },
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Perbandingan tidak tersedia.");
        renderComparison(data.models);
      } catch (error) {
        setNote(compareContent, error.message, true);
      }
    });
  }

  document.querySelectorAll("[data-close-dialog]").forEach((button) => {
    button.addEventListener("click", () => {
      document.getElementById(button.dataset.closeDialog).close();
    });
  });

  search.addEventListener("input", () => {
    const query = search.value;
    const requestId = ++requestNumber;
    currentPage = 1;
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      loadSuggestions(query, requestId);
      loadModels(1);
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
    loadModels(1);
  });
  for (const input of form.querySelectorAll('input[type="number"], select')) {
    input.addEventListener("input", () => loadModels(1));
    input.addEventListener("change", () => loadModels(1));
  }
  document.addEventListener("click", (event) => {
    if (!form.contains(event.target)) setSuggestionsVisible(false);
  });

  if (prevPage) {
    prevPage.addEventListener("click", () => {
      if (currentPage > 1) loadModels(currentPage - 1);
    });
  }
  if (nextPage) {
    nextPage.addEventListener("click", () => {
      if (currentPage < Number(pagination.dataset.pages)) loadModels(currentPage + 1);
    });
  }

  updatePagination(
    Number(pagination.dataset.page) || 1,
    Number(pagination.dataset.pages) || 1,
    Number(pagination.dataset.total) || 0,
    Number(pagination.dataset.perPage) || 25,
  );
  updateCompareCount();
})();
