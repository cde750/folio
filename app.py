from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
import math
import time
import colorsys
import re
import warnings

import pandas as pd

REQUIRED_COLUMNS = ["Ticker", "Quantite", "Enveloppe"]
OPTIONAL_COLUMNS = ["Secteur", "Pays", "Indice", "Levier", "Devise_eco", "Nom", "Devise", "Type", "Repartition_secteurs"]
# Palette métier modifiable : ces couleurs sont réutilisées partout où l’enveloppe est représentée.
ENVELOPE_COLORS = {
    "PEA": "#1F3A5F",
    "Assurance-vie": "#4E8A5E",
    "CTO": "#C8963E",
    "PER": "#8A8F98",
    "Liquidités": "#D8C8A3",
    "Autre": "#8A948D",
}
CASH_TICKERS = {"CASH", "LIQUIDITES", "LIQUIDITÉS", "CASH_EUR"}

def is_cash_ticker(ticker):
    return str(ticker or "").strip().upper() in CASH_TICKERS


def normalize_envelope(value):
    label = str(value or "").strip()
    key = label.casefold().replace(" ", "").replace("-", "").replace("_", "")
    aliases = {"av": "Assurance-vie", "assurancevie": "Assurance-vie", "assurance-vie": "Assurance-vie",
               "pea": "PEA", "cto": "CTO", "per": "PER", "liquidites": "Liquidités", "liquidités": "Liquidités"}
    return aliases.get(key, label or "Autre")


def envelope_color(value):
    label = normalize_envelope(value)
    return ENVELOPE_COLORS.get(label, ENVELOPE_COLORS["Autre"])
COUNTRY_MAP = {
    "United States": ("États-Unis", "Amérique du Nord", "USA"), "USA": ("États-Unis", "Amérique du Nord", "USA"),
    "France": ("France", "Europe", "FRA"), "Germany": ("Allemagne", "Europe", "DEU"),
    "Switzerland": ("Suisse", "Europe", "CHE"), "Netherlands": ("Pays-Bas", "Europe", "NLD"),
    "United Kingdom": ("Royaume-Uni", "Europe", "GBR"), "Italy": ("Italie", "Europe", "ITA"),
    "Spain": ("Espagne", "Europe", "ESP"), "Belgium": ("Belgique", "Europe", "BEL"),
    "Sweden": ("Suède", "Europe", "SWE"), "Denmark": ("Danemark", "Europe", "DNK"),
    "Norway": ("Norvège", "Europe", "NOR"), "Finland": ("Finlande", "Europe", "FIN"),
    "Ireland": ("Irlande", "Europe", "IRL"), "Portugal": ("Portugal", "Europe", "PRT"),
    "Japan": ("Japon", "Asie", "JPN"), "China": ("Chine", "Asie", "CHN"), "Chine": ("Chine", "Asie", "CHN"), "Taïwan": ("Taïwan", "Asie", "TWN"), "Corée du Sud": ("Corée du Sud", "Asie", "KOR"), "Inde": ("Inde", "Asie", "IND"), "Brésil": ("Brésil", "Amérique du Sud", "BRA"), "Afrique du Sud": ("Afrique du Sud", "Afrique", "ZAF"), "Arabie saoudite": ("Arabie saoudite", "Asie", "SAU"), "Mexique": ("Mexique", "Amérique du Nord", "MEX"), "Australie": ("Australie", "Océanie", "AUS"), "Autres": ("Autres", "Autres", ""),
    "Taiwan": ("Taïwan", "Asie", "TWN"), "South Korea": ("Corée du Sud", "Asie", "KOR"),
    "India": ("Inde", "Asie", "IND"), "Hong Kong": ("Hong Kong", "Asie", "HKG"),
    "Australia": ("Australie", "Océanie", "AUS"), "Canada": ("Canada", "Amérique du Nord", "CAN"),
    "Brazil": ("Brésil", "Amérique du Sud", "BRA"), "Mexico": ("Mexique", "Amérique du Nord", "MEX"),
    "South Africa": ("Afrique du Sud", "Afrique", "ZAF"), "Singapore": ("Singapour", "Asie", "SGP"),
    "Luxembourg": ("Luxembourg", "Europe", "LUX"), "Austria": ("Autriche", "Europe", "AUT"), "Eurofins": ("Luxembourg", "Europe", "LUX"),
    "Unknown": ("Non renseigné", "Non renseigné", ""), "Non renseigné": ("Non renseigné", "Non renseigné", ""),
    "Europe": ("Europe", "Europe", ""), "Émergents": ("Émergents", "Émergents", ""), "Monde": ("Monde", "Monde", ""),
    "Zone euro": ("Zone euro", "Europe", ""), "Zone de l’euro": ("Zone euro", "Europe", ""), "Zone de l'euro": ("Zone euro", "Europe", ""), "Eurozone": ("Zone euro", "Europe", ""),
    "Euro area": ("Zone euro", "Europe", ""), "Europe hors zone euro": ("Europe hors zone euro", "Europe", ""),
    "Amérique du Nord": ("Amérique du Nord", "Amérique du Nord", ""), "Asie hors Japon": ("Asie hors Japon", "Asie", ""),
    "Marchés émergents": ("Marchés émergents", "Émergents", ""),
}
# Repères de fonds : ajustables par les colonnes optionnelles du fichier importé.
ETF_MAP = {
    "LQQ.PA": {"name":"Amundi Nasdaq-100 Daily (2x) Leveraged", "index":"Nasdaq-100", "country":"USA", "currency":"USD", "leverage":2.0, "sector":"ETF Nasdaq-100"},
    "UST.PA": {"name":"Amundi Nasdaq-100 II", "index":"Nasdaq-100", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"ETF Nasdaq-100"},
    "PE500.PA": {"name":"Amundi S&P 500", "index":"S&P 500", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"ETF S&P 500"},
    "ESE.PA": {"name":"BNP Paribas Easy S&P 500", "index":"S&P 500", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"ETF S&P 500"},
    "MGT.PA": {"name":"Amundi EURO STOXX 50", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"ETF Europe"},
    "ETZ.PA": {"name":"Amundi STOXX Europe 600", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"ETF Europe"},
    "LEM.PA": {"name":"Lyxor MSCI Emerging Markets", "index":"Émergents", "country":"Émergents", "currency":"USD", "leverage":1.0, "sector":"ETF Émergents"},
    "PAEEM.PA": {"name":"Amundi PAEEM MSCI Emerging Markets", "index":"Émergents", "country":"Émergents", "currency":"USD", "leverage":1.0, "sector":"ETF Émergents"},
    "CW8.PA": {"name":"Amundi MSCI World", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"ETF Monde"},
    "EWLD.PA": {"name":"Amundi MSCI World (EWLD)", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"ETF Monde"},
    "WPEA.PA": {"name":"iShares MSCI World Swap PEA", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"ETF Monde"},
    "DCAM.PA": {"name":"Amundi MSCI World", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"ETF Monde"},
    "CV9.PA": {"name":"ETF actions Europe (repère à confirmer)", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"ETF Europe"},
    "PUST.PA": {"name":"Amundi PUST Nasdaq-100", "index":"Nasdaq-100", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"ETF Nasdaq-100"},
    "CL2.PA": {"name":"Amundi Nasdaq-100 Daily (2x) Leveraged", "index":"Nasdaq-100", "country":"USA", "currency":"USD", "leverage":2.0, "sector":"ETF Nasdaq-100"},
    "C50.PA": {"name":"Amundi EURO STOXX 50", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"ETF Europe"},
    "SP5.PA": {"name":"ETF S&P 500", "index":"S&P 500", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"ETF S&P 500"},
    "WLD.PA": {"name":"ETF MSCI World", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"ETF Monde"},
    "MSE.PA": {"name":"ETF Euro Stoxx 50", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"ETF Europe"},
    "CSX5.AS": {"name":"ETF Euro Stoxx 50", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"ETF Europe"},
    "0P00008W4T.F": {"name":"Amundi Label Actions Solidaire ESR", "index":"Fonds actions solidaire ESR", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"Fonds (PER)"},
    "EQQQ.PA": {"name":"Invesco EQQQ Nasdaq-100 UCITS ETF", "index":"Nasdaq-100", "country":"USA", "currency":"EUR", "leverage":1.0, "sector":"ETF Nasdaq-100"},
}
YAHOO_SECTOR_FR = {
    "Technology": "Technologie", "Healthcare": "Santé", "Financial Services": "Services financiers",
    "Consumer Cyclical": "Consommation cyclique", "Consumer Defensive": "Consommation défensive",
    "Communication Services": "Services de communication", "Industrials": "Industrie", "Energy": "Énergie",
    "Real Estate": "Immobilier", "Utilities": "Services publics", "Basic Materials": "Matériaux de base",
    "Consommation de luxe": "Consommation cyclique", "Consommation": "Consommation cyclique", "Automobile": "Consommation cyclique", "Automotive": "Consommation cyclique",
    "Consommation de base": "Consommation défensive", "Communication": "Services de communication", "Matériaux": "Matériaux de base",
    "Technology (indice)": "Technologie", "Actions mondiales (indice)": "ETF Monde",
    "Actions US (indice)": "ETF S&P 500", "Actions Europe (indice)": "ETF Europe",
    "Actions émergentes (indice)": "ETF Émergents", "ETF – Diversifié": "ETF Monde",
    "ETF / Diversifié": "ETF Monde",
}


def _sector_fr(value):
    if value is None or (not isinstance(value, (list, dict)) and pd.isna(value)):
        return "Non classé"
    label = str(value).strip()
    if not label:
        return "Non classé"
    mapped = YAHOO_SECTOR_FR.get(label)
    if mapped is None:
        mapped = next((v for k, v in YAHOO_SECTOR_FR.items() if k.casefold() == label.casefold()), label)
    return SECTOR_ALIASES.get(mapped, mapped)


def _usable_sector(value):
    if value is None or pd.isna(value):
        return ""
    label = str(value).strip()
    if not label or label.casefold() in {"nan", "none", "non classé", "non classe", "non renseigné", "non renseigne"}:
        return ""
    return _sector_fr(label)


def _ticker_zone(ticker):
    t = str(ticker or "").upper()
    if t.endswith((".PA", ".AS", ".DE", ".SW", ".MI", ".MC", ".BR", ".VI")) or t.endswith(".L"):
        return "Europe"
    if t.endswith((".TO", ".V")) or "." not in t:
        return "Amérique du Nord"
    return "Non renseigné"


def _zone_for(country, ticker, index=""):
    mapped = _map_entry(ticker)
    raw_country=str(country or "").strip()
    geo = COUNTRY_MAP.get(raw_country)
    if geo is None:
        folded=re.sub(r"[’`]", "'", raw_country.casefold())
        geo=next((v for k,v in COUNTRY_MAP.items() if re.sub(r"[’`]", "'", k.casefold())==folded),None)
    if geo and geo[1] != "Non renseigné":
        return geo[1]
    if str(country or "").strip().casefold() in {"autres", "others"}:
        return "Autres"
    if mapped:
        mapped_country = mapped.get("country", "")
        if mapped_country in {"Monde", "Europe", "Émergents"}:
            return mapped_country
        if mapped.get("index") in {"Monde", "Europe", "Émergents"}:
            return mapped["index"]
    fallback = _ticker_zone(ticker)
    return fallback if fallback != "Non renseigné" else "Autre / non renseigné"


STOCK_MAP = {
    "ASML.AS": ("ASML Holding", "Technologie", "Netherlands", "EUR"), "NVO": ("Novo Nordisk A/S", "Santé", "Denmark", "USD"), "AIR.PA": ("Airbus SE", "Industrie", "France", "EUR"),
    "EN.PA": ("Bouygues SA", "Industrie", "France", "EUR"), "TSLA": ("Tesla, Inc.", "Automobile", "United States", "USD"),
    "UBER": ("Uber Technologies, Inc.", "Technologie", "United States", "USD"), "SPGI": ("S&P Global Inc.", "Services financiers", "United States", "USD"),
    "TOI.V": ("Topicus.com Inc.", "Technologie", "Canada", "CAD"), "PXT.TO": ("Parex Resources Inc.", "Énergie", "Canada", "CAD"),
    "AAPL": ("Apple Inc.", "Technologie", "United States", "USD"), "MSFT": ("Microsoft Corporation", "Technologie", "United States", "USD"),
    "NVDA": ("NVIDIA Corporation", "Technologie", "United States", "USD"), "MC.PA": ("LVMH", "Consommation de luxe", "France", "EUR"),
    "TTE.PA": ("TotalEnergies SE", "Énergie", "France", "EUR"), "SAP.DE": ("SAP SE", "Technologie", "Germany", "EUR"),
    "NESN.SW": ("Nestlé S.A.", "Consommation de base", "Switzerland", "CHF"),
    "ALVIO.PA": ("Valerio Therapeutics", "Santé", "France", "EUR"),
}
_METADATA_CACHE: dict[str, dict] = {}


def format_number(value, decimals=0):
    if value is None or pd.isna(value): return "—"
    s=f"{float(value):,.{decimals}f}"
    return s.replace(",", "\u202f").replace(".", ",")


def format_eur(value, decimals=0): return f"{format_number(value, decimals)} €"
def format_pct(value, decimals=1): return f"{format_number(value*100, decimals)} %"



