const state = {
  lang: "cs",
  busy: false,
  snap: null,
  expandedMods: new Set(),
  lastToastTimer: null,
  resizeTimer: null
};

const el = {};

[
  "bootOverlay", "bootTagline", "stepEngine", "stepEngineLabel", "stepGame",
  "stepGameLabel", "stepGitHub", "stepGitHubLabel", "bootError", "bootContinueBtn",
  "updateBanner", "updateBannerText", "updateNowBtn", "updateNotesBtn", "updateSkipBtn",
  "errorBanner", "busyBanner", "busyText",
  "releaseMeta", "netPill", "netLabel", "langCS", "langEN",
  "wotDirLabel", "wotDirValue", "changeDirBtn", "openModsBtn",
  "gameVerLabel", "gameVerValue", "releaseVerLabel", "releaseVerValue",
  "procLabel", "procValue", "mismatchAlert", "mismatchText",
  "staleAlert", "staleText", "cleanupStaleBtn",
  "modsHeading", "modsCount", "refreshBtn", "modsList",
  "menuCard", "menuTitle", "menuStatusBadge", "menuSub", "menuActions",
  "updateAllBtn", "diagBtn", "diagBtnLabel", "uninstallAllBtn", "uninstallAllLabel",
  "modalBackdrop", "modalCard", "modalTitle", "modalCloseBtn", "modalBody", "modalActions",
  "toast"
].forEach((id) => {
  el[id] = document.getElementById(id);
});

function node(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function svgIcon(symbolId, className) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", className || "ic ic-sm");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", "#" + symbolId);
  svg.appendChild(use);
  return svg;
}

function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return "";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KB";
  return (bytes / (1024 * 1024)).toFixed(2) + " MB";
}

function setError(msg) {
  if (!msg) {
    el.errorBanner.classList.add("hidden");
    el.errorBanner.textContent = "";
    return;
  }
  el.errorBanner.textContent = msg;
  el.errorBanner.classList.remove("hidden");
}

function setBusy(busy, label) {
  state.busy = busy;
  el.busyText.textContent = label || "";
  el.busyBanner.classList.toggle("hidden", !busy);
  [el.refreshBtn, el.updateAllBtn, el.uninstallAllBtn, el.changeDirBtn, el.cleanupStaleBtn, el.updateNowBtn].forEach((btn) => {
    if (btn) btn.disabled = busy;
  });
  document.querySelectorAll(".mod-card button, .menu-card button").forEach((btn) => {
    if (busy) btn.disabled = true;
  });
  if (!busy && state.snap) {
    renderSnapshot(state.snap);
  }
}

function showToast(msg, kind) {
  clearTimeout(state.lastToastTimer);
  el.toast.textContent = msg;
  el.toast.className = "toast " + (kind || "ok");
  state.lastToastTimer = setTimeout(() => {
    el.toast.classList.add("hidden");
  }, 3400);
}

function scheduleWindowResize() {
  clearTimeout(state.resizeTimer);
  state.resizeTimer = setTimeout(() => {
    if (typeof window.guiResizeReq !== "function") return;
    const modCount = state.snap && state.snap.mods ? state.snap.mods.length : 2;
    const desired = 345 + Math.min(modCount, 5) * 78 + (el.updateBanner.classList.contains("hidden") ? 0 : 48) + (el.menuCard.classList.contains("hidden") ? 0 : 62);
    window.guiResizeReq(Math.max(460, Math.min(desired, 820)));
  }, 80);
}

function copyText(text) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(() => showToast(t("copied"), "ok")).catch(() => fallbackCopy(text));
    return;
  }
  fallbackCopy(text);
}

function fallbackCopy(text) {
  const ta = node("textarea", "copy-fallback");
  ta.value = text;
  document.body.appendChild(ta);
  ta.select();
  try {
    document.execCommand("copy");
    showToast(t("copied"), "ok");
  } catch (_) {}
  document.body.removeChild(ta);
}
