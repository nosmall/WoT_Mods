function applyStaticTranslations() {
  document.documentElement.lang = state.lang;
  el.bootTagline.textContent = t("boot_tagline");
  el.stepEngineLabel.textContent = t("boot_step_engine");
  el.stepGameLabel.textContent = t("boot_step_game");
  el.stepGitHubLabel.textContent = t("boot_step_github");
  el.bootContinueBtn.textContent = t("boot_continue");
  el.wotDirLabel.textContent = t("wot_dir");
  el.changeDirBtn.textContent = t("change_dir");
  el.openModsBtn.title = t("open_mods");
  el.gameVerLabel.textContent = t("game_version");
  el.releaseVerLabel.textContent = t("verified_wot");
  el.procLabel.textContent = t("game_state");
  el.cleanupStaleBtn.textContent = t("cleanup_stale");
  el.modsHeading.textContent = t("mods_heading");
  el.refreshBtn.title = t("refresh");
  el.menuTitle.textContent = t("menu_title");
  el.diagBtnLabel.textContent = t("diagnostics");
  el.uninstallAllLabel.textContent = t("uninstall_all");
  el.updateNotesBtn.textContent = t("manager_notes");
  el.langCS.classList.toggle("active", state.lang === "cs");
  el.langEN.classList.toggle("active", state.lang === "en");
}

function renderUpdateBanner(snap) {
  const upd = snap.manager_update;
  if (!upd || (!upd.available && !upd.schema_unsupported) || upd.skipped) {
    el.updateBanner.classList.add("hidden");
    return;
  }
  if (upd.schema_unsupported) {
    el.updateBannerText.textContent = t("manager_schema_text", {
      min: upd.min_manager_version || upd.latest_version,
      cur: upd.current_version
    });
  } else {
    el.updateBannerText.textContent = t("manager_update_text", {
      latest: upd.latest_version,
      cur: upd.current_version
    });
  }
  el.updateNowBtn.textContent = upd.can_self_update ? t("manager_update_now") : t("manager_download_web");
  el.updateSkipBtn.classList.toggle("hidden", !!upd.schema_unsupported);
  el.updateBanner.classList.remove("hidden");
}

