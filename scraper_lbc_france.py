#!/usr/bin/env python3
"""
Scraper Leboncoin → Supabase — version France
Cousin du scraper_sumai.py japonais, même mécanique (upsert par url + miniatures).

Cherche les maisons a moins de 30 000 EUR, >= 70 m2 habitables, >= 800 m2 de
terrain, France entiere. Calcule une estimation MaPrimeRenov' (profil tres
modeste) et pousse le tout dans la table Supabase `listings_fr`.

Usage :
    python scraper_lbc_france.py
    python scraper_lbc_france.py --cookie "datadome=..."   # si LBC bloque
    python scraper_lbc_france.py --input-json ads.json      # rejouer hors ligne
    python scraper_lbc_france.py --dry-run                  # sans ecrire dans Supabase
"""
from __future__ import annotations

import argparse

import json
import time
from typing import Iterable, Mapping

import requests

try:
    from supabase import create_client
except ImportError:
    create_client = None

# ── CONFIG ────────────────────────────────────────────────────────────────────

SB_URL = "https://obhpugsucgtwbmqrfdzr.supabase.co"
SB_KEY = "sb_publishable_Dkbl8hh9OyOlmOqIEVAzbg_yfvvqpaj"
TABLE = "listings_fr"

PRICE_MAX = 30_000
SURFACE_MIN = 70
TERRAIN_MIN = 800
PAGE_SIZE = 35
MAX_PAGES = 25

LBC_FINDER_URL = "https://api.leboncoin.fr/finder/search"
LBC_API_KEY = "ba0c2dad52b3ec"  # cle publique du front web leboncoin
LBC_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"

# MaPrimeRenov' 2026, parcours accompagne, profil "bleu" (tres modeste / RSA).
# Prise en charge 80 % des travaux, plafond selon saut de classes DPE.
MPR_BLEU_RATE = 0.80
MPR_CAP_BY_JUMP = {2: 40_000, 3: 40_000, 4: 40_000}  # plafond ramene a 40k en 2026
DPE_ORDER = ["A", "B", "C", "D", "E", "F", "G"]


# ── PARSING ───────────────────────────────────────────────────────────────────

def _attr(ad: Mapping, *keys: str):
    attrs = ad.get("attributes")
    if not isinstance(attrs, list):
        return None
    wanted = {k.casefold() for k in keys}
    for a in attrs:
        if isinstance(a, Mapping) and str(a.get("key") or "").casefold() in wanted:
            v = a.get("value")
            if v not in (None, ""):
                return v
    return None