def read_portfolio(file_or_path) -> pd.DataFrame:
    """Read CSV/XLSX holdings, including optional cash tab and Type=Cash rows."""
    cash_sheet = pd.DataFrame()
    sector_sheet = pd.DataFrame()
    is_excel = (hasattr(file_or_path, "name") and str(file_or_path.name).lower().endswith((".xlsx", ".xls"))) or (isinstance(file_or_path, (str, Path)) and str(file_or_path).lower().endswith((".xlsx", ".xls")))
    if isinstance(file_or_path, pd.DataFrame):
        df = file_or_path.copy()
    elif is_excel:
        sheets = pd.read_excel(file_or_path, sheet_name=None)
        main_name = "Portefeuille" if "Portefeuille" in sheets else next((n for n in sheets if n.casefold() != "cash"), next(iter(sheets)))
        df = sheets[main_name].copy()
        cash_sheet = next((v.copy() for k, v in sheets.items() if k.casefold() == "cash"), pd.DataFrame())
        sector_sheet = next((v.copy() for k, v in sheets.items() if k.casefold() == "secteurs_etf"), pd.DataFrame())
    elif isinstance(file_or_path, (str, bytes, Path)):
        df = pd.read_csv(file_or_path, sep=None, engine="python")
    else:
        df = pd.read_csv(file_or_path, sep=None, engine="python")
    df.columns = [str(c).strip() for c in df.columns]
    if not cash_sheet.empty:
        cash_sheet.columns = [str(c).strip() for c in cash_sheet.columns]
        required_cash = {"Enveloppe", "Montant"}
        if required_cash.issubset(cash_sheet.columns):
            cash_rows = pd.DataFrame({"Ticker": "CASH", "Quantite": cash_sheet["Montant"], "Enveloppe": cash_sheet["Enveloppe"], "Devise": cash_sheet["Devise"] if "Devise" in cash_sheet else "EUR", "Type": "Cash"})
            df = pd.concat([df, cash_rows], ignore_index=True, sort=False)
    if "Type" in df:
        cash_type = df["Type"].fillna("").astype(str).str.strip().str.casefold().isin({"cash", "liquidités", "liquidites"})
        if "Ticker" not in df: df["Ticker"] = ""
        df.loc[cash_type, "Ticker"] = "CASH"
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing: raise ValueError("Colonnes obligatoires absentes : " + ", ".join(missing))
    df = df.dropna(subset=["Ticker", "Enveloppe"]).copy()
    df["Ticker"] = df["Ticker"].map(_normalize_ticker)
    df["Enveloppe"] = df["Enveloppe"].map(normalize_envelope)
    df["Quantite"] = pd.to_numeric(df["Quantite"], errors="coerce")
    df = df.dropna(subset=["Quantite"]); df = df[(df.Ticker != "") & (df.Quantite > 0)].copy()
    for c in OPTIONAL_COLUMNS:
        if c not in df: df[c] = ""
        df[c] = df[c].fillna("")
    if df.empty: raise ValueError("Aucune ligne exploitable : vérifiez les tickers et les quantités positives.")
    result = df.groupby(["Ticker", "Enveloppe"] + OPTIONAL_COLUMNS, dropna=False, as_index=False)["Quantite"].sum()
    result.attrs["secteurs_etf"] = sector_sheet
    return result


def top_n_categories(frame, category, value, limit=40, secondary=None):
    """Aggregate normalized labels, omit sub-0.50 EUR rows, and create Autres only when needed."""
    if frame.empty:
        return frame.copy()
    work=frame.copy()
    labels=work[category].fillna("Non renseigné").astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    labels=labels.mask(labels.eq(""), "Non renseigné")
    normalized=labels.str.casefold()
    work[category]=labels.groupby(normalized, sort=False).transform("first")
    group=[category]+([secondary] if secondary else [])
    work[value]=pd.to_numeric(work[value], errors="coerce").fillna(0)
    work=work.groupby(group, as_index=False, dropna=False)[value].sum()
    totals=work.groupby(category, as_index=False, dropna=False)[value].sum()
    totals=totals[pd.to_numeric(totals[value], errors="coerce").fillna(0)>0].sort_values(value, ascending=False, kind="stable")
    work=work[work[category].isin(totals[category])]
    if work.empty:
        return work
    limit=max(0, int(limit))
    # A real source category named "Autres" is not the same as the synthetic
    # overflow bucket. Keep it intact and only create overflow when rows exist.
    ranked=[x for x in totals[category].tolist() if str(x).strip().casefold()!="autres"]
    keep=ranked[:limit]
    keep_set=set(keep)
    omitted=set(ranked[limit:])
    overflow_label="__AUTRES_AGREGES__"
    if omitted:
        work[category]=work[category].where(~work[category].isin(omitted), overflow_label)
    result=work.groupby(group, as_index=False, dropna=False)[value].sum()
    result=result[pd.to_numeric(result[value], errors="coerce").fillna(0)>=0.5].copy()
    if result.empty:
        return result
    present=set(result[category].astype(str))
    order=list(dict.fromkeys([x for x in keep if x in present]+([x for x in totals[category].tolist() if str(x).strip().casefold()=="autres" and x in present])+([overflow_label] if overflow_label in present else [])))
    result[category]=pd.Categorical(result[category], categories=order, ordered=True)
    return result.sort_values(category, kind="stable").reset_index(drop=True)


def normalize_index_family(value):
    """Normalize common benchmark variants while retaining useful detailed labels."""
    label = re.sub(r"\s+", " ", str(value or "").strip())
    folded = label.casefold()
    if "nasdaq" in folded and ("100" in folded or "-100" in folded):
        return "Nasdaq-100"
    if any(x in folded for x in ("euro stoxx 50", "eurozone 50", "stoxx eurozone 50")) and not any(x in folded for x in ("600", "europe 600", "msci europe value")):
        return "EURO STOXX 50"
    if "s&p" in folded or "s & p" in folded or "standard & poor" in folded or "standard and poor" in folded:
        if "500" in folded:
            return "S&P 500"
    return label or "Indice non renseigné"


def _label_other_count(frame, category, source, source_category, limit, item_label="ligne"):
    """Give the plotted Autres bar a count of source entities represented."""
    out=frame.copy()
    overflow_label="__AUTRES_AGREGES__"
    if out.empty or not out[category].astype(str).eq(overflow_label).any():
        return out, list(out[category].dropna().astype(str).unique())
    ranked=source.groupby(source_category, dropna=False)["Valeur EUR"].sum().sort_values(ascending=False,kind="stable")
    ranked=[x for x in ranked.index.tolist() if str(x).strip().casefold()!="autres"]
    omitted=set(ranked[max(0,int(limit)):])
    count=len(omitted)
    # Suppress a synthetic empty bar if source totals have no omitted categories.
    if count == 0:
        out=out[out[category].astype(str).ne(overflow_label)].copy()
        return out, list(out[category].dropna().astype(str).unique())
    plural = {"catégorie": "catégories", "zone": "zones", "ligne": "lignes"}
    noun = item_label if count == 1 else plural.get(item_label, item_label + "s")
    other_label=f"Autres ({count} {noun})"
    out[category]=out[category].astype(str).replace({overflow_label:other_label})
    order=list(dict.fromkeys(out[category].dropna().astype(str).tolist()))
    return out, order


def _map_entry(ticker):
    ticker=_normalize_ticker(ticker)
    entry=ETF_MAP.get(ticker,{})
    quote_currency=entry.get("quote_currency")
    if not quote_currency:
        quote_currency="GBP" if ticker.endswith(".L") else ("EUR" if ticker.endswith((".PA",".AS",".DE",".F")) else None)
    return {**entry, **({"quote_currency":quote_currency} if quote_currency else {})}

TICKER_INDEX = {"SP5.PA":"S&P 500", "PE500.PA":"S&P 500", "ESE.PA":"S&P 500", "LQQ.PA":"Nasdaq-100", "UST.PA":"Nasdaq-100", "PUST.PA":"Nasdaq-100", "CL2.PA":"Nasdaq-100", "WLD.PA":"MSCI World", "CW8.PA":"MSCI World", "EWLD.PA":"MSCI World", "WPEA.PA":"MSCI World", "DCAM.PA":"MSCI World", "MSE.PA":"EURO STOXX 50", "MGT.PA":"Dow Jones Global Titans 50", "ETZ.PA":"STOXX Europe 600", "CSX5.AS":"EURO STOXX 50", "CV9.PA":"MSCI Europe Value", "LEM.PA":"MSCI Emerging Markets", "PAEEM.PA":"MSCI Emerging Markets", "IUMO.L":"MSCI USA Momentum Factor", "0P00008W4T.F":"Fonds actions solidaire ESR", "EQQQ.PA":"Nasdaq-100"}

SECTOR_ALIASES = {"Automobile":"Consommation cyclique", "Automotive":"Consommation cyclique", "Consommation de luxe":"Consommation cyclique", "Consommation":"Consommation cyclique", "Consommation de base":"Consommation défensive", "Communication":"Services de communication", "Matériaux":"Matériaux de base"}

def _parse_sector_weights(value):
    """Parse 'Technologie:40;Santé:12' and normalize positive weights to 100."""
    weights = {}
    if not isinstance(value, str) or not value.strip(): return weights
    for item in value.split(";"):
        if not item.strip(): continue
        if ":" not in item: raise ValueError(f"Ventilation sectorielle invalide : {item}")
        name, raw = item.rsplit(":", 1)
        name = SECTOR_ALIASES.get(_sector_fr(name.strip()), _sector_fr(name.strip()))
        amount = float(raw.strip().replace("%", "").replace(",", "."))
        if amount < 0: raise ValueError("Les poids sectoriels doivent être positifs.")
        weights[name] = weights.get(name, 0) + amount
    total = sum(weights.values())
    return {k: v / total * 100 for k, v in weights.items()} if total else {}

def _normalize_index_key(value):
    """Canonical key for matching raw benchmark labels; never converts to a display family."""
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold()


def _custom_sector_table(raw):
    if raw is None or getattr(raw, "empty", True): return {}
    data = raw.copy(); data.columns = [str(c).strip() for c in data.columns]
    if not {"Indice", "Secteur", "Poids"}.issubset(data.columns): return {}
    result = {}
    for _, row in data.iterrows():
        idx, sector = str(row["Indice"]).strip(), str(row["Secteur"]).strip()
        key = _normalize_index_key(idx)
        try: weight = float(str(row["Poids"]).replace("%", "").replace(",", "."))
        except (TypeError, ValueError): continue
        if key and sector and weight > 0:
            sector = SECTOR_ALIASES.get(_sector_fr(sector), _sector_fr(sector))
            result.setdefault(key, {})[sector] = result.setdefault(key, {}).get(sector, 0) + weight
    for key, weights in result.items():
        total = sum(weights.values())
        if total: result[key] = {k: v / total * 100 for k, v in weights.items()}
    return result

def _normalize_ticker(value):
    """Canonical Yahoo symbol: trim/case-fold whitespace without dropping market suffixes."""
    return re.sub(r"\s+", "", str(value or "")).upper()


def _canonical_columns(frame):
    data=frame.copy()
    data.columns=[str(c).strip() for c in data.columns]
    aliases={str(c).casefold().replace("_", " ").strip():c for c in data.columns}
    rename={}
    for canonical, candidates in {
        "Ticker":("ticker", "symbole", "symbol"),
        "Poids %":("poids %", "poids", "weight %", "weight", "allocation %"),
        "Secteur":("secteur", "sector"),
        "Zone or Pays":("zone or pays", "zone", "pays", "country", "geography"),
    }.items():
        found=next((aliases[x] for x in candidates if x in aliases),None)
        if found is not None: rename[found]=canonical
    return data.rename(columns=rename)


def _weight_table(raw, dimension, key_col):
    if raw is None or getattr(raw, "empty", True): return {}
    data=_canonical_columns(raw)
    if not {"Ticker", key_col, "Poids %"}.issubset(data.columns): return {}
    out={}
    for _,r in data.iterrows():
        ticker=_normalize_ticker(r.get("Ticker", "")); label=str(r.get(key_col, "")).strip()
        try: w=float(str(r.get("Poids %",0)).replace("%","").replace(",","."))
        except Exception: continue
        if ticker and label and w>0: out.setdefault(ticker,{})[label]=out.setdefault(ticker,{}).get(label,0)+w
    for t,weights in out.items():
        total=sum(weights.values())
        if total: out[t]={k:v*100/total for k,v in weights.items()}
    return out

def _reference_etf_tables(raw):
    if raw is None: return {},{},pd.DataFrame()
    try:
        sheets=pd.read_excel(raw,sheet_name=None) if not isinstance(raw,dict) else raw
    except Exception: return {},{},pd.DataFrame()
    def get(name): return next((v for k,v in sheets.items() if str(k).strip().casefold()==name.casefold()),pd.DataFrame())
    sectors=_weight_table(get("Secteurs"),"sector","Secteur")
    geos=_weight_table(get("Geographie"),"geo","Zone or Pays")
    if not sectors and not get("Secteurs_ETF").empty:
        legacy=get("Secteurs_ETF"); legacy.columns=[str(c).strip() for c in legacy.columns]
        if {"Indice","Secteur","Poids"}.issubset(legacy.columns):
            mapped={}
            for _,r in legacy.iterrows():
                idx=str(r.Indice).strip(); ticker=next((t for t,i in TICKER_INDEX.items() if i==idx),"")
                if ticker: mapped.setdefault(ticker,[]).append({"Ticker":ticker,"Secteur":r.Secteur,"Poids %":r.Poids})
            for t,rows in mapped.items(): sectors[t]=_weight_table(pd.DataFrame(rows),"sector","Secteur").get(t,{})
    return sectors,geos,_canonical_columns(get("ETF"))


def _sector_action_overrides(raw):
    """Read optional Secteurs_actions sheet (Ticker, Secteur, optional Pays)."""
    if raw is None: return {}
    try:
        sheets=pd.read_excel(raw,sheet_name=None) if not isinstance(raw,dict) else raw
    except Exception:
        return {}
    sheet=next((v.copy() for k,v in sheets.items() if str(k).strip().casefold()=="secteurs_actions"),pd.DataFrame())
    if sheet.empty: return {}
    sheet.columns=[str(c).strip() for c in sheet.columns]
    if not {"Ticker","Secteur"}.issubset(sheet.columns): return {}
    result={}
    for _,row in sheet.iterrows():
        ticker=_normalize_ticker(row.get("Ticker","")); sector=str(row.get("Secteur","")).strip()
        country=str(row.get("Pays","")).strip() if "Pays" in sheet.columns and pd.notna(row.get("Pays")) else ""
        if ticker and sector:
            result[ticker]={"Secteur":_sector_fr(sector),"Pays":country}
    return result

