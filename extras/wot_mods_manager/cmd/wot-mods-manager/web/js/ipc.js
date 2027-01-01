let nextReqId = 1;
const pendingReqs = new Map();

window._guiResolve = function (id, payload) {
  const entry = pendingReqs.get(id);
  if (!entry) return;
  pendingReqs.delete(id);
  entry.resolve(payload);
};

function callGo(name, ...args) {
  const id = nextReqId++;
  return new Promise((resolve, reject) => {
    pendingReqs.set(id, { resolve, reject });
    window[name](id, ...args).catch((err) => {
      pendingReqs.delete(id);
      reject(err);
    });
  });
}

async function refreshAll(fetchOnline, manual) {
  if (state.busy) return;
  if (manual) el.refreshBtn.classList.add("spinning");
  try {
    const snap = await callGo("guiRefreshReq", !!fetchOnline);
    state.snap = snap;
    if (snap.language === "cs" || snap.language === "en") {
      state.lang = snap.language;
    }
    setError(snap.wot_dir_error || "");
    renderSnapshot(snap);
    return snap;
  } catch (err) {
    setError(String(err));
    return null;
  } finally {
    if (manual) {
      setTimeout(() => el.refreshBtn.classList.remove("spinning"), 350);
    }
  }
}

async function pollGameState() {
  if (state.busy || !state.snap || document.hidden || typeof window.guiGameStateReq !== "function") return;
  try {
    const res = await callGo("guiGameStateReq");
    if (res && typeof res.game_running === "boolean" && res.game_running !== state.snap.game_running) {
      state.snap.game_running = res.game_running;
      renderSnapshot(state.snap);
    }
  } catch (_) {}
}

async function execAction(busyLabel, fn, opts) {
  closeModal();
  setBusy(true, busyLabel);
  try {
    const res = await fn();
    if (!res || !res.ok) {
      if (res && res.code === "cancelled") {
        setBusy(false);
        return res;
      }
      if (res && res.code === "patch_mismatch" && opts && opts.onMismatch) {
        setBusy(false);
        opts.onMismatch();
        return res;
      }
      if (res && res.code === "game_running") {
        showToast(t("err_game_running"), "err");
        setError(t("err_game_running"));
        return res;
      }
      const msg = (res && res.error) || t("err_generic");
      showToast(msg, "err");
      setError(msg);
      return res;
    }
    setError("");
    if (res.should_quit) {
      showToast(t("self_updating_quit"), "ok");
      return res;
    }
    if (typeof res.removed_count === "number" && opts && opts.showRemoved) {
      showToast(t("done_removed", { n: res.removed_count }), "ok");
    } else {
      showToast(t("done"), "ok");
    }
    return res;
  } catch (err) {
    const msg = String(err);
    setError(msg);
    showToast(msg, "err");
    return null;
  } finally {
    setBusy(false);
    await refreshAll(false, false);
  }
}
