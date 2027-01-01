function setStepState(elStep, cls) {
  elStep.classList.remove("running", "ok", "warn", "err");
  elStep.classList.add(cls);
}

function wireEvents() {
  el.refreshBtn.addEventListener("click", () => refreshAll(true, true));
  el.changeDirBtn.addEventListener("click", openPickDirModal);
  el.openModsBtn.addEventListener("click", () => callGo("guiOpenFolderReq", "mods"));
  el.cleanupStaleBtn.addEventListener("click", openCleanupStaleModal);
  el.updateAllBtn.addEventListener("click", openUpdateAllModal);
  el.diagBtn.addEventListener("click", openDiagnosticsModal);
  el.uninstallAllBtn.addEventListener("click", openUninstallAllModal);
  el.modalCloseBtn.addEventListener("click", closeModal);
  el.modalBackdrop.addEventListener("click", (e) => {
    if (e.target === el.modalBackdrop) closeModal();
  });
  el.updateNowBtn.addEventListener("click", openSelfUpdateModal);
  el.updateNotesBtn.addEventListener("click", () => {
    const url = state.snap && state.snap.manager_update && state.snap.manager_update.release_url;
    if (url) callGo("guiOpenUrlReq", url);
  });
  el.updateSkipBtn.addEventListener("click", async () => {
    const ver = state.snap && state.snap.manager_update && state.snap.manager_update.latest_version;
    if (ver) await callGo("guiSkipManagerUpdateReq", ver);
    await refreshAll(false, false);
  });

  el.langCS.addEventListener("click", async () => {
    state.lang = "cs";
    await callGo("guiSetLanguageReq", "cs");
    if (state.snap) renderSnapshot(state.snap);
  });
  el.langEN.addEventListener("click", async () => {
    state.lang = "en";
    await callGo("guiSetLanguageReq", "en");
    if (state.snap) renderSnapshot(state.snap);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeModal();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "r") {
      e.preventDefault();
      refreshAll(true, true);
    }
  });

  window.addEventListener("focus", pollGameState);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) pollGameState();
  });
  setInterval(pollGameState, 4000);
}

async function boot() {
  applyStaticTranslations();
  wireEvents();
  setStepState(el.stepEngine, "ok");

  try {
    const init = await callGo("guiInitReq");
    if (init && (init.language === "cs" || init.language === "en")) {
      state.lang = init.language;
      applyStaticTranslations();
    }
    setStepState(el.stepGame, init && init.detected_wot_dirs && init.detected_wot_dirs.length > 0 ? "ok" : "warn");
  } catch (err) {
    setStepState(el.stepGame, "err");
    el.bootError.textContent = String(err);
    el.bootError.classList.remove("hidden");
    el.bootContinueBtn.classList.remove("hidden");
  }

  const snap = await refreshAll(true, false);
  if (snap && snap.online) setStepState(el.stepGitHub, "ok");
  else setStepState(el.stepGitHub, "warn");

  setTimeout(() => {
    el.bootOverlay.classList.add("done");
  }, 240);
}

el.bootContinueBtn.addEventListener("click", () => el.bootOverlay.classList.add("done"));
boot();
