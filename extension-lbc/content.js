// Content script (v4) : construit le filtre depuis l'URL, demande chaque page
// au background (qui fait l'appel API), dédoublonne, télécharge un seul JSON.

(function () {
  "use strict";

  function filtersFromUrl() {
    var u = new URL(location.href);
    var enums = { ad_type: ["offer"] };
    var ranges = {};
    var ret = u.searchParams.get("real_estate_type");
    if (ret) enums.real_estate_type = ret.split(",");
    var sell = u.searchParams.get("immo_sell_type");
    if (sell) enums.immo_sell_type = sell.split(",");

    function range(name, param) {
      var v = u.searchParams.get(param);
      if (!v) return;
      var parts = v.split("-");
      var r = {};
      if (parts[0] && parts[0] !== "min") r.min = parseInt(parts[0], 10);
      if (parts[1] && parts[1] !== "max") r.max = parseInt(parts[1], 10);
      if (Object.keys(r).length) ranges[name] = r;
    }
    range("price", "price");
    range("square", "square");
    range("land_plot_surface", "land_plot_surface");

    return { category: { id: u.searchParams.get("category") || "9" }, enums: enums, ranges: ranges };
  }

  function bodyForPage(page) {
    return {
      filters: filtersFromUrl(),
      limit: 35,
      limit_alu: 3,
      offset: (page - 1) * 35,
      sort_by: "price",
      sort_order: "asc",
    };
  }

  function download(ads) {
    var blob = new Blob([JSON.stringify({ ads: ads }, null, 2)], { type: "application/json" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    var stamp = new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-");
    a.href = url;
    a.download = "lbc_maisons_all_" + ads.length + "_" + stamp + ".json";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function makeUI() {
    if (document.getElementById("lbc-box")) return;
    var box = document.createElement("div");
    box.id = "lbc-box";
    box.style.cssText = "position:fixed;bottom:20px;right:20px;z-index:999999;display:flex;flex-direction:column;gap:6px;align-items:flex-end;font-family:sans-serif";

    var info = document.createElement("div");
    info.style.cssText = "background:#222;color:#fff;padding:4px 10px;border-radius:6px;font-size:12px;max-width:280px;text-align:right";
    info.textContent = "prêt — nb de pages puis clique";

    var row = document.createElement("div");
    row.style.cssText = "display:flex;gap:6px;align-items:center";

    var input = document.createElement("input");
    input.type = "number"; input.min = "1"; input.max = "60"; input.value = "6";
    input.style.cssText = "width:52px;padding:8px;border:none;border-radius:6px;font-size:14px;text-align:center";

    var btn = document.createElement("button");
    btn.textContent = "⬇ Tout exporter";
    btn.style.cssText = "padding:12px 18px;background:#c0392b;color:#fff;border:none;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,0.25)";

    btn.addEventListener("click", function () {
      var nPages = Math.max(1, Math.min(60, parseInt(input.value, 10) || 1));
      btn.disabled = true; btn.style.opacity = "0.6";
      var all = [], seen = {}, page = 1;

      function step() {
        info.textContent = "page " + page + "/" + nPages + "… (" + all.length + " annonces)";
        browser.runtime.sendMessage({ type: "fetchPage", body: bodyForPage(page) })
          .then(function (res) {
            if (!res || !res.ok) throw new Error(res ? res.error : "pas de réponse");
            var added = 0;
            for (var i = 0; i < res.ads.length; i++) {
              var id = res.ads[i].list_id;
              if (!seen[id]) { seen[id] = true; all.push(res.ads[i]); added++; }
            }
            page++;
            if (page > nPages || res.ads.length === 0 || added === 0) {
              download(all);
              info.textContent = "✓ terminé : " + all.length + " annonces (" + (res.total || "?") + " au total sur LBC)";
              btn.disabled = false; btn.style.opacity = "1";
            } else {
              setTimeout(step, 1200);
            }
          })
          .catch(function (e) {
            info.textContent = "erreur page " + page + " : " + e.message + (all.length ? " — export partiel" : "");
            if (all.length) download(all);
            btn.disabled = false; btn.style.opacity = "1";
          });
      }
      step();
    });

    row.appendChild(input); row.appendChild(btn);
    box.appendChild(info); box.appendChild(row);
    document.body.appendChild(box);
  }

  makeUI();
})();
