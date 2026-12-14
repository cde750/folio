from __future__ import annotations

from datetime import date
import math

import pandas as pd

REQUIRED_COLUMNS = ["Ticker", "Quantite", "Enveloppe"]
OPTIONAL_COLUMNS = ["Secteur", "Pays"]
COUNTRY_MAP = {
    "United States": ("États-Unis", "Amérique du Nord", "USA"), "USA": ("États-Unis", "Amérique du Nord", "USA"),
    "France": ("France", "Europe", "FRA"), "Germany": ("Allemagne", "Europe", "DEU"),
    "Switzerland": ("Suisse", "Europe", "CHE"), "Netherlands": ("Pays-Bas", "Europe", "NLD"),
    "United Kingdom": ("Royaume-Uni", "Europe", "GBR"), "Italy": ("Italie", "Europe", "ITA"),
    "Spain": ("Espagne", "Europe", "ESP"), "Belgium": ("Belgique", "Europe", "BEL"),
    "Sweden": ("Suède", "Europe", "SWE"), "Denmark": ("Danemark", "Europe", "DNK"),
    "Norway": ("Norvège", "Europe", "NOR"), "Finland": ("Finlande", "Europe", "FIN"),
    "Ireland": ("Irlande", "Europe", "IRL"), "Portugal": ("Portugal", "Europe", "PRT"),
    "Japan": ("Japon", "Asie", "JPN"), "China": ("Chine", "Asie", "CHN"),
    "Taiwan": ("Taïwan", "Asie", "TWN"), "South Korea": ("Corée du Sud", "Asie", "KOR"),
    "India": ("Inde", "Asie", "IND"), "Hong Kong": ("Hong Kong", "Asie", "HKG"),
    "Australia": ("Australie", "Océanie", "AUS"), "Canada": ("Canada", "Amérique du Nord", "CAN"),
    "Brazil": ("Brésil", "Amérique du Sud", "BRA"), "Mexico": ("Mexique", "Amérique du Nord", "MEX"),
    "South Africa": ("Afrique du Sud", "Afrique", "ZAF"), "Singapore": ("Singapour", "Asie", "SGP"),
    "Luxembourg": ("Luxembourg", "Europe", "LUX"), "Austria": ("Autriche", "Europe", "AUT"),
    "Unknown": ("Non renseigné", "Non renseigné", ""),
}
# Nom français -> (zone, code ISO) pour la carte après transparence
FR_GEO = {v[0]: (v[1], v[2]) for v in COUNTRY_MAP.values()}
FR_GEO["Autres"] = ("Autres (non détaillé)", "")

SECTOR_FR = {
    "Technology": "Technologie", "Industrials": "Industrie", "Financial Services": "Finance",
    "Energy": "Énergie", "Consumer Cyclical": "Conso. cyclique", "Consumer Defensive": "Conso. de base",
    "Healthcare": "Santé", "Communication Services": "Communication", "Basic Materials": "Matériaux",
    "Real Estate": "Immobilier", "Utilities": "Services publics",
}