function renderModCard(mod, snap) {
  const card = node("article", "mod-card");
  if (mod.status === "update_available") card.classList.add("status-update");
  else if (mod.status === "duplicate") card.classList.add("status-duplicate");
  else if (mod.status === "up_to_date") card.classList.add("status-ok");

  const top = node("div", "mod-top");
  const info = node("div", "mod-info");
  const titleRow = node("div", "mod-title-row");
  titleRow.appendChild(node("span", "mod-name", mod.name));

  let badgeClass = "status-badge badge-missing";
  let badgeText = t("status_not_installed");
  if (mod.status === "up_to_date") {
    badgeClass = "status-badge badge-ok";
    badgeText = t("status_up_to_date");
  } else if (mod.status === "update_available") {
    badgeClass = "status-badge badge-update";
    badgeText = t("status_update", { from: mod.installed_version || "?", to: mod.latest_version || "?" });
  } else if (mod.status === "duplicate") {
    badgeClass = "status-badge badge-dup";
    badgeText = t("status_duplicate");
  } else if (mod.status === "local_only") {
    badgeClass = "status-badge badge-ext";
    badgeText = t("status_local_only");
  }
  titleRow.appendChild(node("span", badgeClass, badgeText));
  info.appendChild(titleRow);

  const desc = state.lang === "cs" ? (mod.summary_cs || mod.summary_en) : (mod.summary_en || mod.summary_cs);
  if (desc) {
    const descEl = node("div", "mod-desc mod-desc-clamp", desc);
    if (state.expandedMods.has(mod.id)) descEl.classList.add("expanded");
    descEl.setAttribute("role", "button");
    descEl.tabIndex = 0;
    descEl.title = t("toggle_desc");
    const toggle = () => {
      if (state.expandedMods.has(mod.id)) {
        state.expandedMods.delete(mod.id);
        descEl.classList.remove("expanded");
      } else {
        state.expandedMods.add(mod.id);
        descEl.classList.add("expanded");
      }
      scheduleWindowResize();
    };
    descEl.addEventListener("click", toggle);
    descEl.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        toggle();
      }
    });
    info.appendChild(descEl);
  }

  const meta = node("div", "mod-meta tabular");
  if (mod.installed_version) meta.appendChild(node("span", "", t("installed_ver", { v: mod.installed_version })));
  if (mod.latest_version) meta.appendChild(node("span", "", t("latest_ver", { v: mod.latest_version })));
  if (mod.size_bytes > 0) meta.appendChild(node("span", "", formatBytes(mod.size_bytes)));
  if (mod.docs_url) {
    const link = node("button", "mod-link", "");
    link.type = "button";
    link.appendChild(node("span", "", t("readme")));
    link.appendChild(svgIcon("ic-ext", "ic ic-sm"));
    link.addEventListener("click", () => callGo("guiOpenUrlReq", mod.docs_url));
    meta.appendChild(link);
  }
  info.appendChild(meta);
  top.appendChild(info);

  const actions = node("div", "mod-actions");
  const blocked = !snap.wot_dir_valid || snap.game_running || state.busy;

  if (mod.can_install && mod.status !== "up_to_date") {
    let label = t("install");
    if (mod.status === "update_available") label = t("update");
    else if (mod.status === "duplicate") label = t("fix_dup");
    const installBtn = node("button", "btn btn-sm btn-accent", label);
    installBtn.type = "button";
    installBtn.disabled = blocked;
    installBtn.addEventListener("click", () => triggerInstallMod(mod));
    actions.appendChild(installBtn);
  }

  if (mod.can_configure) {
    const cfgBtn = node("button", "icon-btn icon-btn-sm", "");
    cfgBtn.type = "button";
    cfgBtn.title = t("mod_settings");
    cfgBtn.disabled = state.busy;
    cfgBtn.appendChild(svgIcon("ic-menu", "ic ic-sm"));
    cfgBtn.addEventListener("click", () => openModSettingsModal(mod));
    actions.appendChild(cfgBtn);
  }

  if (mod.can_uninstall) {
    const delBtn = node("button", "icon-btn icon-btn-sm btn-icon-danger", "");
    delBtn.type = "button";
    delBtn.title = t("uninstall");
    delBtn.disabled = blocked;
    delBtn.appendChild(svgIcon("ic-trash", "ic ic-sm"));
    delBtn.addEventListener("click", () => openUninstallModModal(mod));
    actions.appendChild(delBtn);
  }

  top.appendChild(actions);
  card.appendChild(top);
  return card;
}

function renderMenuCard(snap) {
  const menu = snap.menu;
  if (!menu || !menu.available) {
    el.menuCard.classList.add("hidden");
    return;
  }
  el.menuCard.classList.remove("hidden");

  let badgeClass = "status-badge badge-missing";
  let badgeText = t("menu_status_not_installed");
  if (menu.status === "managed_ok") {
    badgeClass = "status-badge badge-ok";
    badgeText = t("menu_status_managed_ok");
  } else if (menu.status === "managed_update") {
    badgeClass = "status-badge badge-update";
    badgeText = t("menu_status_managed_update");
  } else if (menu.status === "external") {
    badgeClass = "status-badge badge-ext";
    badgeText = t("menu_status_external");
  } else if (menu.status === "partial") {
    badgeClass = "status-badge badge-update";
    badgeText = t("menu_status_partial");
  }
  el.menuStatusBadge.className = badgeClass;
  el.menuStatusBadge.textContent = badgeText;

  let sub = t("menu_sub_desc", { present: menu.present_count, total: menu.total_count });
  if (menu.status === "external") sub = t("menu_ext_hint");
  else if (menu.bundle_size_bytes > 0) sub += " · " + formatBytes(menu.bundle_size_bytes);
  el.menuSub.textContent = sub;

  el.menuActions.textContent = "";
  const blocked = !snap.wot_dir_valid || snap.game_running || state.busy;
  if (menu.can_install) {
    const label = menu.status === "managed_update" ? t("update") : t("install");
    const btn = node("button", "btn btn-sm btn-secondary", label);
    btn.type = "button";
    btn.disabled = blocked;
    btn.addEventListener("click", () => triggerInstallMenu());
    el.menuActions.appendChild(btn);
  }
  if (menu.can_uninstall) {
    const del = node("button", "icon-btn icon-btn-sm btn-icon-danger", "");
    del.type = "button";
    del.title = t("uninstall");
    del.disabled = blocked;
    del.appendChild(svgIcon("ic-trash", "ic ic-sm"));
    del.addEventListener("click", () => openUninstallMenuModal());
    el.menuActions.appendChild(del);
  }
}

