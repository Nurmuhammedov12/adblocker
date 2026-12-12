const api = globalThis.browser ?? globalThis.chrome;
const isSafari = api.runtime.getURL("").startsWith("safari-web-extension:");

const toggle = document.getElementById("toggle");
const count = document.getElementById("count");
const status = document.getElementById("status");
const reload = document.getElementById("reload");

let tabId;
let safariCount; // nur einmal abfragen, getMatchedRules ist limitiert

async function blockedCount() {
  const badge = await api.action.getBadgeText({ tabId });
  if (/^\d+\+?$/.test(badge)) return badge;
  if (isSafari) {
    try {
      safariCount ??= (await api.declarativeNetRequest.getMatchedRules({ tabId })).rulesMatchedInfo.length;
      return safariCount;
    } catch {
      return "–";
    }
  }
  return 0;
}

async function render() {
  const { enabled = true } = await api.storage.local.get("enabled");
  toggle.checked = enabled;
  status.textContent = enabled ? "Adblocker ist aktiv" : "Adblocker ist pausiert";
  count.textContent = enabled ? await blockedCount() : "–";
}

toggle.addEventListener("change", async () => {
  toggle.disabled = true;
  const response = await api.runtime.sendMessage({ type: "setEnabled", enabled: toggle.checked });
  toggle.disabled = false;
  await render();
  if (response?.ok) reload.hidden = false;
  else status.textContent = "Umschalten fehlgeschlagen";
});

reload.addEventListener("click", async () => {
  await api.tabs.reload(tabId);
  safariCount = undefined;
  reload.hidden = true;
});

(async () => {
  [{ id: tabId }] = await api.tabs.query({ active: true, currentWindow: true });
  await render();
  setInterval(render, 1000); // Zähler läuft mit, solange das Popup offen ist
})();