# ---------------------------------------------------------------------------
# Transparence des ETF : répartitions APPROXIMATIVES des grands indices.
# Ordres de grandeur indicatifs (fin 2026) à mettre à jour de temps en temps.
# ---------------------------------------------------------------------------
PROFILES = {
    "NASDAQ100": {"Indice": "Nasdaq-100",
        "Pays": {"États-Unis": .97, "Autres": .03},
        "Devise": {"USD": 1.0},
        "Secteur": {"Technologie": .60, "Communication": .15, "Conso. cyclique": .13, "Santé": .06, "Autres secteurs": .06}},
    "SP500": {"Indice": "S&P 500",
        "Pays": {"États-Unis": 1.0},
        "Devise": {"USD": 1.0},
        "Secteur": {"Technologie": .33, "Finance": .13, "Santé": .10, "Conso. cyclique": .10, "Communication": .10,
                    "Industrie": .08, "Conso. de base": .05, "Énergie": .03, "Autres secteurs": .08}},
    "MSCI_WORLD": {"Indice": "MSCI World",
        "Pays": {"États-Unis": .72, "Japon": .05, "Royaume-Uni": .035, "Canada": .03, "France": .025,
                 "Suisse": .023, "Allemagne": .02, "Autres": .097},
        "Devise": {"USD": .73, "EUR": .08, "JPY": .05, "GBP": .035, "CAD": .03, "CHF": .023, "Autres": .052},
        "Secteur": {"Technologie": .26, "Finance": .16, "Industrie": .11, "Santé": .10, "Conso. cyclique": .10,
                    "Communication": .08, "Conso. de base": .06, "Énergie": .035, "Autres secteurs": .095}},
    "MSCI_EM": {"Indice": "MSCI Emerging Markets",
        "Pays": {"Chine": .27, "Taïwan": .19, "Inde": .18, "Corée du Sud": .10, "Brésil": .04,
                 "Afrique du Sud": .03, "Autres": .19},
        "Devise": {"CNY/HKD": .27, "TWD": .19, "INR": .18, "KRW": .10, "Autres": .26},
        "Secteur": {"Technologie": .24, "Finance": .23, "Conso. cyclique": .13, "Communication": .09,
                    "Industrie": .07, "Matériaux": .06, "Énergie": .05, "Autres secteurs": .13}},
    "STOXX600": {"Indice": "Stoxx Europe 600",
        "Pays": {"Royaume-Uni": .22, "France": .15, "Suisse": .14, "Allemagne": .13, "Pays-Bas": .07,
                 "Suède": .05, "Danemark": .04, "Autres": .20},
        "Devise": {"EUR": .52, "GBP": .22, "CHF": .14, "SEK/DKK/NOK": .12},
        "Secteur": {"Finance": .22, "Industrie": .18, "Santé": .14, "Conso. de base": .09, "Conso. cyclique": .08,
                    "Technologie": .07, "Énergie": .05, "Autres secteurs": .17}},
    "MSCI_EMU": {"Indice": "MSCI EMU (zone euro)",
        "Pays": {"France": .32, "Allemagne": .27, "Pays-Bas": .14, "Espagne": .09, "Italie": .08, "Autres": .10},
        "Devise": {"EUR": 1.0},
        "Secteur": {"Finance": .22, "Industrie": .18, "Conso. cyclique": .14, "Technologie": .12, "Santé": .07,
                    "Conso. de base": .07, "Autres secteurs": .20}},
}
# ETF reconnus par défaut : ticker -> (profil, levier). Complétable via l'onglet « ETF » du fichier Excel.
KNOWN_ETFS = {
    "LQQ.PA": ("NASDAQ100", 2.0), "UST.PA": ("NASDAQ100", 1.0),
    "PE500.PA": ("SP500", 1.0), "ESE.PA": ("SP500", 1.0),
    "CW8.PA": ("MSCI_WORLD", 1.0), "LEM.PA": ("MSCI_EM", 1.0), "ETZ.PA": ("STOXX600", 1.0),
}

# ---------------------------------------------------------------------------
# Formats français
# ---------------------------------------------------------------------------
NNBSP = "\u202f"


def fmt_num(x, dec=0):
    if x is None or pd.isna(x): return "—"
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", NNBSP)


def fmt_eur(x, dec=0):
    return "—" if x is None or pd.isna(x) else fmt_num(x, dec) + NNBSP + "€"


def fmt_pct(x, dec=1):
    return "—" if x is None or pd.isna(x) else f"{x * 100:.{dec}f}".replace(".", ",") + NNBSP + "%"


