// Hält den Ein/Aus-Zustand und überträgt ihn auf die Blockierregeln.
// Das Blockieren selbst macht der Browser anhand von rules/rules.json.
const api = globalThis.browser ?? globalThis.chrome;

// YouTube braucht eigene Skripte, weil Werbung und Video vom selben Server kommen.
const YOUTUBE = ["*://www.youtube.com/*", "*://m.youtube.com/*"];
const SCRIPTS = [
  { id: "yt-prune", matches: YOUTUBE, js: ["youtube/prune.js"], runAt: "document_start", world: "MAIN" },
  { id: "yt-page", matches: YOUTUBE, js: ["youtube/skip.js"], css: ["youtube/hide.css"], runAt: "document_start" },
];

async function applyYouTube(enabled) {
  const registered = (await api.scripting.getRegisteredContentScripts()).map((s) => s.id);
  for (const script of SCRIPTS) {
    try {
      if (enabled && !registered.includes(script.id)) {
        await api.scripting.registerContentScripts([script]);
      } else if (!enabled && registered.includes(script.id)) {
        await api.scripting.unregisterContentScripts({ ids: [script.id] });
      }
    } catch (error) {
      console.warn(`YouTube-Skript ${script.id}:`, error);
    }
  }
}

async function isEnabled() {
  const { enabled = true } = await api.storage.local.get("enabled");
  return enabled;
}

// Aufrufe nacheinander ausführen, damit sich Ereignisse nicht überholen.
let queue = Promise.resolve();
function apply(enabled) {
  const result = queue.then(() => applyNow(enabled));
  queue = result.catch(() => {});
  return result;
}

async function applyNow(enabled) {
  await api.declarativeNetRequest.updateEnabledRulesets(
    enabled ? { enableRulesetIds: ["blocklist"] } : { disableRulesetIds: ["blocklist"] }
  );
  await applyYouTube(enabled);
  try {
    // Zahl der blockierten Anfragen pro Tab direkt am Symbol anzeigen.
    await api.declarativeNetRequest.setExtensionActionOptions({
      displayActionCountAsBadgeText: enabled,
    });
  } catch (error) {
    console.warn("Zähler am Symbol nicht verfügbar:", error);
  }
  await api.action.setBadgeBackgroundColor({ color: enabled ? "#cc2936" : "#777777" });
  await api.action.setBadgeText({ text: enabled ? "" : "AUS" });
}

// Nach Installation, Update oder Browserstart den gespeicherten Zustand herstellen.
const restore = async () => apply(await isEnabled());
api.runtime.onInstalled.addListener(restore);
api.runtime.onStartup.addListener(restore);

api.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type !== "setEnabled") return false;
  const enabled = Boolean(message.enabled);
  apply(enabled)
    .then(() => api.storage.local.set({ enabled }))
    .then(() => sendResponse({ ok: true }))
    .catch((error) => sendResponse({ ok: false, error: String(error) }));
  return true; // Antwort kommt asynchron
});
