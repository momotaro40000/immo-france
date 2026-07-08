// Background : fait les appels API cross-domain (autorisé ici) et renvoie au content script.

var API = "https://api.leboncoin.fr/finder/search";
var API_KEY = "ba0c2dad52b3ec";

browser.runtime.onMessage.addListener(function (msg) {
  if (msg.type !== "fetchPage") return;
  return fetch(API, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "api_key": API_KEY,
    },
    credentials: "include",
    body: JSON.stringify(msg.body),
  }).then(function (r) {
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(function (data) {
    return { ok: true, ads: (data && data.ads) || [], total: (data && data.total) || 0 };
  }).catch(function (e) {
    return { ok: false, error: e.message };
  });
});