def _known_fund_tickers(reference=None):
    _,_,meta=_reference_etf_tables(reference)
    from_reference=set(meta["Ticker"].dropna().map(_normalize_ticker)) if "Ticker" in meta.columns else set()
    return set(map(_normalize_ticker, ETF_MAP)) | from_reference

def _is_fund_type(ticker, quote_type="", known_funds=None):
    qtype=str(quote_type or "").strip().upper()
    if qtype in {"EQUITY", "STOCK"}: return False
    if qtype in {"ETF", "MUTUALFUND", "MUTUAL FUND", "FUND", "CLOSEDEND FUND"}: return True
    return _normalize_ticker(ticker) in (known_funds if known_funds is not None else set(map(_normalize_ticker, ETF_MAP)))


def _security_type_label(ticker, quote_type=""):
    if _normalize_ticker(ticker) == "0P00008W4T.F": return "Fonds d’épargne salariale"
    return "ETF" if _is_fund_type(ticker, quote_type) else (str(quote_type or "Action").strip() or "Action")

def _hex_rgb(color):
    return tuple(int(color[i:i+2], 16) / 255 for i in (1, 3, 5))

def _contrast_text(color):
    r, g, b = _hex_rgb(color)
    luminance = 0.2126*r + 0.7152*g + 0.0722*b
    return "#17211C" if luminance > 0.52 else "#FFFFFF"

def _treemap_nodes(frame, envelope_colors):
    """Build a clean explicit parent/leaf tree, including envelopes with one holding."""
    roots=[]; child_labels=[]; child_parents=[]; child_values=[]; child_ids=[]; child_colors=[]; child_custom=[]
    if frame is None or frame.empty or not {"Enveloppe", "_Tuile", "Valeur EUR"}.issubset(frame.columns):
        return {"ids":[],"labels":[],"parents":[],"values":[],"colors":[],"text_colors":[],"weights":[]}
    clean=frame[["Enveloppe","_Tuile","Valeur EUR"]].copy()
    clean["Valeur EUR"]=pd.to_numeric(clean["Valeur EUR"],errors="coerce")
    clean=clean.dropna(subset=["Enveloppe","Valeur EUR"])
    clean=clean[clean["Valeur EUR"]>=0.5].copy()
    clean["Enveloppe"]=clean["Enveloppe"].astype(str).str.strip()
    clean["_Tuile"]=clean["_Tuile"].fillna("").astype(str).str.strip().replace("", "Sans libellé")
    clean=clean[clean["Enveloppe"].ne("")]
    clean["Valeur EUR"]=clean["Valeur EUR"].clip(lower=0)
    total=float(clean["Valeur EUR"].sum())
    if not total:
        return {"ids":[],"labels":[],"parents":[],"values":[],"colors":[],"text_colors":[],"weights":[]}
    for env, group in clean.groupby("Enveloppe",sort=False):
        group=group.groupby("_Tuile",as_index=False,sort=False)["Valeur EUR"].sum()
        group=group[group["Valeur EUR"]>=0.5].sort_values("Valeur EUR",ascending=False,kind="stable").reset_index(drop=True)
        if group.empty: continue
        env=str(env); parent_id=f"env::{env}"
        base=envelope_colors.get(env,envelope_colors.get("Autre","#8A948D"))
        hue, _, base_sat=colorsys.rgb_to_hls(*_hex_rgb(base))
        count=len(group); parent_value=float(group["Valeur EUR"].sum())
        roots.append((parent_id,env,parent_value,base))
        for i, row in group.iterrows():
            label=str(row["_Tuile"]); value=float(row["Valeur EUR"])
            # A broad but restrained lightness/saturation range keeps every leaf legible
            # and visibly related to its envelope. Rank is stable by descending value.
            rank=i/max(1,count-1)
            light=0.58 + 0.22*rank
            saturation=(min(0.12,base_sat*1.8) if base_sat < 0.12 else min(0.78,max(0.42,base_sat*0.78 + 0.12*(1-rank))))
            rgb=colorsys.hls_to_rgb(hue,light,saturation)
            shade="#{:02X}{:02X}{:02X}".format(*(round(x*255) for x in rgb))
            child_labels.append(label); child_parents.append(parent_id); child_values.append(value)
            # Index-based IDs avoid collisions from repeated labels, punctuation, or parent names.
            child_ids.append(f"{parent_id}::holding::{i}"); child_colors.append(shade); child_custom.append(value/total)
    ids=[x[0] for x in roots]+child_ids
    labels=[x[1] for x in roots]+child_labels
    parents=[""]*len(roots)+child_parents
    values=[x[2] for x in roots]+child_values
    colors=[x[3] for x in roots]+child_colors
    custom=[x[2]/total for x in roots]+child_custom
    text_colors=[_contrast_text(x) for x in colors]
    return {"ids":ids,"labels":labels,"parents":parents,"values":values,"colors":colors,"text_colors":text_colors,"weights":custom}

def group_small_slices(frame, category, value, threshold=.02, max_categories=6, other_label="Autres devises"):
    """Group sub-threshold categories and cap pie slices, preserving their summed value."""
    if frame.empty: return frame.copy()
    data=frame[[category,value]].copy()
    data[value]=pd.to_numeric(data[value],errors="coerce").fillna(0).clip(lower=0)
    data=data[data[value]>0].groupby(category,as_index=False,dropna=False)[value].sum()
    if data.empty: return data
    total=float(data[value].sum())
    data[category]=data[category].fillna("").astype(str)
    other_mask=data[category].str.casefold().isin({"autres devises","autres","other","others"})
    small=(data[value]/total < threshold) | other_mask
    retained=data.loc[~small].sort_values(value,ascending=False,kind="stable")
    # Reserve one slice for the aggregate when grouping is needed; max_categories is a hard cap.
    if len(retained)+int(small.any())>max_categories:
        keep_n=max_categories-1
        excess=retained.iloc[keep_n:]
        small_values=float(data.loc[small,value].sum())+float(excess[value].sum())
        retained=retained.iloc[:keep_n]
    else:
        small_values=float(data.loc[small,value].sum())
    rows=retained.to_dict("records")
    if small_values>0: rows.append({category:other_label,value:small_values})
    return pd.DataFrame(rows,columns=[category,value]).sort_values(value,ascending=False,kind="stable").reset_index(drop=True)

def sector_lookthrough(securities, decompose=True, custom_table=None, reference=None):
    if securities.empty: return pd.DataFrame(columns=["Ticker","Enveloppe","Secteur","Valeur EUR"])
    custom=_custom_sector_table(custom_table); sec_ref,_,ref_meta= _reference_etf_tables(reference)
    reference_funds=set(ref_meta["Ticker"].dropna().map(_normalize_ticker)) if "Ticker" in ref_meta.columns else set()
    reference_indices={}
    if {"Ticker", "Indice"}.issubset(ref_meta.columns):
        reference_indices={_normalize_ticker(r.Ticker):str(r.Indice).strip() for r in ref_meta[["Ticker","Indice"]].itertuples(index=False) if pd.notna(r.Ticker) and pd.notna(r.Indice) and str(r.Indice).strip()}
    known_funds=set(map(_normalize_ticker,ETF_MAP))
    rows=[]
    for _,row in securities.iterrows():
        value=float(row.get("Valeur EUR",0) or 0); ticker=_normalize_ticker(row.get("Ticker","")); base={"Ticker":ticker,"Enveloppe":row.get("Enveloppe","Autre")}
        override=_parse_sector_weights(str(row.get("Repartition_secteurs","") or "")); raw_index=str(row.get("Indice","")).strip()
        reference_index=reference_indices.get(ticker, "")
        mapped_index=_map_entry(ticker).get("index", "")
        # If an imported label is already a family name, prefer the detailed raw index from ETF metadata.
        raw_is_family=bool(raw_index) and normalize_index_family(raw_index).casefold()==raw_index.casefold()
        raw_candidates=([reference_index, mapped_index, raw_index] if raw_is_family else [raw_index, reference_index, mapped_index])
        weights=override or sec_ref.get(ticker,{})
        if not weights:
            for index_key in dict.fromkeys(_normalize_index_key(x) for x in raw_candidates if x):
                if index_key in custom:
                    weights=custom[index_key]; break
        is_fund=str(row.get("Type","")).strip().upper() in {"ETF","MUTUALFUND","MUTUAL FUND","FUND"} or ticker in reference_funds or ticker in known_funds
        if decompose and weights:
            for sector,pct in weights.items(): rows.append({**base,"Secteur":SECTOR_ALIASES.get(_sector_fr(sector),_sector_fr(sector)),"Valeur EUR":value*pct/100})
        else:
            sector=str(row.get("Secteur","Non classé") or "Non classé")
            if decompose and is_fund: sector="Non décomposé"
            rows.append({**base,"Secteur":sector,"Valeur EUR":value})
    result=pd.DataFrame(rows,columns=["Ticker","Enveloppe","Secteur","Valeur EUR"])
    expected=float(pd.to_numeric(securities["Valeur EUR"],errors="coerce").fillna(0).sum())
    if not result.empty and abs(expected-float(result["Valeur EUR"].sum()))>max(.01,abs(expected)*1e-9): raise AssertionError("Ventilation sectorielle non réconciliée")
    return result

def geography_lookthrough(securities, reference=None):
    _,geo_ref,_=_reference_etf_tables(reference); rows=[]
    for _,r in securities.iterrows():
        ticker=_normalize_ticker(r.get("Ticker","")); value=float(r.get("Valeur EUR",0) or 0); weights=geo_ref.get(ticker)
        if weights:
            for place,pct in weights.items():
                country=place; zone=_zone_for(country,ticker,str(r.get("Indice","")))
                rows.append({"Ticker":ticker,"Enveloppe":r.get("Enveloppe","Autre"),"Pays affiché":_country_display(country),"Zone":zone,"Valeur EUR":value*pct/100})
        else:
            raw_country=r.get("Pays", "")
            country="" if pd.isna(raw_country) else str(raw_country).strip()
            if not country or country.casefold() in {"non renseigné", "non renseigne", "unknown", "nan", "none"}:
                country=_map_entry(ticker).get("country", "")
            country=country or "Non renseigné"
            zone=_zone_for(country,ticker,str(r.get("Indice", "")))
            rows.append({"Ticker":ticker,"Enveloppe":r.get("Enveloppe","Autre"),"Pays affiché":_country_display(country),"Zone":zone,"Valeur EUR":value})
    result=pd.DataFrame(rows,columns=["Ticker","Enveloppe","Pays affiché","Zone","Valeur EUR"])
    expected=float(pd.to_numeric(securities["Valeur EUR"],errors="coerce").fillna(0).sum())
    if not result.empty and abs(expected-float(result["Valeur EUR"].sum()))>max(.01,abs(expected)*1e-9): raise AssertionError("Ventilation géographique non réconciliée")
    return result


def _country_display(country):
    g=COUNTRY_MAP.get(country)
    if g: return g[0]
    folded=re.sub(r"[’`]", "'", str(country or "").strip().casefold())
    if folded in {"zone euro", "zone de l'euro", "eurozone", "euro zone", "euro-zone", "euro area"}: return "Zone euro"
    return country or "Non renseigné"


COUNTRY_CURRENCY = {
    "usa":"USD", "united states":"USD", "états-unis":"USD", "etats-unis":"USD", "united states of america":"USD",
    "japan":"JPY", "japon":"JPY", "united kingdom":"GBP", "royaume-uni":"GBP", "switzerland":"CHF", "suisse":"CHF",
    "canada":"CAD", "australia":"AUD", "australie":"AUD", "denmark":"DKK", "danemark":"DKK", "sweden":"SEK", "suède":"SEK", "norway":"NOK", "norvège":"NOK",
    "china":"CNY", "chine":"CNY", "hong kong":"HKD", "taiwan":"TWD", "taïwan":"TWD", "south korea":"KRW", "corée du sud":"KRW", "india":"INR", "inde":"INR",
    "saudi arabia":"SAR", "arabie saoudite":"SAR", "new zealand":"NZD", "nouvelle-zélande":"NZD", "poland":"PLN", "pologne":"PLN", "czech republic":"CZK", "tchéquie":"CZK", "hungary":"HUF", "hongrie":"HUF", "turkey":"TRY", "turquie":"TRY",
    "brazil":"BRL", "brésil":"BRL", "mexico":"MXN", "mexique":"MXN", "south africa":"ZAR", "afrique du sud":"ZAR", "singapore":"SGD", "singapour":"SGD",
    "europe":"EUR", "european union":"EUR", "europe hors zone euro":"Zones multidevises",
    "zone euro":"EUR", "zone de l’euro":"EUR", "zone de l'euro":"EUR", "eurozone":"EUR", "euro zone":"EUR", "euro-zone":"EUR", "euro area":"EUR",
    "france":"EUR", "germany":"EUR", "allemagne":"EUR", "netherlands":"EUR", "pays-bas":"EUR", "italy":"EUR", "italie":"EUR", "spain":"EUR", "espagne":"EUR", "belgium":"EUR", "belgique":"EUR", "finland":"EUR", "finlande":"EUR", "ireland":"EUR", "irlande":"EUR", "portugal":"EUR", "austria":"EUR", "autriche":"EUR", "luxembourg":"EUR", "greece":"EUR", "grèce":"EUR", "estonia":"EUR", "latvia":"EUR", "lituania":"EUR", "lithuania":"EUR", "slovakia":"EUR", "slovénie":"EUR", "slovenia":"EUR", "cyprus":"EUR", "chypre":"EUR", "malta":"EUR",
    "north america":"Zones multidevises", "amérique du nord":"Zones multidevises", "amerique du nord":"Zones multidevises", "asia ex japan":"Zones multidevises", "asie hors japon":"Zones multidevises",
    "emerging markets":"Zones multidevises", "marchés émergents":"Zones multidevises", "marches emergents":"Zones multidevises", "émergents":"Zones multidevises", "emergents":"Zones multidevises",
    "autres":"Autres devises", "others":"Autres devises", "monde":"Zones multidevises", "world":"Zones multidevises",
}


