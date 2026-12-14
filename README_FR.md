# Atlas — tableau de bord de portefeuille

Application Streamlit en français pour suivre la **valeur de marché courante** des positions, convertie en euros. Elle n’utilise ni prix de revient, ni P&L, ni plus-value.

## Installation et lancement

Python 3.10 ou plus récent recommandé.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Par défaut, l’application charge `portefeuille_modele.xlsx` placé dans le même dossier que `app.py`. Importez ensuite votre propre classeur Excel ou CSV depuis la barre latérale.

## Format de fichier

Colonnes requises : `Ticker`, `Quantite`, `Enveloppe`. Une ligne correspond à une position ; quantité positive. Les lignes répétées sont consolidées par ticker, enveloppe et classifications éventuelles.

Colonnes facultatives : `Secteur`, `Pays`. Ces champs renseignés remplacent les métadonnées Yahoo Finance pour la classification (utile pour les ETF/fonds diversifiés). Exemples de valeurs : `ETF / Diversifié`.

- Excel : `.xlsx` (ou `.xls` si la prise en charge correspondante est disponible)
- CSV : en-tête obligatoire ; séparateur détecté automatiquement. Export UTF-8 recommandé.

Le classeur `portefeuille_modele.xlsx` comprend un portefeuille d’exemple et une feuille `Instructions`.

## Symboles Yahoo Finance

Utilisez le symbole de Yahoo Finance, suffixe de marché compris quand nécessaire : `AIR.PA`, `MC.PA`, `ASML.AS`, `SAP.DE`, `NESN.SW`, `AAPL`. Consultez Yahoo Finance pour le ticker exact de votre instrument. Le symbole seul peut être ambigu.

## Fonctionnalités

- Cours, devise, nom, type de titre, secteur et pays via `yfinance`, avec taux FX Yahoo vers EUR et cache des données.
- Filtres par enveloppe ; KPIs valeur totale, nombre de lignes, concentration des 5 premières positions et nombre effectif (inverse du HHI).
- Répartition par enveloppe et devise ; barres de poids par titre et secteur ; treemap enveloppe → secteur → titre.
- Carte choroplèthe par pays, regroupement géographique et sunburst zone → pays → secteur.
- Alertes informatives (ligne > 10 %, secteur > 25 %, exposition en devise non-EUR > 30 %).
- Détail exportable en CSV ; série sur un an de la valeur quotidienne des quantités actuelles, volatilité annualisée et corrélations des rendements.
- Métadonnées facultatives du fichier pour remplacer secteur/pays ; avertissement si un cours manque.

## Mode démo hors réseau

Activez `Mode démo (sans réseau)` dans la barre latérale. Les cours, métadonnées et historiques sont **fictifs/synthétiques** et ne doivent pas servir à une décision. Ce mode permet de tester les graphiques, filtres, agrégations et exports sans accès Yahoo Finance.

## Notes et limites

- Les cours Yahoo Finance peuvent être retardés, incomplets ou indisponibles ; une ligne sans cours est conservée à 0 € et signalée. Vérifiez les quantités, symboles, cours et conversions FX.
- Devises exotiques ou non cotées par Yahoo, taux FX indisponible, instrument non reconnu et limites d’API peuvent empêcher une conversion.
- Les expositions géographiques/sectorielles reposent sur les métadonnées de l’émetteur, souvent sommaires pour les ETF. Le mapping pays est volontairement limité ; utilisez les colonnes `Pays` et `Secteur` pour corriger la classification.
- L’historique est une reconstitution de cours sur les **quantités détenues aujourd’hui** (avec FX historique disponible), et non un rendement réalisé/personnel ni un suivi historique des transactions. Les séries peuvent être partielles pour certains tickers.
- Le nombre effectif de lignes est `1 / HHI`, calculé sur les valeurs agrégées par ticker dans la sélection active. Les alertes sont des repères génériques, pas des recommandations.
- Les données réelles sont demandées à Yahoo Finance par le processus qui exécute Streamlit. Ne partagez pas l’application sans tenir compte de vos règles de confidentialité.

À titre informatif uniquement ; ceci ne constitue pas un conseil en investissement.