# ---------------------------------------------------------------------------
# Données
# ---------------------------------------------------------------------------
def read_portfolio(file_or_path) -> pd.DataFrame:
    """Read and normalize CSV or Excel portfolio data; validates essential fields."""
    if isinstance(file_or_path, pd.DataFrame):
        df = file_or_path.copy()
    elif hasattr(file_or_path, "name") and str(file_or_path.name).lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_or_path, sheet_name=0)
    elif isinstance(file_or_path, (str, bytes)) and str(file_or_path).lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_or_path, sheet_name=0)
    else:
        df = pd.read_csv(file_or_path, sep=None, engine="python")
    df.columns = [str(c).strip() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError("Colonnes obligatoires absentes : " + ", ".join(missing))
    df = df.dropna(subset=["Ticker", "Enveloppe"]).copy()
    df["Ticker"] = df["Ticker"].astype(str).str.strip().str.upper()
    df["Enveloppe"] = df["Enveloppe"].astype(str).str.strip()
    df["Quantite"] = pd.to_numeric(df["Quantite"], errors="coerce")
    df = df.dropna(subset=["Quantite"])
    df = df[(df["Ticker"] != "") & (df["Quantite"] > 0)].copy()
    for c in OPTIONAL_COLUMNS:
        if c not in df.columns:
            df[c] = ""
        df[c] = df[c].fillna("").astype(str).str.strip()
    if df.empty:
        raise ValueError("Aucune ligne exploitable : vérifiez les tickers et les quantités positives.")
    keys = ["Ticker", "Enveloppe", "Secteur", "Pays"]
    return df.groupby(keys, dropna=False, as_index=False)["Quantite"].sum()


def read_etf_sheet(src) -> dict:
    """Onglet optionnel « ETF » : colonnes Ticker, Profil, Levier."""
    try:
        if hasattr(src, "seek"): src.seek(0)
        df = pd.read_excel(src, sheet_name="ETF")
    except Exception:
        return {}
    out = {}
    for _, r in df.iterrows():
        t = str(r.get("Ticker", "")).strip().upper()
        if not t or t == "NAN": continue
        lev = pd.to_numeric(r.get("Levier", 1), errors="coerce")
        out[t] = {"Profil": str(r.get("Profil", "")).strip().upper(), "Levier": 1.0 if pd.isna(lev) else float(lev)}
    return out


def calculate_weights(data: pd.DataFrame) -> dict:
    if data.empty or "Valeur EUR" not in data:
        return {"total": 0.0, "lines": 0, "top5": 0.0, "hhi": 0.0, "effective_lines": 0.0}
    values = pd.to_numeric(data["Valeur EUR"], errors="coerce").fillna(0).clip(lower=0)
    total = float(values.sum())
    weights = values / total if total else values * 0
    hhi = float((weights ** 2).sum())
    return {"total": total, "lines": int(len(data)), "top5": float(weights.nlargest(5).sum()),
            "hhi": hhi, "effective_lines": (1 / hhi if hhi else 0.0)}


def aggregate_positions(portfolio: pd.DataFrame, quotes: pd.DataFrame) -> pd.DataFrame:
    out = portfolio.merge(quotes, on="Ticker", how="left", suffixes=("", "_quote"))
    out["Prix"] = pd.to_numeric(out.get("Prix"), errors="coerce")
    out["FX vers EUR"] = pd.to_numeric(out.get("FX vers EUR"), errors="coerce")
    out["Valeur EUR"] = out["Quantite"] * out["Prix"] * out["FX vers EUR"]
    out["Valeur EUR"] = out["Valeur EUR"].where(out["Erreur"].fillna("").eq(""), 0).fillna(0)
    for col, fallback in [("Nom", ""), ("Devise", "EUR"), ("Secteur", "ETF / Diversifié"), ("Pays", "Non renseigné"), ("Type", "")]:
        qcol = f"{col}_quote"
        if qcol in out:
            out[col] = out[col].replace("", pd.NA).fillna(out[qcol])
        if col not in out: out[col] = fallback
        out[col] = out[col].fillna(fallback).replace("", fallback)
    out["Secteur"] = out["Secteur"].replace({"Unknown": "Non renseigné", "N/A": "Non renseigné"})
    out["Pays"] = out["Pays"].replace({"Unknown": "Non renseigné", "N/A": "Non renseigné"})
    geo = out["Pays"].map(COUNTRY_MAP)
    out["Pays affiché"] = [g[0] if isinstance(g, tuple) else p for g, p in zip(geo, out["Pays"])]
    total = out["Valeur EUR"].sum()
    out["Poids"] = out["Valeur EUR"] / total if total else 0
    return out


def enrich(df: pd.DataFrame, etf_map: dict) -> pd.DataFrame:
    """Ajoute : ETF oui/non, indice suivi, levier, secteur en français, catégorie."""
    df = df.copy()
    prof = [etf_map.get(t) for t in df["Ticker"]]
    df["Profil"] = [p["Profil"] if p else "" for p in prof]
    df["Levier"] = [p["Levier"] if p else 1.0 for p in prof]
    df["Indice"] = [PROFILES.get(p, {}).get("Indice", "") for p in df["Profil"]]
    typ = df["Type"].fillna("").astype(str).str.upper()
    df["Est ETF"] = df["Profil"].ne("") | typ.isin(["ETF", "MUTUALFUND"]) | df["Secteur"].eq("ETF / Diversifié")
    df["Secteur FR"] = df["Secteur"].map(lambda s: SECTOR_FR.get(s, s))
    df["Secteur affiché"] = [
        (f"ETF · {i}" if i else "ETF · non renseigné") if e else s
        for e, i, s in zip(df["Est ETF"], df["Indice"], df["Secteur FR"])]
    df["Catégorie"] = ["ETF à levier" if (e and l > 1) else ("ETF" if e else "Action")
                       for e, l in zip(df["Est ETF"], df["Levier"])]
    df["Expo éco EUR"] = df["Valeur EUR"] * df["Levier"]
    return df


def look_through(view: pd.DataFrame, transparent: bool = True) -> pd.DataFrame:
    """Décompose chaque ligne en pays / devise / secteur.
    Capital = euros investis ; Exposition = capital × levier."""
    rows = []
    for _, r in view.iterrows():
        v, lev = float(r["Valeur EUR"]), float(r["Levier"])
        p = PROFILES.get(r["Profil"]) if transparent else None
        if p:
            for dim in ("Pays", "Devise", "Secteur"):
                for lab, w in p[dim].items():
                    rows.append({"Ticker": r["Ticker"], "Dimension": dim, "Libellé": lab,
                                 "Capital": v * w, "Exposition": v * w * lev})
        else:
            pays = r["Pays affiché"] if not (r["Est ETF"] and transparent) or r["Pays affiché"] != "Non renseigné" else "Non renseigné"
            for dim, lab in (("Pays", pays), ("Devise", r["Devise"]), ("Secteur", r["Secteur affiché"])):
                rows.append({"Ticker": r["Ticker"], "Dimension": dim, "Libellé": lab, "Capital": v, "Exposition": v * lev})
    return pd.DataFrame(rows, columns=["Ticker", "Dimension", "Libellé", "Capital", "Exposition"])


def _currency_fx_ticker(currency: str) -> str | None:
    currency = str(currency or "EUR").upper()
    if currency == "EUR": return None
    return f"{currency}EUR=X"


def _demo_quotes(tickers) -> pd.DataFrame:
    sample = {"AIR.PA": (164.2,"EUR","Airbus SE","Industrials","France","EQUITY"), "MC.PA": (578.0,"EUR","LVMH","Consumer Cyclical","France","EQUITY"),
      "TTE.PA": (61.4,"EUR","TotalEnergies","Energy","France","EQUITY"), "CW8.PA": (525.0,"EUR","Amundi MSCI World","ETF / Diversifié","Unknown","ETF"),
      "AAPL": (248.0,"USD","Apple Inc.","