def _economic_currency(country):
    label=str(country or "Non renseigné").strip()
    key=re.sub(r"[’`]", "'", label.casefold())
    currency=COUNTRY_CURRENCY.get(key)
    if currency in {"Émergents", "Autres devises"}: return "Autres devises"
    if currency == "Zones multidevises": return "Zones multidevises"
    if currency: return currency
    if re.fullmatch(r"[A-Za-z]{3}",label): return label.upper()
    return "Autres devises"


def economic_currency_lookthrough(securities, reference=None):
    """Allocate economic currency by ETF country look-through, or by issuer domicile for stocks."""
    _,geo_ref,_=_reference_etf_tables(reference)
    rows=[]
    for _,r in securities.iterrows():
        ticker=_normalize_ticker(r.get("Ticker", "")); value=float(r.get("Valeur EUR",0) or 0)
        if is_cash_ticker(ticker):
            rows.append({"Devise éco":str(r.get("Devise", "EUR") or "EUR").strip().upper(),"Valeur EUR":value}); continue
        raw_override=r.get("Devise_eco", "")
        override="" if pd.isna(raw_override) else str(raw_override).strip()
        geo=geo_ref.get(_normalize_ticker(ticker),{})
        # Fund geography look-through takes precedence over a single legacy Devise_eco entry.
        if geo:
            for place,pct in geo.items():
                rows.append({"Devise éco":_economic_currency(place),"Valeur EUR":value*pct/100})
            continue
        if override:
            rows.append({"Devise éco":_economic_currency(override),"Valeur EUR":value}); continue
        raw_country=r.get("Pays", "")
        country="" if pd.isna(raw_country) else str(raw_country).strip()
        if not country or country.casefold() in {"non renseigné", "non renseigne", "unknown", "nan", "none", "monde", "europe", "émergents", "emergents"}:
            country=_map_entry(ticker).get("country", country)
        rows.append({"Devise éco":_economic_currency(country),"Valeur EUR":value})
    return pd.DataFrame(rows,columns=["Devise éco","Valeur EUR"])


def _demo_quotes(tickers) -> pd.DataFrame:
    sample={"AIR.PA":(164.2,"EUR","Airbus SE","Industrie","France","EQUITY"),"MC.PA":(578.0,"EUR","LVMH","Consommation","France","EQUITY"),"TTE.PA":(61.4,"EUR","TotalEnergies","Énergie","France","EQUITY"),"CW8.PA":(525.0,"EUR","Amundi MSCI World","ETF Monde","Monde","ETF"),"AAPL":(248.0,"USD","Apple Inc.","Technologie","United States","EQUITY"),"MSFT":(492.0,"USD","Microsoft Corporation","Technologie","United States","EQUITY"),"NVDA":(184.0,"USD","NVIDIA Corporation","Technologie","United States","EQUITY"),"ASML.AS":(718.0,"EUR","ASML Holding","Technologie","Netherlands","EQUITY"),"SAP.DE":(228.0,"EUR","SAP SE","Technologie","Germany","EQUITY"),"NESN.SW":(79.0,"CHF","Nestlé S.A.","Consommation","Switzerland","EQUITY"),"NVO":(108.0,"USD","Novo Nordisk A/S","Santé","Denmark","EQUITY")}
    rows=[]
    for t in tickers:
        mapping=_map_entry(t); fallback=STOCK_MAP.get(t)
        price,cur,name,sector,country,typ=sample.get(t,(100.0,mapping.get("quote_currency",mapping.get("currency","EUR")),mapping.get("name",fallback[0] if fallback else t),mapping.get("sector",fallback[1] if fallback else "Non classé"),mapping.get("country",fallback[2] if fallback else "Non renseigné"),"ETF" if mapping else ("EQUITY" if fallback else "UNKNOWN")))
        fx={"EUR":1.0,"USD":0.92,"CHF":1.05,"GBP":1.18,"CAD":0.68}.get(cur,1.0)
        rows.append({"Ticker":t,"Prix":price,"Devise":cur,"FX vers EUR":fx,"Nom":name,"Secteur":_sector_fr(sector),"Pays":country,"Type":typ,"Erreur":""})
    return pd.DataFrame(rows)


def _get_yahoo_meta(yf, ticker, attempts=3):
    if ticker in _METADATA_CACHE: return _METADATA_CACHE[ticker]
    last={}
    for attempt in range(attempts):
        try:
            obj=yf.Ticker(ticker); info={}
            try: info=obj.info or {}
            except Exception: pass
            if not info:
                try: info=obj.get_info() or {}
                except Exception: pass
            fast={}
            try: fast=dict(obj.fast_info or {})
            except Exception: pass
            if not isinstance(info,dict): info={}
            qtype=info.get("quoteType") or info.get("quote_type") or ""
            if not qtype:
                try: qtype=(obj.get_history_metadata() or {}).get("instrumentType","")
                except Exception: pass
            result={"info":info,"fast":fast,"quoteType":str(qtype).upper()}
            # Cache only metadata that can actually classify an issuer. Empty/partial
            # Yahoo responses are retried on later runs; workbook overrides remain the offline fallback.
            if info.get("sector") and info.get("country"):  # require a complete issuer classification before long-lived caching
                _METADATA_CACHE[ticker]=result
                return result
            last=result
        except Exception as exc:
            last={"error":str(exc)}
        if attempt+1<attempts: time.sleep(0.25*(attempt+1))
    return last


def _fx_spot(yf, currency):
    if currency=="EUR": return 1.0
    ticker=_currency_fx_ticker(currency)
    for attempt in range(2):
        try:
            obj=yf.Ticker(ticker)
            try:
                v=(obj.fast_info or {}).get("lastPrice")
                if v and math.isfinite(float(v)): return float(v)
            except Exception: pass
            h=obj.history(period="5d")
            if not h.empty:
                v=float(h.Close.dropna().iloc[-1])
                if math.isfinite(v): return v
        except Exception:
            if attempt==0: time.sleep(.2)
    raise ValueError(f"conversion {currency}/EUR indisponible")


def _fetch_quotes(tickers, demo=False):
    if demo: return _demo_quotes(tickers)
    import yfinance as yf
    rows=[]
    for ticker in tickers:
        m=_map_entry(ticker); stock=STOCK_MAP.get(ticker)
        try:
            meta=_get_yahoo_meta(yf,ticker); info=meta.get("info",{}); fast=meta.get("fast",{})
            price=info.get("regularMarketPrice") or info.get("currentPrice") or fast.get("lastPrice") or fast.get("regularMarketPrice")
            if not price:
                h=yf.Ticker(ticker).history(period="5d",auto_adjust=True)
                if not h.empty: price=float(h.Close.dropna().iloc[-1])
            if not price or not math.isfinite(float(price)): raise ValueError("cours indisponible")
            currency=str(info.get("currency") or fast.get("currency") or m.get("quote_currency") or m.get("currency") or (stock[3] if stock else "EUR")).upper()
            fx=_fx_spot(yf,currency)
            qtype=meta.get("quoteType","")
            is_fund=_is_fund_type(ticker,qtype)
            if is_fund:
                sector=m.get("sector") or "ETF – Diversifié"
                country=m.get("country") or info.get("country") or "Non renseigné"
            elif info:
                sector=_sector_fr(info.get("sector") or (stock[1] if stock else "Non classé"))
                country=info.get("country") or (stock[2] if stock else "Non renseigné")
            elif stock:
                sector,country=stock[1],stock[2]
            else: sector,country="Non classé","Non renseigné"
            name=(info.get("longName") or info.get("shortName") or m.get("name") or (stock[0] if stock else ticker))
            rows.append({"Ticker":ticker,"Prix":float(price),"Devise":currency,"FX vers EUR":float(fx),"Nom":name,"Secteur":sector,"Pays":country,"Type":_security_type_label(ticker, qtype or ("EQUITY" if stock or _ticker_zone(ticker)=="Europe" or "." not in ticker else "UNKNOWN")),"Erreur":""})
        except Exception as exc:
            is_fund=_is_fund_type(ticker,meta.get("quoteType",""))
            fallback_sector=(m.get("sector") or "ETF – Diversifié") if is_fund else (stock[1] if stock else "Non classé")
            fallback_country=(m.get("country") or "Non renseigné") if is_fund else (stock[2] if stock else "Non renseigné")
            fallback_name=m.get("name") or (stock[0] if stock else ticker)
            rows.append({"Ticker":ticker,"Prix":None,"Devise":m.get("quote_currency",m.get("currency",stock[3] if stock else "—")),"FX vers EUR":None,"Nom":fallback_name,"Secteur":fallback_sector,"Pays":fallback_country,"Type":_security_type_label(ticker, meta.get("quoteType") or ("EQUITY" if stock or _ticker_zone(ticker)=="Europe" or "." not in ticker else "UNKNOWN")),"Erreur":str(exc)[:180]})
    return pd.DataFrame(rows)


def _cash_fx_quotes(portfolio, demo=False):
    """Synthetic cash rows; only non-EUR conversion rates may require a currency FX lookup."""
    cash=portfolio[portfolio.Ticker.map(is_cash_ticker)]
    if cash.empty: return pd.DataFrame(columns=["Ticker","Prix","Devise","FX vers EUR","Nom","Secteur","Pays","Type","Erreur"])
    currencies=sorted(set((cash.get("Devise",pd.Series("EUR",index=cash.index)).fillna("EUR").astype(str).str.strip().str.upper().replace("", "EUR"))))
    demo_fx={"EUR":1.0,"USD":0.92,"CHF":1.05,"GBP":1.18,"CAD":0.68}
    rows=[]
    for t,cur in cash[["Ticker","Devise"]].drop_duplicates().itertuples(index=False,name=None) if "Devise" in cash else [(t,"EUR") for t in cash.Ticker.unique()]:
        cur=str(cur or "EUR").strip().upper()
        try:
            fx=demo_fx.get(cur,1.0) if demo else _fx_spot(__import__("yfinance"),cur)
            err=""
        except Exception as exc: fx=float("nan"); err=str(exc)
        rows.append({"Ticker":t,"Prix":1.0,"Devise":cur,"FX vers EUR":fx,"Nom":"Liquidités","Secteur":"Liquidités","Pays":"Liquidités","Type":"CASH","Erreur":err})
    return pd.DataFrame(rows)


