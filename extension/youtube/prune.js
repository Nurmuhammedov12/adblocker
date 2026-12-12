// Läuft im JavaScript-Kontext von YouTube selbst (world: MAIN) und entfernt die
// Werbedaten aus den Player-Antworten, bevor der Player sie liest.
(() => {
  const AD_KEYS = ["adPlacements", "playerAds", "adSlots"];

  function strip(data) {
    if (!data || typeof data !== "object") return;
    for (const key of AD_KEYS) delete data[key];
    if (data.playerResponse) strip(data.playerResponse);
  }

  function prune(data) {
    if (Array.isArray(data)) data.forEach(strip);
    else strip(data);
    return data;
  }

  // 1) Antworten, die als Text geladen und dann geparst werden
  const parse = JSON.parse;
  JSON.parse = function (...args) {
    return prune(parse.apply(this, args));
  };

  // 2) fetch(...).then(response => response.json())
  const json = Response.prototype.json;
  Response.prototype.json = function (...args) {
    return json.apply(this, args).then(prune);
  };

  // 3) Daten des ersten Videos, die direkt in der HTML-Seite stehen
  let initial = prune(window.ytInitialPlayerResponse);
  Object.defineProperty(window, "ytInitialPlayerResponse", {
    configurable: true,
    enumerable: true,
    get: () => initial,
    set: (value) => { initial = prune(value); },
  });
})();
