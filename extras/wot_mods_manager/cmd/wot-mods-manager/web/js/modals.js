function openModal(title, bodyEls, actionBtns, wide) {
  el.modalTitle.textContent = title;
  el.modalCard.classList.toggle("modal-wide", !!wide);
  el.modalBody.textContent = "";
  bodyEls.forEach((b) => el.modalBody.appendChild(b));
  el.modalActions.textContent = "";
  actionBtns.forEach((btn) => el.modalActions.appendChild(btn));
  el.modalBackdrop.classList.remove("hidden");
}

function closeModal() {
  el.modalBackdrop.classList.add("hidden");
  el.modalBody.textContent = "";
  el.modalActions.textContent = "";
}

function makeBtn(label, className, onClick) {
  const b = node("button", className, label);
  b.type = "button";
  b.addEventListener("click", onClick);
  return b;
}

function makeCheckRow(label, checked) {
  const row = node("label", "check-row");
  const input = document.createElement("input");
  input.type = "checkbox";
  input.checked = !!checked;
  row.appendChild(input);
  row.appendChild(node("span", "", label));
  return { row, input };
}

function triggerInstallMod(mod, force) {
  const snap = state.snap;
  if (!force && snap && mod.patch_mismatch) {
    openModal(
      t("modal_mismatch_title"),
      [node("p", "modal-note", t("modal_mismatch_body", { rel: mod.verified_wot_version, game: snap.game_wot_version }))],
      [
        makeBtn(t("cancel"), "btn btn-secondary", closeModal),
        makeBtn(t("modal_mismatch_confirm"), "btn btn-accent", () => triggerInstallMod(mod, true))
      ]
    );
    return;
  }
  execAction(
    t("busy_install", { name: mod.name }),
    () => callGo("guiInstallModReq", mod.id, !!force),
    { onMismatch: () => triggerInstallMod(mod, false) }
  );
}

function triggerInstallMenu(force) {
  const snap = state.snap;
  if (!force && snap && snap.patch_mismatch) {
    openModal(
      t("modal_mismatch_title"),
      [node("p", "modal-note", t("modal_mismatch_body", { rel: snap.release_wot_version, game: snap.game_wot_version }))],
      [
        makeBtn(t("cancel"), "btn btn-secondary", closeModal),
        makeBtn(t("modal_mismatch_confirm"), "btn btn-accent", () => triggerInstallMenu(true))
      ]
    );
    return;
  }
  execAction(
    t("busy_install", { name: t("menu_title") }),
    () => callGo("guiInstallMenuReq", !!force),
    { onMismatch: () => triggerInstallMenu(false) }
  );
}

function openUpdateAllModal() {
  const snap = state.snap;
  if (!snap) return;
  const body = [];
  if (snap.patch_mismatch) {
    body.push(node("p", "modal-note", t("modal_mismatch_body", { rel: snap.release_wot_version, game: snap.game_wot_version })));
  }
  let menuChk = null;
  if (snap.menu && snap.menu.available && snap.menu.can_install && snap.menu.status !== "external") {
    menuChk = makeCheckRow(t("chk_include_menu"), snap.menu.status === "not_installed" || snap.menu.status === "managed_update");
    body.push(menuChk.row);
  }
  if (body.length === 0) {
    execAction(t("busy_update_all"), () => callGo("guiUpdateAllReq", false, false));
    return;
  }
  const confirmLabel = snap.patch_mismatch ? t("modal_mismatch_confirm") : t("confirm");
  openModal(
    t("modal_update_all_title"),
    body,
    [
      makeBtn(t("cancel"), "btn btn-secondary", closeModal),
      makeBtn(confirmLabel, "btn btn-accent", () => {
        const inc = menuChk ? menuChk.input.checked : false;
        execAction(t("busy_update_all"), () => callGo("guiUpdateAllReq", inc, !!snap.patch_mismatch));
      })
    ]
  );
}

function openUninstallModModal(mod) {
  const snap = state.snap;
  const chk = makeCheckRow(t("chk_delete_config"), false);
  const body = [
    node("p", "modal-note", t("modal_uninstall_mod_body", { ver: snap ? snap.game_wot_version : "?" }))
  ];
  if (mod.has_config) body.push(chk.row);
  openModal(
    t("modal_uninstall_mod_title", { name: mod.name }),
    body,
    [
      makeBtn(t("cancel"), "btn btn-secondary", closeModal),
      makeBtn(t("uninstall"), "btn btn-danger", () =>
        execAction(t("busy_uninstall"), () => callGo("guiUninstallModReq", mod.id, chk.input.checked), { showRemoved: true })
      )
    ]
  );
}

function openUninstallMenuModal() {
  openModal(
    t("menu_title"),
    [node("p", "modal-note", t("menu_sub_desc", { present: state.snap.menu.present_count, total: state.snap.menu.total_count }))],
    [
      makeBtn(t("cancel"), "btn btn-secondary", closeModal),
      makeBtn(t("uninstall"), "btn btn-danger", () =>
        execAction(t("busy_uninstall"), () => callGo("guiUninstallMenuReq"), { showRemoved: true })
      )
    ]
  );
}

function openUninstallAllModal() {
  const snap = state.snap;
  const chkCfg = makeCheckRow(t("chk_delete_config"), false);
  const chkMenu = makeCheckRow(t("chk_delete_menu"), false);
  const body = [
    node("p", "modal-note", t("modal_uninstall_all_body", { ver: snap ? snap.game_wot_version : "?" })),
    chkCfg.row
  ];
  if (snap && snap.menu && snap.menu.can_uninstall) {
    body.push(chkMenu.row);
  }
  openModal(
    t("modal_uninstall_all_title"),
    body,
    [
      makeBtn(t("cancel"), "btn btn-secondary", closeModal),
      makeBtn(t("uninstall_all"), "btn btn-danger", () =>
        execAction(
          t("busy_uninstall"),
          () => callGo("guiUninstallAllReq", chkCfg.input.checked, chkMenu.input.checked),
          { showRemoved: true }
        )
      )
    ]
  );
}