def aggregate_positions(portfolio: pd.DataFrame, quotes: pd.DataFrame, sector_overrides=None) -> pd.DataFrame:
    cash_portfolio=portfolio[portfolio.Ticker.map(is_cash_ticker)].copy()
    security_portfolio=portfolio[~portfolio.Ticker.map(is_cash_ticker)].copy()
    security_quotes=quotes[~quotes.Ticker.map(is_cash_ticker)].copy() if not quotes.empty else quotes
    out=security_portfolio.merge(security_quotes,on="Ticker",how="left",suffixes=("","_quote"))
    portfolio_sector=out.get("Secteur",pd.Series("",index=out.index)).fillna("").astype(str).str.strip()
    portfolio_country=security_portfolio.get("Pays",pd.Series("",index=security_portfolio.index)).reset_index(drop=True).fillna("").astype(str).str.strip()
    if not cash_portfolio.empty:
        fx_lookup={str(r.Devise).upper():(r["FX vers EUR"],r.get("Erreur", "")) for _,r in quotes[quotes.Ticker.map(is_cash_ticker)].drop_duplicates("Devise").iterrows()} if not quotes.empty else {}
        cash_rows=[]
        for _,r in cash_portfolio.iterrows():
            cur=str(r.get("Devise") or "EUR").strip().upper()
            fx,error=fx_lookup.get(cur,(1.0,""))
            cash_rows.append({**r.to_dict(),"Prix":1.0,"Devise":cur,"FX vers EUR":fx,"Nom":"Liquidités","Secteur":"Liquidités","Pays":"Liquidités","Type":"CASH","Erreur":error})
        cash_df=pd.DataFrame(cash_rows)
        out=pd.concat([out,cash_df],ignore_index=True,sort=False)
    cash_mask=out.Ticker.map(is_cash_ticker)
    for c,d in (("Prix",float("nan")),("FX vers EUR",float("nan"))): out[c]=pd.to_numeric(out.get(c,d),errors="coerce")
    for col,default in (("Devise","EUR"),("Type","UNKNOWN")):
        if col not in out: out[col]=default
        quote_col=f"{col}_quote"
        if quote_col in out:
            file_val=out[col].fillna("").astype(str).str.strip()
            quote_val=out[quote_col].fillna("").astype(str).str.strip()
            if col == "Type":
                # QuoteType wins; otherwise known listings/reference resolve stale imported ETF flags.
                chosen=quote_val.mask(quote_val.eq(""),file_val)
                for i in out.index[quote_val.eq("")]:
                    t=_normalize_ticker(out.at[i,"Ticker"])
                    if t in set(map(_normalize_ticker,ETF_MAP)):
                        chosen.at[i]="ETF"
                    elif t in STOCK_MAP or _ticker_zone(t)=="Europe" or "." not in t:
                        chosen.at[i]="EQUITY"
                out[col]=chosen.replace("",default).fillna(default)
            else:
                out[col]=file_val.mask(file_val.eq(""),quote_val).replace("",default).fillna(default)
        else: out[col]=out[col].fillna("").replace("",default)
    out["Devise"] = out["Devise"].astype(str).str.strip().replace("", "EUR").fillna("EUR")
    for col,key,default in (("Nom","name",""),("Pays","country","Non renseigné")):
        quote_col=f"{col}_quote"
        quote_vals=out[quote_col] if quote_col in out else pd.Series("",index=out.index)
        mapped=out.Ticker.map(lambda t:_map_entry(t).get(key,""))
        file_vals=out[col] if col in out.columns else pd.Series("",index=out.index)
        combined=file_vals.fillna("").astype(str).str.strip()
        combined=combined.mask(combined.eq(""),quote_vals.fillna("").astype(str).str.strip())
        combined=combined.mask(combined.str.casefold().isin({"", "non renseigné", "non renseigne", "unknown", "nan", "none"}),quote_vals.fillna("").astype(str).str.strip())
        combined=combined.mask(combined.str.casefold().isin({"", "non renseigné", "non renseigne", "unknown", "nan", "none"}),mapped.fillna("").astype(str).str.strip())
        out[col]=combined.replace("",pd.NA).fillna(default)
    # Explicit priority: user-entered portfolio facts > Yahoo > editable workbook override > local fallback.
    for idx,row in out.iterrows():
        ticker=_normalize_ticker(row.get("Ticker",""))
        portfolio_value=_usable_sector(portfolio_sector.loc[idx]) if idx in portfolio_sector.index else ""
        quote_value=_usable_sector(row.get("Secteur_quote", ""))
        manual=(sector_overrides or {}).get(ticker,{})
        manual_value=_usable_sector(manual.get("Secteur", ""))
        local_value=_usable_sector(_map_entry(ticker).get("sector", ""))
        out.at[idx,"Secteur"] = portfolio_value or quote_value or manual_value or local_value or "Non classé"
        if manual.get("Pays") and not str(portfolio_country.loc[idx]).strip(): out.at[idx,"Pays"]=manual["Pays"]
    for idx,t in out["Ticker"].items():
        if _normalize_ticker(t)=="0P00008W4T.F": out.at[idx,"Type"]="Fonds d’épargne salariale"
    def _economic_currency_for_row(r):
        raw_override=r.get("Devise_eco", "")
        override="" if pd.isna(raw_override) else str(raw_override).strip()
        if override: return _economic_currency(override)
        if is_cash_ticker(r.Ticker): return str(r.get("Devise", "EUR") or "EUR").upper()
        raw_country=r.get("Pays", "")
        country="" if pd.isna(raw_country) else str(raw_country).strip()
        if not country or country.casefold() in {"non renseigné", "non renseigne", "unknown", "nan", "none", "monde", "europe", "émergents", "emergents"}:
            country=_map_entry(r.Ticker).get("country", country)
        return _economic_currency(country)
    out["Devise éco"]=out.apply(_economic_currency_for_row,axis=1)
    out["Indice"]=out.apply(lambda r: ("" if pd.isna(r.get("Indice")) else str(r.get("Indice")).strip()) or _map_entry(r.Ticker).get("index") or "Actions individuelles",axis=1)
    out["Levier"]=out.apply(lambda r: pd.to_numeric(r.get("Levier"),errors="coerce") if str(r.get("Levier","")).strip() else _map_entry(r.Ticker).get("leverage",1.0),axis=1).astype(float)
    out["Levier"]=out["Levier"].where(out["Levier"].gt(0),1.0)
    # Cash line quantity is its face value in Devise (EUR by default), not a security price.
    cash_currency=out.get("Devise",pd.Series("EUR",index=out.index)).astype(str).str.upper().replace("", "EUR")
    out.loc[cash_mask,"Devise"]=cash_currency.loc[cash_mask]
    out.loc[cash_mask,"Prix"]=1.0
    eur_cash=cash_mask & out["Devise"].astype(str).str.upper().eq("EUR")
    out.loc[eur_cash,"FX vers EUR"]=out.loc[eur_cash,"FX vers EUR"].fillna(1.0)
    out.loc[cash_mask,"Type"]="CASH"
    out.loc[cash_mask,"Nom"]="Liquidités"
    out.loc[cash_mask,"Secteur"]="Liquidités"
    out.loc[cash_mask,"Pays"]="Liquidités"
    out.loc[cash_mask,"Devise éco"]=out.loc[cash_mask,"Devise"].astype(str).str.upper()
    out.loc[cash_mask,"Indice"]="Liquidités"
    out.loc[cash_mask,"Levier"]=0.0
    out["Valeur EUR"]=(out.Quantite*out.Prix*out["FX vers EUR"]).where(out.Erreur.fillna("").eq(""),0).fillna(0)
    cash_value=out.loc[cash_mask,"Quantite"]*out.loc[cash_mask,"FX vers EUR"]
    cash_value=cash_value.where(out.loc[cash_mask,"Erreur"].fillna("").eq(""),0).fillna(0)
    out.loc[cash_mask,"Valeur EUR"]=cash_value
    out["Exposition économique EUR"]=out["Valeur EUR"]*out["Levier"]
    geo=out.Pays.map(COUNTRY_MAP)
    out.loc[cash_mask,"Zone"]="Liquidités"
    out["Secteur"] = out["Secteur"].map(_sector_fr)
    out["Pays affiché"]=[g[0] if isinstance(g,tuple) else (p or "Non renseigné") for g,p in zip(geo,out.Pays)]
    out["Zone"]=[("Liquidités" if cash_mask.iloc[i] else _zone_for(out.iloc[i].Pays, out.iloc[i].Ticker, out.iloc[i].Indice)) for i in range(len(out))]
    out["ISO-3"]=[g[2] if isinstance(g,tuple) else "" for g in geo]
    total=out["Valeur EUR"].sum(); econ=out["Exposition économique EUR"].sum()
    out["Poids"]=out["Valeur EUR"]/total if total else 0
    out["Poids ajusté levier"]=out["Exposition économique EUR"]/econ if econ else 0
    return out


def _currency_fx_ticker(currency: str) -> str | None:
    currency=str(currency or "EUR").upper()
    if currency=="EUR": return None
    direct={"USD":"USDEUR=X","GBP":"GBPEUR=X","CHF":"CHFEUR=X","JPY":"JPYEUR=X","CAD":"CADEUR=X","AUD":"AUDEUR=X","CNY":"CNYEUR=X","HKD":"HKDEUR=X","SEK":"SEKEUR=X","NOK":"NOKEUR=X","DKK":"DKKEUR=X"}
    return direct.get(currency,f"{currency}EUR=X")


def _forward_fill_union(series_by_name):
    """Align on union calendar, carry only after first observation, remove leading gaps."""
    if not series_by_name: return pd.DataFrame()
    frame=pd.concat(series_by_name,axis=1).sort_index()
    frame=frame[~frame.index.duplicated(keep="last")]
    return frame.ffill().dropna(how="all")


def _fetch_history(portfolio, demo=False):
    if "Ticker" not in portfolio.columns:
        empty=pd.DataFrame(); empty.attrs["history_info"]={"missing":[],"start":None,"limiter":None,"available_starts":{}}
        return empty
    portfolio=portfolio[~portfolio.Ticker.map(is_cash_ticker)].copy()
    if portfolio.empty:
        empty=pd.DataFrame(); empty.attrs["history_info"]={"missing":[],"start":None,"limiter":None,"available_starts":{}}
        return empty
    if demo:
        dates=pd.bdate_range(end=pd.Timestamp.today().normalize(),periods=252); result={}
        for i,row in portfolio.reset_index(drop=True).iterrows():
            ticker=row.Ticker; base=_demo_quotes([ticker]).iloc[0]
            trend=pd.Series(range(len(dates)),dtype=float).to_numpy()
            noise=[math.sin((j+i*17)/11)*.025+math.cos((j+i*7)/29)*.018 for j in range(len(dates))]
            result[ticker]=float(base.Prix)*(1+.00025*trend)*(1+pd.Series(noise).to_numpy())*float(base["FX vers EUR"])*float(row.Quantite)
        out=pd.DataFrame(result,index=dates)
        out.attrs["history_info"]={"missing":[],"start":dates[0],"limiter":None,"available_starts":{t:dates[0] for t in result}}
        return out
    import yfinance as yf
    holdings=portfolio.groupby("Ticker")["Quantite"].sum(); tickers=list(holdings.index)
    price_series={}; currency_by_ticker={}; missing=[]
    for t in tickers:
        try:
            meta=_get_yahoo_meta(yf,t); info=meta.get("info",{}); fast=meta.get("fast",{})
            currency=str(info.get("currency") or fast.get("currency") or _map_entry(t).get("quote_currency") or _map_entry(t).get("currency") or (STOCK_MAP.get(t,(None,None,None,"EUR"))[3])).upper()
            currency_by_ticker[t]=currency
            h=yf.Ticker(t).history(period="1y",interval="1d",auto_adjust=True)
            if h.empty:
                missing.append(t); continue
            series=pd.to_numeric(h.Close,errors="coerce").dropna(); series.index=pd.to_datetime(series.index).tz_localize(None)
            if series.empty: missing.append(t)
            else: price_series[t]=series
        except Exception:
            missing.append(t)
    if not price_series:
        empty=pd.DataFrame(); empty.attrs["history_info"]={"missing":sorted(set(missing)),"start":None,"limiter":None,"available_starts":{}}; return empty
    fx_series={}
    for cur in set(currency_by_ticker[t] for t in price_series):
        ft=_currency_fx_ticker(cur)
        if not ft: continue
        try:
            h=yf.Ticker(ft).history(period="1y",interval="1d")
            if not h.empty:
                series=pd.to_numeric(h.Close,errors="coerce").dropna(); series.index=pd.to_datetime(series.index).tz_localize(None)
                if not series.empty: fx_series[cur]=series
        except Exception: pass
    # Align asset and FX observations on the union calendar, forward-fill only after first actual fact.
    union_index=sorted(set().union(*(set(x.index) for x in price_series.values()), *(set(x.index) for x in fx_series.values())))
    index=pd.DatetimeIndex(union_index)
    value_series={}; starts={}; fx_missing=[]
    for ticker,series in price_series.items():
        price=series.reindex(index).ffill()
        currency=currency_by_ticker.get(ticker,"EUR")
        if currency!="EUR":
            fx=fx_series.get(currency)
            if fx is None:
                fx_missing.append(ticker); continue
            price=price*fx.reindex(index).ffill()
        price=price*float(holdings[ticker])
        starts[ticker]=price.first_valid_index()
        value_series[ticker]=price
    if not value_series:
        empty=pd.DataFrame(); empty.attrs["history_info"]={"missing":sorted(set(missing+fx_missing)),"start":None,"limiter":None,"available_starts":{}}; return empty
    all_values=pd.DataFrame(value_series,index=index)
    # Start only where every included holding has a price and (when needed) FX rate.
    common=all_values.dropna(how="any")
    if common.empty:
        empty=pd.DataFrame(); empty.attrs["history_info"]={"missing":sorted(set(missing+fx_missing)),"start":None,"limiter":None,"available_starts":starts}; return empty
    start_date=common.index[0]
    start_by_ticker={t:starts[t] for t in starts if t in value_series}
    limiter=max(start_by_ticker,key=lambda t:start_by_ticker[t]) if start_by_ticker else None
    out=common.loc[start_date:].copy()
    out.attrs["history_info"]={"missing":sorted(set(missing+fx_missing)),"start":start_date,"limiter":limiter,"available_starts":start_by_ticker}
    return out


def calculate_weights(data: pd.DataFrame) -> dict:
    if data.empty or "Valeur EUR" not in data: return {"total":0.0,"economic_total":0.0,"lines":0,"top5":0.0,"hhi":0.0,"effective_lines":0.0,"cash":0.0,"invested":0.0}
    values=pd.to_numeric(data["Valeur EUR"],errors="coerce").fillna(0).clip(lower=0)
    total=float(values.sum())
    cash_mask=data.Ticker.map(is_cash_ticker) if "Ticker" in data else pd.Series(False,index=data.index)
    cash=float(values[cash_mask].sum()); invested=float(values[~cash_mask].sum())
    securities=data.loc[~cash_mask].assign(_value=values[~cash_mask]).groupby("Ticker",dropna=False)['_value'].sum()
    econ=float(pd.to_numeric(data.get("Exposition économique EUR",values),errors="coerce").fillna(0).sum())
    weights=securities/invested if invested else securities*0; hhi=float((weights**2).sum())
    return {"total":total,"economic_total":econ,"lines":int(securities.size),"top5":float(weights.nlargest(5).sum()),"hhi":hhi,"effective_lines":1/hhi if hhi else 0.0,"cash":cash,"invested":invested}