def _num(v):
    try:
        return float(str(v).replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return None


def estimate_mpr(dpe: str | None) -> dict:
    """Estimation grossiere MaPrimeRenov' pour un profil bleu.

    Si DPE E/F/G : saut de 2 classes suppose -> 80 % de 40k = 32k plafond.
    Si DPE inconnu : on renvoie une estimation "si classee G" a confirmer.
    """
    dpe_norm = (dpe or "").strip().upper()
    if dpe_norm in ("E", "F", "G"):
        aid = MPR_BLEU_RATE * MPR_CAP_BY_JUMP[2]
        return {"eligible": True, "montant_estime": round(aid), "hypothese": f"DPE {dpe_norm}, saut 2 classes"}
    if dpe_norm in ("A", "B", "C", "D"):
        return {"eligible": False, "montant_estime": 0, "hypothese": f"DPE {dpe_norm} non prioritaire 2026"}
    # DPE inconnu -> estimation optimiste si passoire
    aid = MPR_BLEU_RATE * MPR_CAP_BY_JUMP[2]
    return {"eligible": None, "montant_estime": round(aid), "hypothese": "DPE inconnu, estimation si classee G"}


def parse_ad(ad: Mapping) -> dict | None:
    price = ad.get("price")
    if isinstance(price, list):
        price = price[0] if price else None
    if ad.get("price_cents") is not None:
        price = float(ad["price_cents"]) / 100.0
    price = _num(price)
    surface = _num(_attr(ad, "square", "surface", "living_area") or ad.get("surface"))
    terrain = _num(_attr(ad, "land_plot_surface", "land_surface", "terrain"))
    if price is None or not (0 < price <= PRICE_MAX):
        return None
    if surface is None or surface < SURFACE_MIN:
        return None
    # Terrain : on garde aussi les annonces sans terrain renseigne (a verifier soi-meme).
    # On ne recale que si le terrain est explicitement plus petit que le minimum.
    if terrain is not None and terrain < TERRAIN_MIN:
        return None

    loc = ad.get("location") if isinstance(ad.get("location"), Mapping) else {}
    dpe = _attr(ad, "energy_rate", "energy_class", "dpe")
    dpe = str(dpe).strip().upper() if dpe else None
    if dpe not in DPE_ORDER:
        dpe = None

    url = ad.get("url") or ""
    if url and not str(url).startswith("http"):
        url = f"https://www.leboncoin.fr{url}"
    if not url and ad.get("list_id"):
        url = f"https://www.leboncoin.fr/ad/ventes_immobilieres/{ad['list_id']}"

    images = ad.get("images") if isinstance(ad.get("images"), Mapping) else {}
    urls = images.get("urls_thumb") or images.get("urls") or images.get("urls_large") or []
    photo = None
    if isinstance(urls, list) and urls:
        photo = urls[0]
    elif images.get("thumb_url"):
        photo = images.get("thumb_url")

    cp = str(loc.get("zipcode") or "")
    mpr = estimate_mpr(dpe)
    return {
        "url": str(url),
        "source": "leboncoin",
        "titre": str(ad.get("subject") or "Maison"),
        "prix": price,
        "surface_m2": surface,
        "terrain_m2": terrain,
        "dpe": dpe,
        "ville": str(loc.get("city") or ""),
        "cp": cp,
        "dept": cp[:2],
        "lat": _num(loc.get("lat")),
        "lng": _num(loc.get("lng")),
        "mpr_eligible": mpr["eligible"],
        "mpr_montant": mpr["montant_estime"],
        "mpr_hypothese": mpr["hypothese"],
        "img_url": photo,  # URL directe de la photo Leboncoin
    }


# ── LEBONCOIN ─────────────────────────────────────────────────────────────────

class BlockedError(RuntimeError):
    pass


def build_query(offset: int) -> dict:
    return {
        "filters": {
            "category": {"id": "9"},
            "enums": {"ad_type": ["offer"], "real_estate_type": ["1"]},
            "ranges": {
                "price": {"max": PRICE_MAX},
                "square": {"min": SURFACE_MIN},
                "land_plot_surface": {"min": TERRAIN_MIN},
            },
        },
        "limit": PAGE_SIZE,
        "offset": offset,
        "sort_by": "price",
        "sort_order": "asc",
    }


def fetch_page(offset: int, cookie: str | None) -> dict:
    headers = {
        "Content-Type": "application/json",
        "User-Agent": LBC_UA,
        "api_key": LBC_API_KEY,
        "Origin": "https://www.leboncoin.fr",
        "Referer": "https://www.leboncoin.fr/recherche?category=9",
    }
    if cookie:
        headers["Cookie"] = cookie.strip()
    r = requests.post(LBC_FINDER_URL, json=build_query(offset), headers=headers, timeout=30)
    if r.status_code == 403 and ("datadome" in r.text.casefold() or "captcha" in r.text.casefold()):
        raise BlockedError("Leboncoin bloque par DataDome/captcha")
    r.raise_for_status()
    return r.json()


def fetch_all(cookie: str | None, pause: float = 2.0) -> Iterable[Mapping]:
    for page in range(MAX_PAGES):
        data = fetch_page(page * PAGE_SIZE, cookie)
        ads = data.get("ads") or []
        yield from (a for a in ads if isinstance(a, Mapping))
        total = int(data.get("total") or 0)
        if not ads or (page + 1) * PAGE_SIZE >= total:
            break
        time.sleep(pause)


# ── SUPABASE ──────────────────────────────────────────────────────────────────

def push(sb, houses: list[dict]) -> int:
    """Upsert par lot. Les URLs de photos sont deja dans chaque ligne."""
    pushed = 0
    CHUNK = 50
    for start in range(0, len(houses), CHUNK):
        batch = houses[start:start + CHUNK]
        result = sb.table(TABLE).upsert(batch, on_conflict="url").execute()
        if result.data:
            pushed += len(result.data)
            for h in batch:
                print(f"  ✓ {h['ville']} ({h['dept']}) — {h['prix']:.0f} € · {h['surface_m2']:.0f} m²")
    return pushed


# ── MAIN ──────────────────────────────────────────────────────────────────────

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cookie", help="cookie navigateur si LBC bloque")
    p.add_argument("--input-json", nargs="+",
                   help="un ou plusieurs JSON exportes par l'extension")
    p.add_argument("--save-ads", help="sauvegarder les annonces brutes en JSON")
    p.add_argument("--dry-run", action="store_true", help="ne pas ecrire dans Supabase")
    args = p.parse_args()

    print("=" * 60)
    print("SCRAPER Leboncoin France → Supabase")
    print(f"Maisons < {PRICE_MAX:,} € · ≥ {SURFACE_MIN} m² · terrain ≥ {TERRAIN_MIN} m²")
    print("=" * 60)

    if args.input_json:
        ads = []
        for path in args.input_json:
            payload = json.load(open(path, encoding="utf-8"))
            page = payload.get("ads", payload) if isinstance(payload, dict) else payload
            ads.extend(page)
            print(f"  {path}: {len(page)} annonces")
        print()
    else:
        try:
            ads = list(fetch_all(args.cookie))
        except BlockedError:
            raise SystemExit(
                "\nLeboncoin bloque cette machine (DataDome).\n"
                "  → relance avec --cookie 'datadome=...' (copie depuis ton navigateur)\n"
                "  → ou sauvegarde la reponse JSON et relance avec --input-json fichier.json"
            )

    if args.save_ads:
        json.dump(list(ads), open(args.save_ads, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    houses = []
    seen_urls = set()
    for a in ads:
        h = parse_ad(a)
        if h and h["url"] not in seen_urls:
            seen_urls.add(h["url"])
            houses.append(h)
    houses.sort(key=lambda h: h["prix"])
    print(f"\n{len(houses)} maison(s) retenue(s) sur {len(list(ads)) if isinstance(ads, list) else '?'} annonces\n")

    if args.dry_run:
        for h in houses:
            terrain = f"{h['terrain_m2']:>6.0f} m²" if h['terrain_m2'] else "   ?  m²"
            print(f"  {h['prix']:>7.0f} € · {h['surface_m2']:>4.0f} m² · {terrain} terrain "
                  f"· DPE {h['dpe'] or '?'} · {h['ville']} ({h['dept']}) · MPR≈{h['mpr_montant']} €")
        print(f"\n[dry-run] {len(houses)} maisons non ecrites dans Supabase")
        return

    if create_client is None:
        raise SystemExit("pip install supabase  (ou utilise --dry-run)")
    sb = create_client(SB_URL, SB_KEY)
    n = push(sb, houses)
    print(f"\n{n} maisons dans Supabase (table {TABLE})")


if __name__ == "__main__":
    main()