function renderSnapshot(snap) {
  applyStaticTranslations();
  renderUpdateBanner(snap);

  el.releaseMeta.textContent = snap.release_tag
    ? `${t("release_label")}: ${snap.release_tag}`
    : t("no_release");
  el.netPill.className = "pill " + (snap.online ? "pill-online" : "pill-offline");
  el.netLabel.textContent = snap.online ? t("online") : t("offline");

  el.wotDirValue.textContent = snap.wot_dir || t("wot_dir_missing");
  el.wotDirValue.title = snap.wot_dir || "";
  el.openModsBtn.disabled = !snap.wot_dir_valid || !snap.game_wot_version;

  el.gameVerValue.textContent = snap.game_wot_version || t("unknown");
  el.releaseVerValue.textContent = snap.release_wot_version || t("unknown");
  if (snap.game_running) {
    el.procValue.textContent = t("game_running");
    el.procValue.className = "meta-value value-danger";
  } else {
    el.procValue.textContent = t("game_closed");
    el.procValue.className = "meta-value value-ok";
  }

  if (snap.patch_mismatch) {
    el.mismatchText.textContent = t("patch_mismatch", {
      rel: snap.release_wot_version,
      game: snap.game_wot_version
    });
    el.mismatchAlert.classList.remove("hidden");
  } else {
    el.mismatchAlert.classList.add("hidden");
  }

  if (snap.stale_file_count > 0) {
    el.staleText.textContent = t("stale_alert", { count: snap.stale_file_count });
    el.staleAlert.classList.remove("hidden");
    el.cleanupStaleBtn.disabled = snap.game_running || state.busy;
  } else {
    el.staleAlert.classList.add("hidden");
  }

  el.modsCount.textContent = String(snap.mods ? snap.mods.length : 0);
  el.modsList.textContent = "";
  if (!snap.mods || snap.mods.length === 0) {
    el.modsList.appendChild(node("div", "empty-state", t("mods_empty_offline")));
  } else {
    snap.mods.forEach((m) => el.modsList.appendChild(renderModCard(m, snap)));
  }

  renderMenuCard(snap);

  const pending = (snap.update_count || 0) + (snap.missing_count || 0);
  const blocked = !snap.wot_dir_valid || snap.game_running || state.busy || !snap.release_tag;
  if (pending === 0 && snap.release_tag) {
    el.updateAllBtn.textContent = t("all_current");
    el.updateAllBtn.disabled = true;
    el.updateAllBtn.className = "btn btn-secondary";
  } else if (snap.update_count > 0) {
    el.updateAllBtn.textContent = t("update_all_n", { n: pending });
    el.updateAllBtn.disabled = blocked;
    el.updateAllBtn.className = "btn btn-accent";
  } else {
    el.updateAllBtn.textContent = t("install_all");
    el.updateAllBtn.disabled = blocked;
    el.updateAllBtn.className = "btn btn-accent";
  }
  el.uninstallAllBtn.disabled = !snap.wot_dir_valid || snap.game_running || state.busy || (snap.owned_count || 0) === 0;
  scheduleWindowResize();
}