def main():
    import streamlit as st
    import plotly.express as px
    import plotly.graph_objects as go
    st.set_page_config(page_title="Atlas — portefeuille", page_icon="◈", layout="wide", initial_sidebar_state="expanded")
    with st.sidebar:
        dark_theme = st.toggle("Thème sombre", value=True, key="dark_theme")
        st.markdown("## ◈ Atlas"); st.caption("TABLEAU DE BORD PATRIMONIAL")
        upload=st.file_uploader("Importer un portefeuille",type=["xlsx","csv"]); st.caption("Colonnes requises : Ticker · Quantite · Enveloppe")
        etf_upload=st.file_uploader("Référentiel ETF (Excel)",type=["xlsx"],key="etf_reference")
        demo=st.toggle("Mode démo (sans réseau)",value=False,key="demo_mode",help="Cours fictifs et série synthétique, uniquement pour démonstration.")
        top_n=st.slider("Nombre de catégories affichées par graphique",min_value=5,max_value=100,value=40,step=1,key="top_n")
        correlation_n=st.slider("Positions dans la matrice de corrélation",min_value=5,max_value=30,value=15,step=1,key="correlation_n")
        country_top_n=st.slider("Pays affichés (hors zones agrégées)",min_value=5,max_value=40,value=15,step=1,key="country_top_n")
        decompose_etfs=st.toggle("Secteurs : décomposer les ETF",value=True,key="decompose_etfs",help="Ventilation indicative par secteur sous-jacent, à vérifier sur les fiches émetteur.")
        st.divider()
    if dark_theme:
        theme = {"bg":"#101916", "panel":"#19231f", "ink":"#eef3ec", "muted":"#a5b2a8", "line":"#34443a", "grid":"#34443a", "accent":"#d7f277", "sidebar":"#101916", "sidebar_text":"#edf2e9", "alert":"#342b18", "alertline":"#806b37", "alertink":"#f4dfa1"}
        plot_template="plotly_dark"
        env_colors=ENVELOPE_COLORS
        sector_scale=["#456a54", "#d7f277"]
    else:
        theme = {"bg":"#f4f5ef", "panel":"#ffffff", "ink":"#152824", "muted":"#65736d", "line":"#dfe5dc", "grid":"#dfe5dc", "accent":"#173c32", "sidebar":"#e7ece5", "sidebar_text":"#172923", "alert":"#fff4d8", "alertline":"#efcf7b", "alertink":"#624c1e"}
        plot_template="plotly_white"
        env_colors=ENVELOPE_COLORS
        sector_scale=["#c9d8b5", "#173c32"]
    ENVELOPE_COLORS_ACTIVE=env_colors
    css=f"""<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
    :root{{--ink:{theme['ink']};--muted:{theme['muted']};--paper:{theme['bg']};--line:{theme['line']};--panel:{theme['panel']};--accent:{theme['accent']}}}
    .stApp{{background:var(--paper);color:var(--ink);font-family:'Manrope',sans-serif}}#MainMenu,footer{{visibility:hidden}}.stDeployButton{{display:none}}
    [data-testid="stSidebar"]{{background:{theme['sidebar']};color:{theme['sidebar_text']}}} [data-testid="stSidebar"] *{{color:{theme['sidebar_text']}}}
    .hero{{padding:1.1rem 0 .55rem;border-bottom:1px solid var(--line);margin-bottom:1.1rem}}.eyebrow{{font:500 .72rem 'DM Mono',monospace;letter-spacing:.18em;text-transform:uppercase;color:var(--muted)}}
    .hero h1{{font-size:2.6rem;letter-spacing:-.07em;line-height:1.05;margin:.25rem 0;color:var(--ink)}}.hero p{{color:var(--muted);margin:.35rem 0 0}}
    .metric{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 18px;min-height:100px}}.metric-label{{font:500 .7rem 'DM Mono',monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}}.metric-value{{font-size:clamp(1rem,1.3vw,1.65rem);font-weight:800;letter-spacing:-.035em;margin-top:7px;color:var(--ink);overflow-wrap:anywhere}}
    .section-head{{font-size:1.15rem;font-weight:800;letter-spacing:-.04em;margin:1.2rem 0 .1rem}}.section-note{{font-size:.82rem;color:var(--muted);margin-bottom:.45rem}}.alert-box{{padding:11px 14px;border-radius:10px;background:{theme['alert']};border:1px solid {theme['alertline']};color:{theme['alertink']};margin:.35rem 0}}
    .stTabs [data-baseweb="tab-list"]{{gap:1rem;border-bottom:1px solid var(--line)}}.stTabs [data-baseweb="tab"]{{font-weight:700;color:var(--muted)}}.stTabs [aria-selected="true"]{{color:var(--accent)}}
    [data-testid="stDataFrame"], [data-testid="stTable"]{{color:var(--ink)}} [data-testid="stCaptionContainer"]{{color:var(--muted)}}
    </style>"""
    st.markdown(css,unsafe_allow_html=True)
    import plotly.io as pio
    pio.templates["atlas"] = pio.templates[plot_template]
    pio.templates["atlas"].layout.font = dict(family="Manrope, sans-serif", size=11, color=theme["ink"])
    pio.templates["atlas"].layout.paper_bgcolor = theme["bg"]
    pio.templates["atlas"].layout.plot_bgcolor = theme["bg"]
    pio.templates["atlas"].layout.xaxis.gridcolor = theme["grid"]
    pio.templates["atlas"].layout.yaxis.gridcolor = theme["grid"]
    pio.templates["atlas"].layout.xaxis.zerolinecolor = theme["grid"]
    pio.templates["atlas"].layout.yaxis.zerolinecolor = theme["grid"]
    pio.templates.default = "atlas"
    st.markdown("<div class='hero'><div class='eyebrow'>Atlas / Allocation & exposition</div><h1>Votre portefeuille,<br>à vue d’ensemble.</h1><p>Valeur de marché en euros · sans prix de revient ni performance d’achat</p></div>",unsafe_allow_html=True)
    try:
        if upload: portfolio=read_portfolio(upload)
        else: portfolio=read_portfolio(Path(__file__).resolve().with_name("portefeuille_modele.xlsx")); st.info("Exemple chargé. Importez votre fichier depuis la barre latérale.")
    except Exception as exc: st.error(f"Impossible de lire le portefeuille : {exc}"); st.stop()
    etf_reference=etf_upload if etf_upload is not None else Path(__file__).resolve().parent / "referentiel_etf.xlsx"
    etf_sheets={}; etf_meta=pd.DataFrame(); etf_ref_date=None
    try:
        etf_sheets=pd.read_excel(etf_reference,sheet_name=None)
        etf_meta=next((v for k,v in etf_sheets.items() if k.casefold()=="etf"),pd.DataFrame())
        etf_dates=pd.to_datetime(etf_meta.get("Date_maj",pd.Series(dtype=object)),errors="coerce").dropna()
        etf_ref_date=etf_dates.max().date() if not etf_dates.empty else None
        for _, meta in etf_meta.iterrows():
            ticker=str(meta.get("Ticker","")).strip().upper()
            if ticker:
                entry=ETF_MAP.setdefault(ticker,{})
                for col,key in (("Nom","name"),("Indice","index"),("Devise_cotation","quote_currency"),("Levier","leverage")):
                    val=meta.get(col)
                    if pd.notna(val) and str(val).strip(): entry[key]=float(val) if key=="leverage" else str(val).strip()
                if ticker not in TICKER_INDEX and entry.get("index"): TICKER_INDEX[ticker]=entry["index"]
    except Exception:
        etf_sheets={}; etf_ref_date=None
    sector_action_overrides=_sector_action_overrides(etf_sheets)
    @st.cache_data(ttl=900,show_spinner=False)
    def cached_quotes(ts,demo_mode): return _fetch_quotes(list(ts),demo_mode)
    @st.cache_data(ttl=3600,show_spinner=False)
    def cached_history(rows,demo_mode): return _fetch_history(pd.DataFrame(rows),demo_mode)
    tickers=tuple(sorted(t for t in portfolio.Ticker.unique() if not is_cash_ticker(t)))
    with st.spinner("Récupération des cours et métadonnées…"): quotes=cached_quotes(tickers,demo) if tickers else pd.DataFrame(columns=["Ticker","Prix","Devise","FX vers EUR","Nom","Secteur","Pays","Type","Erreur"])
    cash_quotes=_cash_fx_quotes(portfolio,demo)
    if not cash_quotes.empty: quotes=pd.concat([quotes,cash_quotes],ignore_index=True)
    positions=aggregate_positions(portfolio,quotes,sector_action_overrides)
    with st.sidebar:
        envs=sorted(positions.Enveloppe.unique().tolist()); selected=st.multiselect("Filtrer par enveloppe",envs,default=envs)
        st.caption(f"Dernière actualisation des cours : {date.today().strftime('%d/%m/%Y')} · cache 15 min")
    view=positions[positions.Enveloppe.isin(selected)].copy()
    if view.empty: st.warning("Sélectionnez au moins une enveloppe."); st.stop()
    bad=positions[positions.Erreur.fillna("").ne("")]
    if not bad.empty: st.warning("Cours indisponibles pour : "+", ".join(bad.Ticker.unique())+". Valeur affichée à 0 € pour ces lignes ; vérifiez le symbole ou Yahoo Finance.")
    if demo: st.info("Mode démo actif : prix et historiques fictifs, sans lien avec le marché.")
    stats=calculate_weights(view)
    weighted=view[~view.Ticker.map(is_cash_ticker)].groupby("Ticker")["Valeur EUR"].sum().sort_values(ascending=False)
    top5=float(weighted.head(5).sum()/stats["invested"]) if stats["invested"] else 0
    hhi=float(((weighted/stats["invested"])**2).sum()) if stats["invested"] else 0
    k1,k2,k3,k4,k5,k6=st.columns(6)
    cards=[(k1,"Valeur totale · EUR",format_eur(stats["total"])),(k2,"Liquidités",f"{format_eur(stats['cash'])} · {format_pct(stats['cash']/stats['total'] if stats['total'] else 0)}"),(k3,"Exposition ajustée du levier",format_eur(stats["economic_total"])),(k4,"Lignes détenues",str(stats["lines"])),(k5,"Top 5 · concentration",format_pct(top5)),(k6,"Nombre effectif · HHI",format_number(stats["effective_lines"],1))]
    for col,label,value in cards:
        tooltip=' title="Somme de la valeur de marché multipliée par le levier de chaque ligne ; elle peut dépasser la valeur totale du portefeuille."' if label=="Exposition ajustée du levier" else ""
        col.markdown(f"<div class='metric'><div class='metric-label'><span{tooltip}>{label} ⓘ</span></div><div class='metric-value'>{value}</div></div>",unsafe_allow_html=True)
    alerts=[]
    securities_view=view[~view.Ticker.map(is_cash_ticker)].copy()
    sec_weights=securities_view.groupby("Ticker")["Valeur EUR"].sum()/max(stats["invested"],1)
    for ticker,weight in sec_weights.items():
        if weight>.10: alerts.append(f"{ticker} représente {format_pct(weight)} des titres investis (repère 10 %).")
    sector_rows=sector_lookthrough(securities_view, decompose_etfs, portfolio.attrs.get("secteurs_etf"), etf_sheets)
    geo_rows=geography_lookthrough(securities_view, etf_sheets)
    sec_ref,geo_ref,_=_reference_etf_tables(etf_sheets)
    funds=_known_fund_tickers(etf_sheets)
    held_funds=sorted({_normalize_ticker(r.Ticker) for r in securities_view.itertuples(index=False)
                       if _normalize_ticker(r.Ticker) in funds or str(getattr(r,"Type","")).strip().upper() in {"ETF","MUTUALFUND","MUTUAL FUND","FUND"}})
    missing_ref=[t for t in held_funds if t not in sec_ref or t not in geo_ref]
    if missing_ref:
        st.warning("Référentiel incomplet pour ces ETF/fonds détenus (secteurs ou géographie absents) : " + ", ".join(missing_ref) + ". Leurs expositions manquantes utilisent les catégories de repli.")
    securities_view["Indice"]=[("EURO STOXX 50" if _normalize_ticker(t) in {"CSX5.AS","MSE.PA"} else i) for t,i in zip(securities_view["Ticker"],securities_view["Indice"])]
    view.loc[view["Ticker"].map(_normalize_ticker).isin({"CSX5.AS","MSE.PA"}),"Indice"]="EURO STOXX 50"
    index_exposure=securities_view[~securities_view["Indice"].isin(["Actions individuelles","Liquidités"])].copy()
    if not index_exposure.empty:
        index_exposure["Famille d’indice"]=index_exposure["Indice"].map(normalize_index_family)
        adjusted_total=float(pd.to_numeric(securities_view["Exposition économique EUR"],errors="coerce").fillna(0).sum())
        family_exposures=index_exposure.groupby("Famille d’indice")["Exposition économique EUR"].sum()/max(adjusted_total,1)
        alerts += [f"Indice {family} : {format_pct(weight)} de l’exposition ajustée du levier (repère 10 %)." for family,weight in family_exposures.items() if weight>.10]
    sectors=sector_rows.groupby("Secteur")["Valeur EUR"].sum()/max(stats["invested"],1)
    alerts += [f"Secteur {s} : {format_pct(p)} de l’allocation (repère 25 %)." for s,p in sectors.items() if p>.25 and s not in {"Non classé","Non renseigné","ETF – Diversifié","ETF / Diversifié"}]
    curr=securities_view.groupby("Devise")["Valeur EUR"].sum()/max(stats["invested"],1)
    alerts += [f"Exposition {c} : {format_pct(p)} de la valeur (devise de cotation)." for c,p in curr.items() if c!="EUR" and p>.30]
    if alerts:
        st.markdown("<div class='section-head'>Points d’attention</div>",unsafe_allow_html=True)
        for a in alerts: st.markdown(f"<div class='alert-box'>↗ &nbsp;{a}</div>",unsafe_allow_html=True)
    palette=["#173c32","#98b64a","#e1a947","#668b82","#9c7156","#b9c6b5","#4a5c80","#d6ddc6"] if not dark_theme else ["#d7f277","#69c7a2","#ffc46b","#6eb5df","#e38d9a","#c2a2ed","#9cc4a8","#e9dc8f"]
    tab1,tab2,tab3=st.tabs(["Répartition","Géographie & secteurs","Historique & risque"])
    with tab1:
        donut_specs=[("Enveloppe","Par enveloppe"),("Devise","Devise de cotation"),("Devise éco","Devise économique"),("Zone","Zone géographique")]
        donut_cols=st.columns(4)
        economic_currency_detail=pd.DataFrame()
        for col,(field,title) in zip(donut_cols,donut_specs):
            if field == "Devise éco":
                currency_rows=economic_currency_lookthrough(view,etf_sheets)
                economic_currency_detail=currency_rows.groupby(field,as_index=False)["Valeur EUR"].sum().sort_values("Valeur EUR",ascending=False,kind="stable")
                agg=economic_currency_detail.copy()
            elif field == "Zone":
                zone_rows=geography_lookthrough(view,etf_sheets)
                agg=zone_rows.groupby(field,as_index=False)["Valeur EUR"].sum()
            else:
                agg=view.groupby(field,as_index=False)["Valeur EUR"].sum()
            agg=agg[pd.to_numeric(agg["Valeur EUR"],errors="coerce").fillna(0)>=.5]
            if field == "Devise éco":
                agg=group_small_slices(agg,field,"Valeur EUR",threshold=.02,max_categories=6,other_label="Autres devises")
            elif field == "Zone" and len(agg)>7:
                agg=group_small_slices(agg,field,"Valeur EUR",threshold=.02,max_categories=7,other_label="Autres")
            agg=agg[pd.to_numeric(agg["Valeur EUR"],errors="coerce").fillna(0)>=.5]

            color_map = {v: ENVELOPE_COLORS_ACTIVE.get(v, ENVELOPE_COLORS_ACTIVE["Autre"]) for v in agg[field].astype(str).unique()} if field == "Enveloppe" else {}
            fig=px.pie(agg,names=field,values="Valeur EUR",hole=.66,color=field if field == "Enveloppe" else None,color_discrete_map=color_map,color_discrete_sequence=palette)
            fig.update_traces(textposition="inside",textinfo="percent",insidetextorientation="horizontal",textfont_size=10,hovertemplate="%{label}<br>%{value:,.0f} €<extra></extra>")
            fig.update_layout(title=title,height=315,separators=", ",showlegend=True,
                legend=dict(title_text="",orientation="h",x=.5,xanchor="center",y=-.08,yanchor="top",font=dict(size=9),tracegroupgap=1,itemwidth=60),
                margin=dict(t=38,b=30,l=4,r=4),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope")
            col.plotly_chart(fig,use_container_width=True)
        if not economic_currency_detail.empty:
            with st.expander("Détail des devises économiques (GBP, CHF, JPY, etc.)",expanded=False):
                currency_total=float(economic_currency_detail["Valeur EUR"].sum())
                detail_currency=economic_currency_detail.copy()
                detail_currency["Part"] = detail_currency["Valeur EUR"]/currency_total if currency_total else 0
                st.dataframe(detail_currency.style.format({"Valeur EUR":lambda x:format_eur(x,2),"Part":format_pct}),use_container_width=True,hide_index=True)
                st.caption(f"Total détaillé : {format_eur(currency_total,2)} · total portefeuille affiché : {format_eur(float(view['Valeur EUR'].sum()),2)}.")
        env_cash=view.assign(Type=view.Ticker.map(lambda t:"Liquidités" if is_cash_ticker(t) else "Investi")).groupby(["Enveloppe","Type"],as_index=False)["Valeur EUR"].sum()
        cash1,cash2=st.columns([1.2,1])
        cashfig=px.bar(env_cash,x="Enveloppe",y="Valeur EUR",color="Type",barmode="stack",color_discrete_map={"Investi":theme["accent"],"Liquidités":ENVELOPE_COLORS_ACTIVE["Liquidités"]})
        cashfig.update_layout(title="Investi vs liquidités par enveloppe",height=300,separators=", ",margin=dict(t=42,b=35,l=5,r=5),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",font_size=11,yaxis_title="Valeur (€)",xaxis_title="",legend=dict(title_text="",font=dict(size=10)))
        cash1.plotly_chart(cashfig,use_container_width=True)
        cash_table=env_cash.pivot(index="Enveloppe",columns="Type",values="Valeur EUR").fillna(0).reset_index()
        for colname in ("Investi","Liquidités"):
            if colname not in cash_table: cash_table[colname]=0.0
        cash_table["Total"]=cash_table["Investi"]+cash_table["Liquidités"]
        cash_table["Part liquidités"]=cash_table.apply(lambda r:r["Liquidités"]/r["Total"] if r["Total"] else 0,axis=1)
        cash2.dataframe(cash_table.style.format({**{c:lambda x:format_eur(x,2) for c in ("Investi","Liquidités","Total")},"Part liquidités":lambda x:format_pct(x)}),use_container_width=True,hide_index=True)

        def style_bar(fig, count, horizontal=False):
            height=min(900,max(300,100+count*(21 if horizontal else 24)))
            fig.update_layout(height=height,separators=", ",margin=dict(t=46,b=42,l=10,r=14),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",font_size=11,coloraxis_showscale=False)
            fig.update_xaxes(tickfont=dict(size=11),title_font=dict(size=12))
            fig.update_yaxes(tickfont=dict(size=12),title_font=dict(size=12))
            for trace in fig.data:
                if getattr(trace,"type","")=="bar":
                    trace.width=0.58
                    trace.textfont=dict(size=10)
                    trace.marker.line.width=0
            return fig
        c1,c2=st.columns([1.05,1])
        treemap_mode=st.selectbox("Niveaux du treemap",["Enveloppe → titre","Enveloppe → secteur"],key="treemap_mode")
        tree_field="Ticker" if treemap_mode.endswith("titre") else "Secteur"
        if tree_field == "Ticker":
            tree_label=view[tree_field].where(~view.Ticker.map(is_cash_ticker),"Liquidités")
            treemap=view.assign(_Tuile=tree_label).groupby(["Enveloppe","_Tuile"],as_index=False)["Valeur EUR"].sum()
        else:
            tree_rows=sector_rows.rename(columns={"Secteur":"_Tuile"}).copy()
            cash_rows=view[view.Ticker.map(is_cash_ticker)][["Enveloppe","Valeur EUR"]].copy().assign(_Tuile="Liquidités")
            tree_rows=pd.concat([tree_rows,cash_rows],ignore_index=True)
            treemap=tree_rows.groupby(["Enveloppe","_Tuile"],as_index=False)["Valeur EUR"].sum()
        denominator=float(treemap["Valeur EUR"].sum())
        nodes=_treemap_nodes(treemap,ENVELOPE_COLORS_ACTIVE)
        fig=go.Figure(go.Treemap(ids=nodes["ids"],labels=nodes["labels"],parents=nodes["parents"],values=nodes["values"],branchvalues="total",marker=dict(colors=nodes["colors"],line=dict(color=theme["bg"],width=2)),customdata=[[w] for w in nodes["weights"]],textinfo="label",textfont=dict(size=12,color=nodes["text_colors"]),tiling=dict(pad=1),hovertemplate="%{label}<br>Valeur : %{value:,.0f} €<br>Poids : %{customdata[0]:.1%}<extra></extra>"))
        fig.update_layout(title=treemap_mode,separators=", ",margin=dict(t=45,b=8,l=5,r=5),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False)
        by_ticker=view[~view.Ticker.map(is_cash_ticker)].groupby(["Ticker","Enveloppe"],as_index=False)["Valeur EUR"].sum()
        ticker_source=by_ticker.copy()
        by_ticker=top_n_categories(by_ticker,"Ticker","Valeur EUR",limit=top_n,secondary="Enveloppe")
        by_ticker,ticker_order=_label_other_count(by_ticker,"Ticker",ticker_source,"Ticker",top_n)
        fig.update_layout(height=min(900,max(300,100+len(ticker_order)*21)))
        c1.plotly_chart(fig,use_container_width=True)
        bar_colors={x:ENVELOPE_COLORS_ACTIVE.get(x, ENVELOPE_COLORS_ACTIVE["Autre"]) for x in by_ticker["Enveloppe"].unique()}
        fig=px.bar(by_ticker,x="Valeur EUR",y="Ticker",orientation="h",color="Enveloppe",color_discrete_map=bar_colors,barmode="stack",category_orders={"Ticker":ticker_order})
        fig.update_traces(marker_line_width=0,marker_line_color="rgba(0,0,0,0)",text=None)
        fig=style_bar(fig,len(ticker_order),True); fig.update_layout(title=f"Titres · Top {top_n} + Autres",xaxis_title="Valeur de marché (€)",yaxis_title="",yaxis=dict(categoryorder="array",categoryarray=ticker_order,autorange="reversed"),legend=dict(title_text="",font=dict(size=10))); c2.plotly_chart(fig,use_container_width=True)
        sect_totals=sector_rows.groupby("Secteur",as_index=False)["Valeur EUR"].sum()
        sect_totals=sect_totals[pd.to_numeric(sect_totals["Valeur EUR"],errors="coerce").fillna(0)>0].sort_values("Valeur EUR",ascending=False,kind="stable")
        sect_source=sector_rows.groupby(["Secteur","Ticker"],as_index=False)["Valeur EUR"].sum()
        sect=top_n_categories(sect_totals,"Secteur","Valeur EUR",limit=top_n)
        sect=sect[pd.to_numeric(sect["Valeur EUR"],errors="coerce").fillna(0)>=0.5].copy()
        sect,sect_order=_label_other_count(sect,"Secteur",sect_source,"Secteur",top_n,"catégorie")
        sect=sect.sort_values("Valeur EUR",ascending=False,kind="stable")
        sect_order=sect["Secteur"].astype(str).tolist()
        fig=px.bar(sect,x="Valeur EUR",y="Secteur",orientation="h",color="Valeur EUR",color_continuous_scale=sector_scale,category_orders={"Secteur":sect_order})
        fig=style_bar(fig,len(sect_order),True); fig.update_layout(title=f"Secteurs · Top {top_n} + Autres",showlegend=False,xaxis_title="Valeur (€)",yaxis_title="",yaxis=dict(categoryorder="array",categoryarray=sect_order,autorange="reversed")); st.plotly_chart(fig,use_container_width=True)
        sector_total=float(sect_totals["Valeur EUR"].sum())
        fallback_sector=sector_rows[sector_rows["Secteur"].isin(["Non décomposé","Non classé"])].groupby("Secteur").agg(**{"Valeur EUR":("Valeur EUR","sum"),"Tickers":("Ticker",lambda x:", ".join(sorted(set(map(str,x)))))}).reset_index()
        fallback_sector=fallback_sector[fallback_sector["Valeur EUR"]>=0.5]
        if not fallback_sector.empty:
            with st.expander("Détail des secteurs sans ventilation",expanded=False):
                for _, row in fallback_sector.iterrows(): st.write(f"**{row['Secteur']}** · {format_eur(row['Valeur EUR'],2)} · {row['Tickers']}")
        st.caption(f"Ventilation secteur : {format_eur(sector_total,2)} (investi hors liquidités : {format_eur(stats['invested'],2)}). Priorité : Repartition_secteurs par ligne, puis referentiel_etf.xlsx, puis Non décomposé. L’ancien onglet Secteurs_ETF est lu de façon compatible.")
        index_source=view[~view.Ticker.map(is_cash_ticker) & view["Indice"].ne("Actions individuelles") & view["Indice"].ne("Liquidités")].copy()
        index_source["Famille d’indice"]=index_source["Indice"].map(normalize_index_family)
        detail_indices=st.toggle("Afficher les libellés détaillés des indices",value=False,key="detail_indices")
        index_group="Indice" if detail_indices else "Famille d’indice"
        index=index_source.groupby(index_group,as_index=False).agg(**{"Exposition brute EUR":("Valeur EUR","sum"),"Exposition ajustée EUR":("Exposition économique EUR","sum")})
        if index.empty:
            st.info("Aucune exposition indicielle à comparer pour cette sélection.")
        else:
            index=index[(index["Exposition brute EUR"]>0)|(index["Exposition ajustée EUR"]>0)].copy()
            index_totals=index.groupby(index_group)["Exposition brute EUR"].sum().sort_values(ascending=False,kind="stable")
            index_totals=index_totals[index_totals>0]
            keep_indices=index_totals.head(top_n).index
            excluded=~index[index_group].isin(keep_indices)
            index.loc[excluded,index_group]="Autres"
            index=index.groupby(index_group,as_index=False).sum(numeric_only=True)
            index=index[(index["Exposition brute EUR"]>=0.5)|(index["Exposition ajustée EUR"]>=0.5)]
            if "Autres" in index[index_group].astype(str).tolist():
                count=max(0,len(index_totals)-len(keep_indices))
                noun="indice" if count==1 else "indices"
                index[index_group]=index[index_group].astype(str).replace({"Autres":f"Autres ({count} {noun})"})
            idf=index.melt(id_vars=index_group,var_name="Exposition",value_name="EUR")
            idf=idf[idf["EUR"]>=0.5]
            index_order=index.assign(_sort=index[["Exposition brute EUR","Exposition ajustée EUR"]].max(axis=1)).sort_values("_sort",ascending=False,kind="stable")[index_group].astype(str).tolist()
            fig=px.bar(idf,x="EUR",y=index_group,color="Exposition",orientation="h",barmode="group",color_discrete_sequence=["#9ab779",theme["accent"]],category_orders={index_group:index_order})
            fig=style_bar(fig,len(index_order),True); fig.update_layout(title=f"Indices · Top {top_n} + Autres · brut / levier",xaxis_title="Valeur (€)",yaxis_title="",yaxis=dict(categoryorder="array",categoryarray=index_order,autorange="reversed"),legend=dict(title_text="Exposition")); st.plotly_chart(fig,use_container_width=True)
        st.caption("Le graphique compare uniquement les indices de fonds ; actions individuelles et liquidités en sont exclues.")
    with tab2:
        if not etf_meta.empty and {"Ticker","Date_maj"}.issubset(etf_meta.columns):
            dated=etf_meta.copy()
            dated["Date des données"]=pd.to_datetime(dated["Date_maj"],errors="coerce")
            valid_dates=dated.dropna(subset=["Date des données"])
            if not valid_dates.empty:
                oldest=valid_dates["Date des données"].min()
                newest=valid_dates["Date des données"].max()
                newest_tickers=", ".join(valid_dates.loc[valid_dates["Date des données"].eq(newest),"Ticker"].astype(str))
                st.caption(f"Dates de composition du référentiel : plus ancienne {oldest:%d/%m/%Y} · plus récente {newest:%d/%m/%Y} ({newest_tickers}).")
                date_table=valid_dates[["Ticker","Date des données"]].copy()
                date_table["Âge (jours)"]=(pd.Timestamp(date.today())-date_table["Date des données"]).dt.days
                date_table["Statut"] = date_table.apply(lambda r:"Périmée (>120 j)" if r["Âge (jours)"]>120 else "Récente",axis=1)
                date_table=date_table.sort_values("Date des données",kind="stable")
                stale=date_table.loc[date_table["Statut"].eq("Périmée (>120 j)")]
                if not stale.empty:
                    st.warning("Données de composition de plus de 120 jours pour : " + ", ".join(f"{r.Ticker} ({r['Date des données']:%d/%m/%Y})" for _,r in stale.iterrows()))
                with st.expander("Dates de référence par fonds",expanded=False):
                    st.dataframe(date_table.style.format({"Date des données":lambda x:x.strftime("%d/%m/%Y"),"Âge (jours)":lambda x:f"{x} j"}),use_container_width=True,hide_index=True)
        else: st.warning("Date du référentiel ETF non renseignée ou fichier indisponible.")
        for sheet_name in ("Secteurs","Geographie"):
            wt=next((v for k,v in etf_sheets.items() if k.casefold()==sheet_name.casefold()),pd.DataFrame())
            if not wt.empty and {"Ticker","Poids %"}.issubset(wt.columns):
                totals=pd.to_numeric(wt["Poids %"],errors="coerce").groupby(wt["Ticker"].astype(str).str.upper()).sum()
                invalid=totals[(totals-100).abs()>1.0]
                if not invalid.empty: st.warning(f"Poids {sheet_name} non totalisés à ~100 % pour : {', '.join(invalid.index.tolist())}. Les valeurs sont normalisées par ticker.")
        geo=geo_rows.groupby(["Pays affiché","Zone"],as_index=False)["Valeur EUR"].sum(); a,b=st.columns([1.2,1])
        zone_totals=geo_rows.groupby("Zone",as_index=False)["Valeur EUR"].sum(); zone_totals=zone_totals[zone_totals["Valeur EUR"]>=0.5]
        zones=top_n_categories(zone_totals,"Zone","Valeur EUR",limit=top_n)
        zones,zone_order=_label_other_count(zones,"Zone",zone_totals,"Zone",top_n,"zone")
        fig=px.bar(zones,x="Valeur EUR",y="Zone",orientation="h",color="Valeur EUR",color_continuous_scale=sector_scale); fig=style_bar(fig,len(zones),True); fig.update_layout(title=f"Zones · Top {top_n} + Autres",yaxis=dict(categoryorder="array",categoryarray=zone_order,autorange="reversed")); a.plotly_chart(fig,use_container_width=True)
        aggregate_geo_labels={"zone euro","zone de l’euro","zone de l'euro","eurozone","euro area","marchés émergents","marches emergents","émergents","emergents","asie hors japon","europe hors zone euro","amérique du nord","amerique du nord","amérique du sud","amerique du sud","asie-pacifique","asie pacifique","monde","europe","asie","afrique","océanie","oceanie","autres","non renseigné","non classé","non classe","autre / non renseigné"}
        all_countries=geo_rows.groupby("Pays affiché",as_index=False)["Valeur EUR"].sum()
        country_mask=~all_countries["Pays affiché"].astype(str).str.strip().str.casefold().isin(aggregate_geo_labels)
        countries=all_countries[country_mask & (all_countries["Valeur EUR"]>=0.5)].sort_values("Valeur EUR",ascending=False,kind="stable")
        countries=top_n_categories(countries,"Pays affiché","Valeur EUR",limit=country_top_n)
        country_source=all_countries[country_mask].copy()
        countries,country_order=_label_other_count(countries,"Pays affiché",country_source,"Pays affiché",country_top_n)
        fig=px.bar(countries,x="Valeur EUR",y="Pays affiché",orientation="h",color="Valeur EUR",color_continuous_scale=sector_scale); fig=style_bar(fig,len(country_order),True); fig.update_layout(title=f"Pays · Top {country_top_n} + Autres",yaxis=dict(categoryorder="array",categoryarray=country_order,autorange="reversed")); b.plotly_chart(fig,use_container_width=True)
        aggregate_rows=all_countries[~country_mask].sort_values("Valeur EUR",ascending=False,kind="stable")
        if not aggregate_rows.empty:
            agg_text=" · ".join(f"{r['Pays affiché']} : {format_eur(r['Valeur EUR'],0)}" for _,r in aggregate_rows.iterrows())
            st.caption("Zones/régions agrégées exclues du classement des pays (présentes dans le sunburst) : " + agg_text)
        geo_s=geo_rows.merge(sector_rows,on=["Ticker","Enveloppe"],how="left",suffixes=("_geo","_sec"))
        # Combined country/sector exposure using independent look-through weights.
        holding_values=securities_view.groupby(["Ticker","Enveloppe"])["Valeur EUR"].sum()
        holding_key=pd.MultiIndex.from_frame(geo_s[["Ticker","Enveloppe"]])
        geo_s["Valeur EUR"]=geo_s["Valeur EUR_geo"] * geo_s["Valeur EUR_sec"] / holding_values.reindex(holding_key).to_numpy()
        geo_s=geo_s.groupby(["Zone","Pays affiché","Secteur"],as_index=False,dropna=False)["Valeur EUR"].sum()
        geo_s=geo_s[pd.to_numeric(geo_s["Valeur EUR"],errors="coerce").fillna(0)>0].copy()
        # Agrégation <1,5 % du total de chaque zone ; les totaux sont conservés.
        zone_totals=geo_s.groupby("Zone")["Valeur EUR"].sum()
        zone_country=geo_s.groupby(["Zone","Pays affiché"],as_index=False)["Valeur EUR"].sum()
        small_countries={(r["Zone"],r["Pays affiché"]) for _,r in zone_country.iterrows() if float(r["Valeur EUR"])/max(float(zone_totals.get(r["Zone"],0)),1e-12)<.015}
        geo_s["Pays affiché"]=["Autres pays" if (z,c) in small_countries else c for z,c in zip(geo_s["Zone"],geo_s["Pays affiché"])]
        zone_sector=geo_s.groupby(["Zone","Secteur"],as_index=False)["Valeur EUR"].sum()
        small_sectors={(r["Zone"],r["Secteur"]) for _,r in zone_sector.iterrows() if float(r["Valeur EUR"])/max(float(zone_totals.get(r["Zone"],0)),1e-12)<.015}
        geo_s["Secteur"]=["Autres secteurs" if (z,sec) in small_sectors else sec for z,sec in zip(geo_s["Zone"],geo_s["Secteur"])]
        geo_s=geo_s.groupby(["Zone","Pays affiché","Secteur"],as_index=False)["Valeur EUR"].sum()
        sunburst_colors={zone:palette[i%len(palette)] for i,zone in enumerate(sorted(geo_s["Zone"].astype(str).unique()))}
        fig=px.sunburst(geo_s,path=["Zone","Pays affiché","Secteur"],values="Valeur EUR",color="Zone",color_discrete_map=sunburst_colors); fig.update_layout(title="Géographie → secteur",height=780,separators=", ",margin=dict(t=50,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False); st.plotly_chart(fig,use_container_width=True)
        geo_total=float(geo_rows["Valeur EUR"].sum()); sector_total=float(sector_rows["Valeur EUR"].sum())
        st.caption(f"Totaux hors liquidités : géographie {format_eur(geo_total,2)} · secteurs {format_eur(sector_total,2)} · investi {format_eur(stats['invested'],2)}. Les répartitions manquantes restent non décomposées; poids normalisés par ticker.")
    with tab3:
        st.markdown("**Évolution de la valeur actuelle des quantités détenues** · reconstruction quotidienne sur un an ; ce n’est pas la performance d’achat et l’historique des quantités n’est pas modélisé.")
        filt=portfolio[portfolio.Enveloppe.isin(selected) & ~portfolio.Ticker.map(is_cash_ticker)]
        if filt.empty:
            hist=pd.DataFrame(); st.info("Aucun titre dans la sélection : l’historique n’est pas disponible.")
        else:
            try: hist=cached_history(tuple(filt.to_dict("records")),demo)
            except Exception as exc: hist=pd.DataFrame(); st.warning(f"Historique indisponible : {exc}")
        hist_info=hist.attrs.get("history_info",{}) if isinstance(hist,pd.DataFrame) else {}
        no_history=hist_info.get("missing",[])
        if no_history: st.warning("Historique indisponible — tickers exclus de la courbe : " + ", ".join(no_history) + ".")
        if not hist.empty:
            hist=hist.apply(pd.to_numeric,errors="coerce").dropna(how="all")
            if not hist.empty:
                start_date=hist_info.get("start",hist.index[0])
                limiter=hist_info.get("limiter")
                limiter_start=hist_info.get("available_starts",{}).get(limiter) if limiter else None
                caption=f"Début effectif : {pd.Timestamp(start_date):%d/%m/%Y}"
                requested_start=pd.Timestamp.today().normalize()-pd.DateOffset(years=1)
                if pd.Timestamp(start_date)>requested_start+pd.Timedelta(days=7):
                    if limiter: caption += f" · ticker limitant : {limiter} (premier cours/FX exploitable : {pd.Timestamp(limiter_start):%d/%m/%Y})"
                    caption += " · une cotation récente raccourcit la période commune"
                st.caption(caption)
                basket=hist.sum(axis=1,min_count=1)
                ymin=float(basket.min()); ymax=float(basket.max()); spread=max(ymax-ymin,abs(ymax)*.01,1.0)
                fig=go.Figure(go.Scatter(x=basket.index,y=basket.values,mode="lines",line=dict(color=theme["accent"],width=2.5),hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} €<extra></extra>"))
                fig.update_layout(title="Valeur quotidienne du panier actuel · EUR",separators=", ",margin=dict(t=45,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",yaxis_title="Valeur (€)",xaxis_title="")
                fig.update_yaxes(range=[ymin-spread*.05,ymax+spread*.05])
                st.plotly_chart(fig,use_container_width=True)
                st.caption("Axe vertical resserré autour des valeurs observées ; il ne part pas de zéro.")
                daily_returns=hist.pct_change(fill_method=None).replace([math.inf,-math.inf],float("nan"))
                weekly_returns=hist.resample("W-FRI").last().pct_change(fill_method=None).replace([math.inf,-math.inf],float("nan"))
                today=pd.Timestamp.today().normalize()
                days_since_friday=(today.weekday()-4)%7 or 7
                last_completed_friday=today-pd.Timedelta(days=days_since_friday)
                weekly_returns=weekly_returns.loc[weekly_returns.index<=last_completed_friday]
                returns=weekly_returns
                holding_weights=securities_view.groupby("Ticker")["Valeur EUR"].sum().sort_values(ascending=False,kind="stable")
                correlation_tickers=[t for t in holding_weights.index if t in returns.columns][:correlation_n]
                returns=returns.reindex(columns=correlation_tickers)
                vol=daily_returns.reindex(columns=correlation_tickers).std()*math.sqrt(252)*100
                vdf=pd.DataFrame({"Ticker":vol.index,"Volatilité annualisée":vol.values}).dropna().sort_values("Volatilité annualisée",ascending=False)
                c1,c2=st.columns([1,1.2]); c1.dataframe(vdf.style.format({"Volatilité annualisée":lambda x:format_number(x,1)+" %"},na_rep="—"),use_container_width=True,hide_index=True)
                if returns.shape[1]>1:
                    corr=returns.corr(min_periods=12)
                    fig=px.imshow(corr,zmin=-1,zmax=1,color_continuous_scale=[[0,"#c86a58"],[.5,"#f3f1e8"],[1,"#4a8670"]],text_auto=".2f",aspect="auto")
                    fig.update_layout(title=f"Corrélation des rendements hebdomadaires (W-FRI) · {len(correlation_tickers)} premières positions",height=max(420,min(900,300+len(correlation_tickers)*28)),separators=", ",margin=dict(t=55,b=100,l=90,r=10),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",font_size=11,xaxis_tickangle=-45)
                    c2.plotly_chart(fig,use_container_width=True)
                    portfolio_weights=holding_weights.reindex(corr.index).fillna(0)/max(float(holding_weights.sum()),1e-12)
                    weights=portfolio_weights/portfolio_weights.sum() if portfolio_weights.sum() else portfolio_weights
                    variance=float(weights.to_numpy()@corr.fillna(0).to_numpy()@weights.to_numpy()); effective_n=1/variance if variance>0 else float("nan")
                    pairs=[]
                    for i,t1 in enumerate(corr.columns):
                        for t2 in corr.columns[i+1:]:
                            r=float(corr.loc[t1,t2]); w1=float(portfolio_weights.get(t1,0)); w2=float(portfolio_weights.get(t2,0))
                            if r>=.90: pairs.append((t1,t2,r,w1,w2))
                    pairs.sort(key=lambda row:(-row[2],-(row[3]+row[4]),row[0],row[1]))
                    if pairs:
                        involved={t for pair in pairs for t in pair[:2]}
                        group_weight=float(portfolio_weights.reindex(list(involved)).fillna(0).sum())
                        st.warning(f"{len(involved)} titres forment des groupes très corrélés (≥ 0,90), {format_pct(group_weight)} du portefeuille (positions sélectionnées pour la matrice).")
                        with st.expander("Détail des paires fortement corrélées",expanded=False):
                            pair_table=pd.DataFrame([{"Paire":f"{t1} / {t2}","Corrélation":r,"Poids titre 1":w1,"Poids titre 2":w2} for t1,t2,r,w1,w2 in pairs])
                            st.dataframe(pair_table.style.format({"Corrélation":lambda x:format_number(x,2),"Poids titre 1":format_pct,"Poids titre 2":format_pct}),use_container_width=True,hide_index=True)
                    st.info(f"Diversification effective estimée à {format_number(effective_n,1)} positions équivalentes (corrélation et poids courants, indicateur simplifié ; informatif, non prédictif).")
                else: c2.info("La matrice de corrélation hebdomadaire nécessite au moins deux titres.")
            else: st.warning("Série de cours vide.")
        elif not filt.empty: st.warning("Historique indisponible. En mode réel, vérifiez la connexion et les tickers.")
    st.markdown("<div class='section-head'>Détail des positions</div><div class='section-note'>Valeur de marché courante en EUR ; aucun prix de revient ni plus-value.</div>",unsafe_allow_html=True)
    detail=view[["Ticker","Nom","Quantite","Enveloppe","Prix","Devise","Devise éco","FX vers EUR","Valeur EUR","Poids","Levier","Poids ajusté levier","Indice","Secteur","Pays affiché","Type"]].copy()
    st.dataframe(detail.style.format({"Quantite":lambda x:format_number(x,4),"Prix":lambda x:format_number(x,2),"FX vers EUR":lambda x:format_number(x,4),"Valeur EUR":lambda x:format_eur(x,2),"Poids":lambda x:format_pct(x),"Poids ajusté levier":lambda x:format_pct(x),"Levier":lambda x:format_number(x,1)+"x"},na_rep="—"),use_container_width=True,hide_index=True)
    st.download_button("⇩ Exporter le détail CSV",data=detail.to_csv(index=False).encode("utf-8-sig"),file_name="portefeuille_detail.csv",mime="text/csv")
    st.caption("Sources : Yahoo Finance via yfinance. Repères ETF intégrés modifiables par Indice, Levier et Devise_eco. Cours convertis en euros ; données potentiellement différées/incomplètes. Outil informatif, pas un conseil en investissement.")


if __name__ == "__main__": main()