function openCleanupStaleModal() {
  const snap = state.snap;
  if (!snap || !snap.stale_folders || snap.stale_folders.length === 0) return;
  const lines = snap.stale_folders.map((f) => `${f.version}/ -> ${f.files.join(", ")}`).join("\n");
  openModal(
    t("modal_stale_title"),
    [
      node("p", "modal-note", t("modal_stale_body")),
      node("pre", "msg-pre", lines)
    ],
    [
      makeBtn(t("cancel"), "btn btn-secondary", closeModal),
      makeBtn(t("cleanup_stale"), "btn btn-warning", () =>
        execAction(t("busy_cleanup"), () => callGo("guiCleanupStaleReq"), { showRemoved: true })
      )
    ]
  );
}

function openPickDirModal() {
  const snap = state.snap;
  const body = [];
  if (snap && snap.detected_wot_dirs && snap.detected_wot_dirs.length > 0) {
    snap.detected_wot_dirs.forEach((d) => {
      const btn = node("button", "btn btn-secondary detect-btn", "");
      btn.type = "button";
      btn.appendChild(node("span", "diag-mono", d.path));
      btn.appendChild(node("span", "status-badge badge-ok tabular", d.version || d.source));
      btn.addEventListener("click", () =>
        execAction(t("busy_refresh"), () => callGo("guiSetWotDirReq", d.path))
      );
      body.push(btn);
    });
  }
  openModal(
    t("modal_dir_title"),
    body,
    [
      makeBtn(t("cancel"), "btn btn-secondary", closeModal),
      makeBtn(t("modal_dir_browse"), "btn btn-accent", () =>
        execAction(t("busy_refresh"), () => callGo("guiPickWotDirReq", t("pick_dir_title")))
      )
    ]
  );
}

function openSelfUpdateModal() {
  const upd = state.snap && state.snap.manager_update;
  if (!upd) return;
  if (!upd.can_self_update) {
    openModal(
      t("modal_self_update_title"),
      [node("p", "modal-note", t("modal_self_update_ro"))],
      [
        makeBtn(t("cancel"), "btn btn-secondary", closeModal),
        makeBtn(t("manager_download_web"), "btn btn-accent", () => {
          if (upd.release_url) callGo("guiOpenUrlReq", upd.release_url);
          closeModal();
        })
      ]
    );
    return;
  }
  openModal(
    t("modal_self_update_title"),
    [node("p", "modal-note", t("modal_self_update_body", { latest: upd.latest_version }))],
    [
      makeBtn(t("cancel"), "btn btn-secondary", closeModal),
      makeBtn(t("manager_update_now"), "btn btn-accent", () =>
        execAction(t("busy_self_update"), () => callGo("guiSelfUpdateReq"))
      )
    ]
  );
}

function diagRow(k, v, mono) {
  const r = node("div", "diag-row");
  r.appendChild(node("span", "diag-key", k));
  r.appendChild(node("span", mono ? "diag-mono diag-val" : "diag-val", v || "—"));
  return r;
}

function openDiagnosticsModal() {
  const snap = state.snap;
  if (!snap || !snap.diag) return;
  const d = snap.diag;
  const secApp = node("div", "diag-section");
  secApp.appendChild(node("div", "diag-title", t("diag_section_app")));
  secApp.appendChild(diagRow(t("diag_gui_ver"), `${d.gui_version} (${d.gui_build_date || "local"})`, false));
  if (d.repo_url) {
    const repoRow = node("div", "diag-row");
    repoRow.appendChild(node("span", "diag-key", t("diag_author_repo")));
    const linkBtn = node("button", "mod-link", "");
    linkBtn.type = "button";
    linkBtn.appendChild(node("span", "", `${d.author || "nosmall"} / WoT_Mods`));
    linkBtn.appendChild(svgIcon("ic-ext", "ic ic-sm"));
    linkBtn.addEventListener("click", () => callGo("guiOpenUrlReq", d.repo_url));
    repoRow.appendChild(linkBtn);
    secApp.appendChild(repoRow);
  }
  secApp.appendChild(diagRow(t("diag_data_dir"), `${d.portable_fallback ? t("diag_mode_fallback") : t("diag_mode_portable")}\n${d.data_dir}`, true));
  secApp.appendChild(diagRow(t("diag_exe_path"), d.exe_path, true));

  const secGame = node("div", "diag-section");
  secGame.appendChild(node("div", "diag-title", t("diag_section_game")));
  secGame.appendChild(diagRow(t("diag_manifest_src"), d.manifest_source || "cache", false));
  secGame.appendChild(diagRow(t("diag_manifest_etag"), d.manifest_etag || "—", true));
  secGame.appendChild(diagRow(t("diag_wot_src"), d.wot_version_source || "—", false));
  secGame.appendChild(diagRow(t("diag_mods_dir"), d.active_mods_dir || "—", true));
  secGame.appendChild(diagRow(t("diag_pkg_count"), String(d.active_pkg_count || 0), false));
  if (d.last_error) secGame.appendChild(diagRow(t("diag_last_err"), d.last_error, true));

  const rawText = JSON.stringify(d, null, 2);
  openModal(
    t("diag_title"),
    [secApp, secGame],
    [
      makeBtn(t("copy"), "btn btn-secondary", () => copyText(rawText)),
      makeBtn(t("close"), "btn btn-accent", closeModal)
    ],
    true
  );
}
