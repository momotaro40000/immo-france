# Maisons à retaper — France

Carte interactive des maisons à moins de 30 000 € en France, avec estimation
des aides à la rénovation. Même principe que le projet immo-japon : un scraper
remplit une base Supabase, une carte Leaflet la lit en direct.

## Critères par défaut

- maison à moins de **30 000 €**
- au moins **70 m²** habitables
- au moins **800 m²** de terrain
- France entière

(modifiables en haut de `scraper_lbc_france.py` et dans les filtres de la carte)

## Mise en route

### 1. Créer la table Supabase (une seule fois)

Dans Supabase → SQL Editor → coller le contenu de `supabase_table.sql` → Run.
Ça crée la table `listings_fr` à côté de la table `listings` du projet japonais,
dans le même projet Supabase.

### 2. Lancer le scraper

```bash
pip install requests supabase pillow
python3 scraper_lbc_france.py
```

Si Leboncoin bloque (DataDome), deux options :

```bash
# option A : passer ton cookie navigateur
python3 scraper_lbc_france.py --cookie "datadome=xxxx; ..."

# option B : coller la réponse JSON du navigateur (onglet Réseau > finder/search)
python3 scraper_lbc_france.py --input-json ma_recherche.json
```

Pour tester sans rien écrire dans Supabase :

```bash
python3 scraper_lbc_france.py --dry-run
```

### 3. Ouvrir la carte

`carte-france.html` se lit directement dans un navigateur — elle interroge
Supabase toute seule. Pour la publier en ligne, même méthode que le dashboard
tao-immo (GitHub Pages ou VPS).

## Les aides

Deux niveaux, comme convenu :

1. **Estimation rapide** affichée dans chaque popup — MaPrimeRénov' 2026 pour un
   profil très modeste (RSA), parcours accompagné, plafond 40 000 € à 80 %.
   C'est une estimation grossière, pas un montant garanti.
2. **Bouton « Mes aides »** qui ouvre le simulateur officiel France Rénov'
   pré-rempli avec le code postal de la maison, pour le calcul réel
   (MaPrimeRénov' + aides locales + éco-PTZ + exonération taxe foncière).

### Rappels importants sur MaPrimeRénov' 2026

- réservée aux **résidences principales** (occupation 8 mois/an après travaux)
- logement construit depuis **plus de 15 ans**
- parcours d'ampleur réservé aux **passoires E/F/G**, plafond ramené à 40 000 €
- travaux par artisan **RGE** obligatoires, accompagnateur France Rénov' obligatoire
- MaPrimeRénov' finance les **travaux**, pas l'achat — il faut pouvoir avancer

Pour les aides **locales** (région, département, commune), le simulateur officiel
est la source fiable : il n'existe pas d'API unique et exhaustive, chaque
collectivité a ses propres dispositifs.

## Fichiers

- `scraper_lbc_france.py` — scraper Leboncoin → Supabase
- `carte-france.html` — carte interactive (Leaflet + Supabase)
- `supabase_table.sql` — schéma de la table
- `README.md` — ce fichier
