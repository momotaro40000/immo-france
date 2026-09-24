#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Explique pourquoi des annonces sont ecartees par scraper_lbc_france.py.
Ne touche ni au scraper ni a Supabase. Lit le meme export.

    python3 diagnostic_rejets.py ~/Telechargements/lbc_FRANCE_*.json
"""
import json, sys, glob
from typing import Mapping

PRICE_MAX = 30_000
SURFACE_MIN = 70
TERRAIN_MIN = 800

def _attr(ad, *keys):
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

def prix_de(ad):
    price = ad.get("price")
    if isinstance(price, list):
        price = price[0] if price else None
    if ad.get("price_cents") is not None:
        price = float(ad["price_cents"]) / 100.0
    return _num(price)

# ── Chargement des fichiers (accepte les motifs *) ──
paths = []
for arg in sys.argv[1:]:
    paths.extend(sorted(glob.glob(arg)))
if not paths:
    print("Usage: python3 diagnostic_rejets.py fichier.json"); sys.exit(1)

ads = []
for path in paths:
    payload = json.load(open(path, encoding="utf-8"))
    page = payload.get("ads", payload) if isinstance(payload, dict) else payload
    ads.extend(page)
    print(f"  {path}: {len(page)} annonces")

# ── Comptage des motifs ──
motifs = {
    "prix absent": 0,
    "prix > 30000": 0,
    "surface absente": 0,
    "surface < 70": 0,
    "terrain < 800 (renseigne)": 0,
    "doublon (url deja vue)": 0,
    "RETENUE": 0,
}
exemples_surface_absente = []
seen = set()

for ad in ads:
    price = prix_de(ad)
    surface = _num(_attr(ad, "square", "surface", "living_area") or ad.get("surface"))
    terrain = _num(_attr(ad, "land_plot_surface", "land_surface", "terrain"))

    if price is None:
        motifs["prix absent"] += 1; continue
    if not (0 < price <= PRICE_MAX):
        motifs["prix > 30000"] += 1; continue
    if surface is None:
        motifs["surface absente"] += 1
        if len(exemples_surface_absente) < 6:
            exemples_surface_absente.append((ad.get("subject","?"), price))
        continue
    if surface < SURFACE_MIN:
        motifs["surface < 70"] += 1; continue
    if terrain is not None and terrain < TERRAIN_MIN:
        motifs["terrain < 800 (renseigne)"] += 1; continue

    url = ad.get("url") or ad.get("list_id") or id(ad)
    if url in seen:
        motifs["doublon (url deja vue)"] += 1; continue
    seen.add(url)
    motifs["RETENUE"] += 1

# ── Affichage ──
total = len(ads)
print(f"\n{'='*50}")
print(f"{total} annonces analysees\n")
for motif, n in motifs.items():
    if motif == "RETENUE":
        print(f"  {'-'*46}")
        print(f"  {n:>4}  RETENUES")
    elif n:
        pct = 100*n/total
        print(f"  {n:>4}  ecartees : {motif}  ({pct:.0f}%)")

if exemples_surface_absente:
    print(f"\n  Exemples d'annonces sans surface (donc perdues) :")
    for titre, prix in exemples_surface_absente:
        print(f"    - {prix:.0f} EUR : {titre[:55]}")
    print("  (surface souvent dans le titre/description mais pas dans le champ structure)")
