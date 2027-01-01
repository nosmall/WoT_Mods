function fieldLocalized(field, csKey, enKey) {
  if (state.lang === "cs") return field[csKey] || field[enKey] || "";
  return field[enKey] || field[csKey] || "";
}

function fieldKeyOf(path) {
  return Array.isArray(path) ? path.join(".") : String(path || "");
}

async function openModSettingsModal(mod) {
  const res = await callGo("guiGetModConfigReq", mod.id);
  if (!res || !res.ok || !res.data) {
    showToast((res && res.error) || t("err_generic"), "err");
    return;
  }
  const data = res.data;
  const body = [];

  if (data.game_running) {
    const warn = node("div", "inline-alert inline-alert-warn");
    const left = node("div", "alert-left");
    left.appendChild(svgIcon("ic-warn", "ic ic-sm"));
    left.appendChild(node("span", "", t("cfg_game_running")));
    warn.appendChild(left);
    body.push(warn);
  }
  if (!data.exists_on_disk && (data.schema_source === "manifest" || data.schema_source === "wotmod")) {
    body.push(node("p", "modal-note", t("cfg_precreate_note")));
  }
  if (data.schema_source === "wotmod") {
    body.push(node("p", "modal-note", t("cfg_wotmod_note")));
  } else if (data.schema_source === "inferred") {
    body.push(node("p", "modal-note", t("cfg_inferred_note")));
  }
  if (data.migrated_from_legacy) {
    body.push(node("p", "modal-note", t("cfg_legacy_note")));
  }
  if (data.config_path) {
    const pathBox = node("div", "cfg-path diag-mono", data.config_path);
    body.push(pathBox);
  }

  const readers = [];
  const sections = (data.schema && data.schema.sections) ? data.schema.sections : [];
  if (sections.length === 0) {
    body.push(node("div", "empty-state", t("cfg_empty")));
  }

  sections.forEach((sec) => {
    const secEl = node("div", "cfg-section");
    const title = state.lang === "cs" ? (sec.title_cs || sec.title_en || sec.id) : (sec.title_en || sec.title_cs || sec.id);
    secEl.appendChild(node("div", "diag-title", title));

    (sec.fields || []).forEach((field) => {
      const key = fieldKeyOf(field.path);
      const curVal = Object.prototype.hasOwnProperty.call(data.values || {}, key) ? data.values[key] : field.default;
      const label = fieldLocalized(field, "label_cs", "label_en") || key;
      const help = fieldLocalized(field, "help_cs", "help_en");

      const wrap = node("div", "cfg-field");
      if (field.type === "bool") {
        const row = node("label", "cfg-check");
        const input = document.createElement("input");
        input.type = "checkbox";
        input.checked = !!curVal;
        input.disabled = !!data.game_running;
        row.appendChild(input);
        const txt = node("div", "cfg-check-text");
        txt.appendChild(node("span", "cfg-label", label));
        if (help) txt.appendChild(node("span", "cfg-help", help));
        row.appendChild(txt);
        wrap.appendChild(row);
        readers.push(() => [key, !!input.checked]);
      } else if (field.type === "select") {
        const row = node("div", "cfg-row");
        const txt = node("div", "cfg-check-text");
        txt.appendChild(node("span", "cfg-label", label));
        if (help) txt.appendChild(node("span", "cfg-help", help));
        row.appendChild(txt);

        const sel = document.createElement("select");
        sel.className = "cfg-select";
        sel.disabled = !!data.game_running;
        (field.options || []).forEach((opt) => {
          const o = document.createElement("option");
          o.value = opt.value;
          o.textContent = state.lang === "cs" ? (opt.label_cs || opt.label_en || opt.value) : (opt.label_en || opt.label_cs || opt.value);
          if (String(curVal) === String(opt.value)) o.selected = true;
          sel.appendChild(o);
        });
        row.appendChild(sel);
        wrap.appendChild(row);
        readers.push(() => [key, sel.value]);
      } else if (field.type === "number" || field.type === "integer") {
        const row = node("div", "cfg-row");
        const txt = node("div", "cfg-check-text");
        txt.appendChild(node("span", "cfg-label", label));
        if (help) txt.appendChild(node("span", "cfg-help", help));
        row.appendChild(txt);

        const numWrap = node("div", "cfg-num-wrap");
        const input = document.createElement("input");
        input.type = "number";
        input.className = "cfg-input tabular";
        if (typeof field.min === "number") input.min = String(field.min);
        if (typeof field.max === "number") input.max = String(field.max);
        input.step = typeof field.step === "number" ? String(field.step) : (field.type === "integer" ? "1" : "0.1");
        input.value = curVal !== undefined && curVal !== null ? String(curVal) : "";
        input.disabled = !!data.game_running;
        numWrap.appendChild(input);
        if (field.unit) numWrap.appendChild(node("span", "cfg-unit", field.unit));
        row.appendChild(numWrap);
        wrap.appendChild(row);
        readers.push(() => {
          const parsed = field.type === "integer" ? parseInt(input.value, 10) : parseFloat(input.value);
          return [key, Number.isNaN(parsed) ? field.default : parsed];
        });
      } else {
        const row = node("div", "cfg-row");
        const txt = node("div", "cfg-check-text");
        txt.appendChild(node("span", "cfg-label", label));
        if (help) txt.appendChild(node("span", "cfg-help", help));
        row.appendChild(txt);

        const input = document.createElement("input");
        input.type = "text";
        input.className = "cfg-input cfg-hotkey";
        input.value = curVal !== undefined && curVal !== null ? String(curVal) : "";
        input.disabled = !!data.game_running;
        input.addEventListener("input", () => {
          input.value = input.value.toUpperCase();
        });
        row.appendChild(input);
        wrap.appendChild(row);
        readers.push(() => [key, input.value.trim().toUpperCase()]);
      }
      secEl.appendChild(wrap);
    });
    body.push(secEl);
  });

  const actions = [
    makeBtn(t("cfg_open_folder"), "btn btn-secondary", () => callGo("guiOpenModConfigFolderReq", mod.id))
  ];
  if (data.schema_source === "manifest" || data.schema_source === "wotmod") {
    const resetBtn = makeBtn(t("cfg_reset"), "btn btn-warning", () => {
      openModal(
        t("cfg_reset_title", { name: data.mod_name || mod.name }),
        [node("p", "modal-note", t("cfg_reset_body"))],
        [
          makeBtn(t("cancel"), "btn btn-secondary", () => openModSettingsModal(mod)),
          makeBtn(t("confirm"), "btn btn-warning", () =>
            execAction(t("cfg_saving"), () => callGo("guiResetModConfigReq", mod.id))
          )
        ]
      );
    });
    resetBtn.disabled = !!data.game_running;
    actions.push(resetBtn);
  }
  actions.push(makeBtn(t("cancel"), "btn btn-secondary", closeModal));

  const saveBtn = makeBtn(t("save"), "btn btn-accent", () => {
    const updates = {};
    readers.forEach((fn) => {
      const [k, v] = fn();
      updates[k] = v;
    });
    execAction(t("cfg_saving"), () => callGo("guiSaveModConfigReq", mod.id, JSON.stringify(updates)));
  });
  saveBtn.disabled = !!data.game_running || sections.length === 0;
  actions.push(saveBtn);

  openModal(t("cfg_modal_title", { name: data.mod_name || mod.name }), body, actions, true);
}
