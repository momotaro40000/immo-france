# Extension « Export maisons Leboncoin » (v3)

Récupère les annonces en rejouant l'API de Leboncoin page par page, depuis ta
session (donc avec tes cookies, sans blocage DataDome). Un seul clic pour toutes
les pages.

## Installation (à refaire à chaque démarrage de Firefox)

1. `about:debugging` dans la barre d'adresse
2. « Ce Firefox » → si une ancienne version est là, clique « Retirer »
3. « Charger un module temporaire… » → sélectionne le `manifest.json` de ce dossier

## Utilisation

1. Va sur ta recherche Leboncoin (avec tes filtres dans l'URL :
   prix, surface, terrain…)
2. En bas à droite : un champ (nombre de pages, défaut 6) + bouton
   « ⬇ Tout exporter »
3. Mets le nombre de pages voulu et clique
4. L'extension récupère chaque page (avec une pause polie entre chacune),
   dédoublonne, et télécharge UN seul fichier `lbc_maisons_all_XX_....json`

Le bandeau affiche la progression (« récupération page 3/6… »). Elle s'arrête
toute seule si elle atteint la dernière page réelle avant le nombre demandé.

## Ensuite

```bash
python3 scraper_lbc_france.py --input-json ~/Téléchargements/lbc_maisons_all_*.json --dry-run
```

Si les maisons s'affichent, relance sans `--dry-run` pour remplir Supabase.

## Si erreur

Si le bandeau affiche une erreur HTTP 403, c'est DataDome. Recharge la page
Leboncoin (pour rafraîchir les cookies) et réessaie. Comme la requête part de
ta page, ça passe presque toujours.
