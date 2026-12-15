from __future__ import annotations

from datetime import date
from pathlib import Path
import math
import time
import warnings

import pandas as pd

REQUIRED_COLUMNS = ["Ticker", "Quantite", "Enveloppe"]
OPTIONAL_COLUMNS = ["Secteur", "Pays", "Indice", "Levier", "Devise_eco", "Nom"]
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
    "Unknown": ("Non renseigné", "Non renseigné", ""), "Non renseigné": ("Non renseigné", "Non renseigné", ""),
    "Europe": ("Europe", "Europe", ""), "Émergents": ("Émergents", "Émergents", ""), "Monde": ("Monde", "Monde", ""),
}
# Repères de fonds : ajustables par les colonnes optionnelles du fichier importé.
ETF_MAP = {
    "LQQ.PA": {"name":"Amundi Nasdaq-100 Daily (2x) Leveraged", "index":"Nasdaq-100", "country":"USA", "currency":"USD", "leverage":2.0, "sector":"Technologie (indice)"},
    "UST.PA": {"name":"Amundi Nasdaq-100 II", "index":"Nasdaq-100", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"Technologie (indice)"},
    "PE500.PA": {"name":"Amundi S&P 500", "index":"S&P 500", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"Actions US (indice)"},
    "ESE.PA": {"name":"BNP Paribas Easy S&P 500", "index":"S&P 500", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"Actions US (indice)"},
    "MGT.PA": {"name":"Amundi EURO STOXX 50", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"Actions Europe (indice)"},
    "ETZ.PA": {"name":"Amundi STOXX Europe 600", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"Actions Europe (indice)"},
    "LEM.PA": {"name":"Lyxor MSCI Emerging Markets", "index":"Émergents", "country":"Émergents", "currency":"USD", "leverage":1.0, "sector":"Actions émergentes (indice)"},
    "PAEEM.PA": {"name":"Amundi PAEEM MSCI Emerging Markets", "index":"Émergents", "country":"Émergents", "currency":"USD", "leverage":1.0, "sector":"Actions émergentes (indice)"},
    "CW8.PA": {"name":"Amundi MSCI World", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"Actions mondiales (indice)"},
    "EWLD.PA": {"name":"Amundi MSCI World (EWLD)", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"Actions mondiales (indice)"},
    "WPEA.PA": {"name":"iShares MSCI World Swap PEA", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"Actions mondiales (indice)"},
    "DCAM.PA": {"name":"Amundi MSCI World", "index":"Monde", "country":"Monde", "currency":"USD", "leverage":1.0, "sector":"Actions mondiales (indice)"},
    "CV9.PA": {"name":"ETF actions Europe (repère à confirmer)", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"Actions Europe (indice)"},
    "PUST.PA": {"name":"Amundi PUST Nasdaq-100", "index":"Nasdaq-100", "country":"USA", "currency":"USD", "leverage":1.0, "sector":"Technologie (indice)"},
    "CL2.PA": {"name":"Amundi Nasdaq-100 Daily (2x) Leveraged", "index":"Nasdaq-100", "country":"USA", "currency":"USD", "leverage":2.0, "sector":"Technologie (indice)"},
    "C50.PA": {"name":"Amundi EURO STOXX 50", "index":"Europe", "country":"Europe", "currency":"EUR", "leverage":1.0, "sector":"Actions Europe (indice)"},
}
STOCK_MAP = {
    "ASML.AS": ("ASML Holding", "Technologie", "Netherlands", "EUR"), "AIR.PA": ("Airbus SE", "Industrie", "France", "EUR"),
    "EN.PA": ("Bouygues SA", "Industrie", "France", "EUR"), "TSLA": ("Tesla, Inc.", "Automobile", "United States", "USD"),
    "UBER": ("Uber Technologies, Inc.", "Technologie", "United States", "USD"), "SPGI": ("S&P Global Inc.", "Finance", "United States", "USD"),
    "TOI.V": ("Topicus.com Inc.", "Technologie", "Canada", "CAD"), "PXT.TO": ("Parex Resources Inc.", "Énergie", "Canada", "CAD"),
    "AAPL": ("Apple Inc.", "Technologie", "United States", "USD"), "MSFT": ("Microsoft Corporation", "Technologie", "United States", "USD"),
    "NVDA": ("NVIDIA Corporation", "Technologie", "United States", "USD"), "MC.PA": ("LVMH", "Consommation", "France", "EUR"),
    "TTE.PA": ("TotalEnergies SE", "Énergie", "France", "EUR"), "SAP.DE": ("SAP SE", "Technologie", "Germany", "EUR"),
    "NESN.SW": ("Nestlé S.A.", "Consommation", "Switzerland", "CHF"),
}
_METADATA_CACHE: dict[str, dict] = {}


def format_number(value, decimals=0):
    if value is None or pd.isna(value): return "—"
    s=f"{float(value):,.{decimals}f}"
    return s.replace(",", "\u202f").replace(".", ",")


def format_eur(value, decimals=0): return f"{format_number(value, decimals)} €"
def format_pct(value, decimals=1): return f"{format_number(value*100, decimals)} %"


def read_portfolio(file_or_path) -> pd.DataFrame:
    if isinstance(file_or_path, pd.DataFrame): df=file_or_path.copy()
    elif hasattr(file_or_path,"name") and str(file_or_path.name).lower().endswith((".xlsx",".xls")): df=pd.read_excel(file_or_path)
    elif isinstance(file_or_path,(str,bytes)) and str(file_or_path).lower().endswith((".xlsx",".xls")): df=pd.read_excel(file_or_path)
    else: df=pd.read_csv(file_or_path,sep=None,engine="python")
    df.columns=[str(c).strip() for c in df.columns]
    missing=[c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing: raise ValueError("Colonnes obligatoires absentes : "+", ".join(missing))
    df=df.dropna(subset=["Ticker","Enveloppe"]).copy()
    df["Ticker"]=df["Ticker"].astype(str).str.strip().str.upper()
    df["Enveloppe"]=df["Enveloppe"].astype(str).str.strip()
    df["Quantite"]=pd.to_numeric(df["Quantite"],errors="coerce")
    df=df.dropna(subset=["Quantite"]); df=df[(df.Ticker!="")&(df.Quantite>0)].copy()
    for c in OPTIONAL_COLUMNS:
        if c not in df: df[c]=""
        df[c]=df[c].fillna("")
    if df.empty: raise ValueError("Aucune ligne exploitable : vérifiez les tickers et les quantités positives.")
    return df.groupby(["Ticker","Enveloppe"]+OPTIONAL_COLUMNS,dropna=False,as_index=False)["Quantite"].sum()


def _map_entry(ticker): return ETF_MAP.get(str(ticker).upper(),{})


def _country_display(country):
    g=COUNTRY_MAP.get(country)
    return g[0] if g else (country or "Non renseigné")


def _demo_quotes(tickers) -> pd.DataFrame:
    sample={"AIR.PA":(164.2,"EUR","Airbus SE","Industrie","France","EQUITY"),"MC.PA":(578.0,"EUR","LVMH","Consommation","France","EQUITY"),"TTE.PA":(61.4,"EUR","TotalEnergies","Énergie","France","EQUITY"),"CW8.PA":(525.0,"EUR","Amundi MSCI World","Actions mondiales (indice)","Monde","ETF"),"AAPL":(248.0,"USD","Apple Inc.","Technologie","United States","EQUITY"),"MSFT":(492.0,"USD","Microsoft Corporation","Technologie","United States","EQUITY"),"NVDA":(184.0,"USD","NVIDIA Corporation","Technologie","United States","EQUITY"),"ASML.AS":(718.0,"EUR","ASML Holding","Technologie","Netherlands","EQUITY"),"SAP.DE":(228.0,"EUR","SAP SE","Technologie","Germany","EQUITY"),"NESN.SW":(79.0,"CHF","Nestlé S.A.","Consommation","Switzerland","EQUITY")}
    rows=[]
    for t in tickers:
        mapping=_map_entry(t); fallback=STOCK_MAP.get(t)
        price,cur,name,sector,country,typ=sample.get(t,(100.0,mapping.get("currency","EUR"),mapping.get("name",fallback[0] if fallback else t),mapping.get("sector",fallback[1] if fallback else "Non classé"),mapping.get("country",fallback[2] if fallback else "Non renseigné"),"ETF" if mapping else ("EQUITY" if fallback else "UNKNOWN")))
        fx={"EUR":1.0,"USD":0.92,"CHF":1.05,"GBP":1.18,"CAD":0.68}.get(cur,1.0)
        rows.append({"Ticker":t,"Prix":price,"Devise":cur,"FX vers EUR":fx,"Nom":name,"Secteur":sector,"Pays":country,"Type":typ,"Erreur":""})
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
            if info or fast or qtype:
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
            currency=str(info.get("currency") or fast.get("currency") or m.get("currency") or (stock[3] if stock else "EUR")).upper()
            fx=_fx_spot(yf,currency)
            qtype=meta.get("quoteType","")
            is_fund=qtype in {"ETF","MUTUALFUND"} or (not qtype and bool(m))
            if is_fund:
                sector=m.get("sector","ETF – Diversifié"); country=m.get("country",info.get("country") or "Non renseigné")
            elif info:
                sector=info.get("sector") or (stock[1] if stock else "Non classé")
                country=info.get("country") or (stock[2] if stock else "Non renseigné")
            elif stock:
                sector,country=stock[1],stock[2]
            else: sector,country="Non classé","Non renseigné"
            name=(info.get("longName") or info.get("shortName") or m.get("name") or (stock[0] if stock else ticker))
            rows.append({"Ticker":ticker,"Prix":float(price),"Devise":currency,"FX vers EUR":float(fx),"Nom":name,"Secteur":sector,"Pays":country,"Type":"ETF" if is_fund else (qtype or ("EQUITY" if stock else "UNKNOWN")),"Erreur":""})
        except Exception as exc:
            fallback_sector=m.get("sector") or (stock[1] if stock else "Non classé")
            fallback_country=m.get("country") or (stock[2] if stock else "Non renseigné")
            fallback_name=m.get("name") or (stock[0] if stock else ticker)
            rows.append({"Ticker":ticker,"Prix":None,"Devise":m.get("currency",stock[3] if stock else "—"),"FX vers EUR":None,"Nom":fallback_name,"Secteur":fallback_sector,"Pays":fallback_country,"Type":"ETF" if m else ("EQUITY" if stock else "UNKNOWN"),"Erreur":str(exc)[:180]})
    return pd.DataFrame(rows)


def aggregate_positions(portfolio: pd.DataFrame, quotes: pd.DataFrame) -> pd.DataFrame:
    out=portfolio.merge(quotes,on="Ticker",how="left",suffixes=("","_quote"))
    for c,d in (("Prix",float("nan")),("FX vers EUR",float("nan"))): out[c]=pd.to_numeric(out.get(c,d),errors="coerce")
    for col,default in (("Devise","EUR"),("Type","UNKNOWN")):
        if col not in out: out[col]=default
        out[col]=out[col].fillna("").replace("",default)
    for col,key,default in (("Nom","name",""),("Secteur","sector","Non classé"),("Pays","country","Non renseigné")):
        quote_col=f"{col}_quote"
        quote_vals=out[quote_col] if quote_col in out else pd.Series("",index=out.index)
        mapped=out.Ticker.map(lambda t:_map_entry(t).get(key,""))
        file_vals=out[col] if col in portfolio.columns else pd.Series("",index=out.index)
        combined=file_vals.fillna("").astype(str).str.strip()
        combined=combined.mask(combined.eq(""),quote_vals.fillna("").astype(str).str.strip())
        combined=combined.mask(combined.eq(""),mapped.fillna("").astype(str).str.strip())
        out[col]=combined.replace("",pd.NA).fillna(default)
    out["Devise éco"]=out.apply(lambda r: str((r.get("Devise_eco") or "").strip() or _map_entry(r.Ticker).get("currency") or r.Devise or "EUR").upper(),axis=1)
    out["Indice"]=out.apply(lambda r: str((r.get("Indice") or "").strip() or _map_entry(r.Ticker).get("index") or "Actions individuelles"),axis=1)
    out["Levier"]=out.apply(lambda r: pd.to_numeric(r.get("Levier"),errors="coerce") if str(r.get("Levier","")).strip() else _map_entry(r.Ticker).get("leverage",1.0),axis=1).astype(float)
    out["Levier"]=out["Levier"].where(out["Levier"].gt(0),1.0)
    out["Valeur EUR"]=(out.Quantite*out.Prix*out["FX vers EUR"]).where(out.Erreur.fillna("").eq(""),0).fillna(0)
    out["Exposition économique EUR"]=out["Valeur EUR"]*out["Levier"]
    geo=out.Pays.map(COUNTRY_MAP)
    out["Pays affiché"]=[g[0] if isinstance(g,tuple) else p for g,p in zip(geo,out.Pays)]
    out["Zone"]=[g[1] if isinstance(g,tuple) else "Autre / non renseigné" for g in geo]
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
    if demo:
        dates=pd.bdate_range(end=pd.Timestamp.today().normalize(),periods=252); result={}
        for i,row in portfolio.reset_index(drop=True).iterrows():
            ticker=row.Ticker; base=_demo_quotes([ticker]).iloc[0]
            trend=pd.Series(range(len(dates)),dtype=float).to_numpy()
            noise=[math.sin((j+i*17)/11)*.025+math.cos((j+i*7)/29)*.018 for j in range(len(dates))]
            result[ticker]=float(base.Prix)*(1+.00025*trend)*(1+pd.Series(noise).to_numpy())*float(base["FX vers EUR"])*float(row.Quantite)
        return pd.DataFrame(result,index=dates)
    import yfinance as yf
    holdings=portfolio.groupby("Ticker")["Quantite"].sum(); tickers=list(holdings.index)
    price_series={}; currency_by_ticker={}
    for t in tickers:
        try:
            meta=_get_yahoo_meta(yf,t); info=meta.get("info",{}); fast=meta.get("fast",{})
            currency=str(info.get("currency") or fast.get("currency") or _map_entry(t).get("currency") or (STOCK_MAP.get(t,(None,None,None,"EUR"))[3])).upper()
            currency_by_ticker[t]=currency
            h=yf.Ticker(t).history(period="1y",interval="1d",auto_adjust=True)
            if not h.empty:
                s=pd.to_numeric(h.Close,errors="coerce").dropna(); s.index=pd.to_datetime(s.index).tz_localize(None); price_series[t]=s
        except Exception: continue
    prices=_forward_fill_union(price_series)
    if prices.empty: return prices
    fx_series={}
    for cur in set(currency_by_ticker.values()):
        ft=_currency_fx_ticker(cur)
        if not ft: continue
        try:
            h=yf.Ticker(ft).history(period="1y",interval="1d")
            if not h.empty:
                s=pd.to_numeric(h.Close,errors="coerce").dropna(); s.index=pd.to_datetime(s.index).tz_localize(None); fx_series[cur]=s
        except Exception: pass
    aligned_fx={}
    for cur,s in fx_series.items():
        aligned_fx[cur]=s.reindex(prices.index).ffill()
    values={}
    for t in prices:
        cur=currency_by_ticker.get(t,"EUR"); series=prices[t]
        if cur!="EUR":
            if cur not in aligned_fx: continue
            series=series*aligned_fx[cur]
        values[t]=series*float(holdings[t])
    # Union calendar forward-fill means holidays do not create zero dips; first valid observations are not backfilled.
    result=pd.DataFrame(values,index=prices.index).ffill()
    return result.dropna(how="all")


def calculate_weights(data: pd.DataFrame) -> dict:
    if data.empty or "Valeur EUR" not in data: return {"total":0.0,"economic_total":0.0,"lines":0,"top5":0.0,"hhi":0.0,"effective_lines":0.0}
    values=pd.to_numeric(data["Valeur EUR"],errors="coerce").fillna(0).clip(lower=0); total=float(values.sum())
    econ=float(pd.to_numeric(data.get("Exposition économique EUR",values),errors="coerce").fillna(0).sum())
    weights=values/total if total else values*0; hhi=float((weights**2).sum())
    return {"total":total,"economic_total":econ,"lines":int(len(data)),"top5":float(weights.nlargest(5).sum()),"hhi":hhi,"effective_lines":1/hhi if hhi else 0.0}


def main():
    import streamlit as st
    import plotly.express as px
    import plotly.graph_objects as go
    st.set_page_config(page_title="Atlas — portefeuille",page_icon="◈",layout="wide")
    st.markdown("""<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
    :root{--ink:#152824;--muted:#65736d;--paper:#f4f5ef;--mint:#d7f277;--line:#dfe5dc}
    .stApp{background:var(--paper);color:var(--ink);font-family:'Manrope',sans-serif}[data-testid="stSidebar"]{background:#172923;color:#edf2e9}[data-testid="stSidebar"] *{color:#edf2e9}
    .hero{padding:1.1rem 0 .55rem;border-bottom:1px solid var(--line);margin-bottom:1.1rem}.eyebrow{font:500 .72rem 'DM Mono',monospace;letter-spacing:.18em;text-transform:uppercase;color:#6b7d70}
    .hero h1{font-size:2.6rem;letter-spacing:-.07em;line-height:1.05;margin:.25rem 0;color:#152824}.hero p{color:#627169;margin:.35rem 0 0}
    .metric{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 18px;min-height:100px}.metric-label{font:500 .7rem 'DM Mono',monospace;letter-spacing:.08em;text-transform:uppercase;color:#697870}.metric-value{font-size:1.65rem;font-weight:800;letter-spacing:-.055em;margin-top:7px;color:#172923}
    .section-head{font-size:1.15rem;font-weight:800;letter-spacing:-.04em;margin:1.2rem 0 .1rem}.section-note{font-size:.82rem;color:#728078;margin-bottom:.45rem}.alert-box{padding:11px 14px;border-radius:10px;background:#fff4d8;border:1px solid #efcf7b;color:#624c1e;margin:.35rem 0}.stTabs [data-baseweb="tab-list"]{gap:1rem}.stTabs [data-baseweb="tab"]{font-weight:700}
    </style>""",unsafe_allow_html=True)
    st.markdown("<div class='hero'><div class='eyebrow'>Atlas / Allocation & exposition</div><h1>Votre portefeuille,<br>à vue d’ensemble.</h1><p>Valeur de marché en euros · sans prix de revient ni performance d’achat</p></div>",unsafe_allow_html=True)
    with st.sidebar:
        st.markdown("## ◈ Atlas"); st.caption("TABLEAU DE BORD PATRIMONIAL")
        upload=st.file_uploader("Importer un portefeuille",type=["xlsx","csv"]); st.caption("Colonnes requises : Ticker · Quantite · Enveloppe")
        demo=st.toggle("Mode démo (sans réseau)",value=False,help="Cours fictifs et série synthétique, uniquement pour démonstration."); st.divider()
    try:
        if upload: portfolio=read_portfolio(upload)
        else: portfolio=read_portfolio(Path(__file__).resolve().with_name("portefeuille_modele.xlsx")); st.info("Exemple chargé. Importez votre fichier depuis la barre latérale.")
    except Exception as exc: st.error(f"Impossible de lire le portefeuille : {exc}"); st.stop()
    @st.cache_data(ttl=900,show_spinner=False)
    def cached_quotes(ts,demo_mode): return _fetch_quotes(list(ts),demo_mode)
    @st.cache_data(ttl=3600,show_spinner=False)
    def cached_history(rows,demo_mode): return _fetch_history(pd.DataFrame(rows),demo_mode)
    tickers=tuple(sorted(portfolio.Ticker.unique()))
    with st.spinner("Récupération des cours et métadonnées…"): quotes=cached_quotes(tickers,demo)
    positions=aggregate_positions(portfolio,quotes)
    with st.sidebar:
        envs=sorted(positions.Enveloppe.unique().tolist()); selected=st.multiselect("Filtrer par enveloppe",envs,default=envs)
        st.caption(f"Dernière actualisation des cours : {date.today().strftime('%d/%m/%Y')} · cache 15 min")
    view=positions[positions.Enveloppe.isin(selected)].copy()
    if view.empty: st.warning("Sélectionnez au moins une enveloppe."); st.stop()
    bad=positions[positions.Erreur.fillna("").ne("")]
    if not bad.empty: st.warning("Cours indisponibles pour : "+", ".join(bad.Ticker.unique())+". Valeur affichée à 0 € pour ces lignes ; vérifiez le symbole ou Yahoo Finance.")
    if demo: st.info("Mode démo actif : prix et historiques fictifs, sans lien avec le marché.")
    stats=calculate_weights(view); weighted=view.groupby("Ticker")["Valeur EUR"].sum().sort_values(ascending=False)
    top5=float(weighted.head(5).sum()/stats["total"]) if stats["total"] else 0
    hhi=float(((weighted/stats["total"])**2).sum()) if stats["total"] else 0
    k1,k2,k3,k4,k5=st.columns(5)
    cards=[(k1,"Valeur totale · EUR",format_eur(stats["total"])),(k2,"Exposition économique",format_eur(stats["economic_total"])),(k3,"Lignes détenues",str(stats["lines"])),(k4,"Top 5 · concentration",format_pct(top5)),(k5,"Nombre effectif · HHI",format_number(1/hhi if hhi else 0,1))]
    for col,label,value in cards: col.markdown(f"<div class='metric'><div class='metric-label'>{label}</div><div class='metric-value'>{value}</div></div>",unsafe_allow_html=True)
    alerts=[]
    for r in view.itertuples():
        if r.Poids>.10: alerts.append(f"{r.Ticker} représente {format_pct(r.Poids)} du portefeuille filtré (repère 10 %).")
    sectors=view.groupby("Secteur")["Valeur EUR"].sum()/max(stats["total"],1)
    alerts += [f"Secteur {s} : {format_pct(p)} de l’allocation (repère 25 %)." for s,p in sectors.items() if p>.25 and s not in {"Non classé","Non renseigné","ETF – Diversifié","ETF / Diversifié"}]
    curr=view.groupby("Devise")["Valeur EUR"].sum()/max(stats["total"],1)
    alerts += [f"Exposition {c} : {format_pct(p)} de la valeur (devise de cotation)." for c,p in curr.items() if c!="EUR" and p>.30]
    if alerts:
        st.markdown("<div class='section-head'>Points d’attention</div>",unsafe_allow_html=True)
        for a in alerts: st.markdown(f"<div class='alert-box'>↗ &nbsp;{a}</div>",unsafe_allow_html=True)
    palette=["#173c32","#98b64a","#e1a947","#668b82","#9c7156","#b9c6b5","#4a5c80","#d6ddc6"]
    tab1,tab2,tab3=st.tabs(["Répartition","Géographie & secteurs","Historique & risque"])
    with tab1:
        c1,c2=st.columns(2)
        for col,field,title in [(c1,"Enveloppe","Par enveloppe"),(c2,"Devise","Devise de cotation"),(c1,"Devise éco","Exposition en devise économique")]:
            agg=view.groupby(field,as_index=False)["Valeur EUR"].sum(); fig=px.pie(agg,names=field,values="Valeur EUR",hole=.66,color_discrete_sequence=palette)
            fig.update_traces(textposition="outside",textinfo="label+percent",hovertemplate="%{label}<br>%{value:,.0f} €<extra></extra>")
            fig.update_layout(title=title,separators=", ",showlegend=False,margin=dict(t=48,b=10,l=10,r=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope")
            col.plotly_chart(fig,use_container_width=True)
        c1,c2=st.columns([1.05,1]); treemap=view.groupby(["Enveloppe","Secteur","Ticker","Nom"],as_index=False)["Valeur EUR"].sum()
        fig=px.treemap(treemap,path=["Enveloppe","Secteur","Ticker"],values="Valeur EUR",color="Valeur EUR",color_continuous_scale=["#d7e4c5","#8eaa68","#173c32"],hover_data={"Nom":True,"Valeur EUR":":,.0f"})
        fig.update_layout(title="Enveloppe → secteur → titre",separators=", ",margin=dict(t=45,b=8,l=5,r=5),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False); c1.plotly_chart(fig,use_container_width=True)
        by_ticker=view.groupby(["Ticker","Nom"],as_index=False)["Valeur EUR"].sum().sort_values("Valeur EUR")
        fig=px.bar(by_ticker,x="Valeur EUR",y="Ticker",orientation="h",text=by_ticker["Valeur EUR"].map(lambda x:format_eur(x)),color="Valeur EUR",color_continuous_scale=["#b7cf96","#173c32"],hover_data={"Nom":True})
        fig.update_layout(title="Poids de chaque titre · valeur EUR",separators=", ",margin=dict(t=45,b=8,l=5,r=15),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False,xaxis_title="Valeur de marché (€)",yaxis_title=""); c2.plotly_chart(fig,use_container_width=True)
        sect=view.groupby("Secteur",as_index=False)["Valeur EUR"].sum().sort_values("Valeur EUR",ascending=False)
        fig=px.bar(sect,x="Secteur",y="Valeur EUR",color="Valeur EUR",color_continuous_scale=["#c9d8b5","#173c32"]); fig.update_layout(title="Poids des secteurs",separators=", ",showlegend=False,margin=dict(t=45,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False,xaxis_title="",yaxis_title="Valeur (€)"); st.plotly_chart(fig,use_container_width=True)
        index=view.groupby("Indice",as_index=False).agg(**{"Exposition brute EUR":("Valeur EUR","sum"),"Exposition ajustée EUR":("Exposition économique EUR","sum")})
        idf=index.melt(id_vars="Indice",var_name="Mesure",value_name="EUR"); fig=px.bar(idf,x="Indice",y="EUR",color="Mesure",barmode="group",color_discrete_sequence=["#9ab779","#173c32"])
        fig.update_layout(title="Exposition par indice sous-jacent · brute et ajustée du levier",separators=", ",margin=dict(t=45,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",yaxis_title="Valeur (€)"); st.plotly_chart(fig,use_container_width=True)
    with tab2:
        geo=view.groupby(["Pays affiché","Zone","ISO-3"],as_index=False)["Valeur EUR"].sum(); a,b=st.columns([1.2,1]); world=geo[geo["ISO-3"].ne("")]
        if not world.empty:
            fig=px.choropleth(world,locations="ISO-3",color="Valeur EUR",hover_name="Pays affiché",color_continuous_scale=["#d7e4c5","#173c32"],hover_data={"Valeur EUR":":,.0f"}); fig.update_layout(title="Valeur par pays · EUR",separators=", ",margin=dict(t=45,b=5,l=0,r=0),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",geo=dict(bgcolor="rgba(0,0,0,0)")); a.plotly_chart(fig,use_container_width=True)
        else: a.info("Pas de code pays reconnu pour afficher la carte.")
        zones=view.groupby("Zone",as_index=False)["Valeur EUR"].sum().sort_values("Valeur EUR",ascending=False); fig=px.bar(zones,x="Valeur EUR",y="Zone",orientation="h",color="Valeur EUR",color_continuous_scale=["#b7cf96","#173c32"]); fig.update_layout(title="Répartition par zone",separators=", ",margin=dict(t=45,b=10,l=5,r=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False); b.plotly_chart(fig,use_container_width=True)
        geo_s=view.groupby(["Zone","Pays affiché","Secteur"],as_index=False)["Valeur EUR"].sum(); fig=px.sunburst(geo_s,path=["Zone","Pays affiché","Secteur"],values="Valeur EUR",color="Valeur EUR",color_continuous_scale=["#d7e4c5","#173c32"]); fig.update_layout(title="Géographie → secteur",separators=", ",margin=dict(t=45,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False); st.plotly_chart(fig,use_container_width=True)
        st.caption("Les expositions des fonds sont des repères d’indice fournis par le tableau intégré ; contrôlez-les, surtout pour la ventilation géographique.")
    with tab3:
        st.markdown("**Évolution de la valeur actuelle des quantités détenues** · reconstruction quotidienne sur un an ; ce n’est pas la performance d’achat et l’historique des quantités n’est pas modélisé.")
        filt=portfolio[portfolio.Enveloppe.isin(selected)]
        try: hist=cached_history(tuple(filt.to_dict("records")),demo)
        except Exception as exc: hist=pd.DataFrame(); st.warning(f"Historique indisponible : {exc}")
        if not hist.empty:
            hist=hist.apply(pd.to_numeric,errors="coerce").dropna(how="all")
            if not hist.empty:
                basket=hist.sum(axis=1,min_count=1); fig=go.Figure(go.Scatter(x=basket.index,y=basket.values,mode="lines",line=dict(color="#173c32",width=2.5),fill="tozeroy",fillcolor="rgba(152,182,74,.16)",hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} €<extra></extra>")); fig.update_layout(title="Valeur quotidienne du panier actuel · EUR",separators=", ",margin=dict(t=45,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",yaxis_title="Valeur (€)",xaxis_title=""); st.plotly_chart(fig,use_container_width=True)
                returns=hist.pct_change(fill_method=None).replace([math.inf,-math.inf],float("nan")); vol=returns.std()*math.sqrt(252)*100
                vdf=pd.DataFrame({"Ticker":vol.index,"Volatilité annualisée":vol.values}).dropna().sort_values("Volatilité annualisée",ascending=False)
                c1,c2=st.columns([1,1.2]); c1.dataframe(vdf.style.format({"Volatilité annualisée":lambda x:format_number(x,1)+" %"},na_rep="—"),use_container_width=True,hide_index=True)
                if returns.shape[1]>1:
                    corr=returns.corr(min_periods=20); fig=px.imshow(corr,zmin=-1,zmax=1,color_continuous_scale=[[0,"#c86a58"],[.5,"#f3f1e8"],[1,"#4a8670"]],text_auto=".2f",aspect="auto"); fig.update_layout(title="Corrélation des rendements quotidiens",separators=", ",margin=dict(t=45,b=8,l=5,r=5),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope"); c2.plotly_chart(fig,use_container_width=True)
                    weights=view.groupby("Ticker")["Valeur EUR"].sum(); weights=weights.reindex(corr.index).fillna(0); weights=weights/weights.sum() if weights.sum() else weights
                    variance=float(weights.to_numpy()@corr.fillna(0).to_numpy()@weights.to_numpy()); effective_n=1/variance if variance>0 else float("nan")
                    pairs=[]
                    for i,t1 in enumerate(corr.columns):
                        for t2 in corr.columns[i+1:]:
                            r=float(corr.loc[t1,t2]); w1=float(weights.get(t1,0)); w2=float(weights.get(t2,0))
                            if r>.9 and w1>.02 and w2>.02: pairs.append((t1,t2,r,w1,w2))
                    if pairs:
                        for t1,t2,r,w1,w2 in pairs: st.markdown(f"<div class='alert-box'>Corrélation élevée : {t1} / {t2} à {format_number(r,2)} ; poids {format_pct(w1)} et {format_pct(w2)}. Signal statistique informatif.</div>",unsafe_allow_html=True)
                        if len(pairs)>=2: st.warning("Plusieurs paires fortement corrélées sont présentes : elles peuvent former un groupe de positions redondantes.")
                    st.info(f"Diversification effective estimée à {format_number(effective_n,1)} positions équivalentes (corrélation et poids courants, indicateur simplifié ; informatif, non prédictif).")
                else: c2.info("La matrice de corrélation nécessite au moins deux titres.")
            else: st.warning("Série de cours vide.")
        else: st.warning("Historique indisponible. En mode réel, vérifiez la connexion et les tickers.")
    st.markdown("<div class='section-head'>Détail des positions</div><div class='section-note'>Valeur de marché courante en EUR ; aucun prix de revient ni plus-value.</div>",unsafe_allow_html=True)
    detail=view[["Ticker","Nom","Quantite","Enveloppe","Prix","Devise","Devise éco","FX vers EUR","Valeur EUR","Poids","Levier","Poids ajusté levier","Indice","Secteur","Pays affiché","Type"]].copy()
    st.dataframe(detail.style.format({"Quantite":lambda x:format_number(x,4),"Prix":lambda x:format_number(x,2),"FX vers EUR":lambda x:format_number(x,4),"Valeur EUR":lambda x:format_eur(x,2),"Poids":lambda x:format_pct(x),"Poids ajusté levier":lambda x:format_pct(x),"Levier":lambda x:format_number(x,1)+"x"},na_rep="—"),use_container_width=True,hide_index=True)
    st.download_button("⇩ Exporter le détail CSV",data=detail.to_csv(index=False).encode("utf-8-sig"),file_name="portefeuille_detail.csv",mime="text/csv")
    st.caption("Sources : Yahoo Finance via yfinance. Repères ETF intégrés modifiables par Indice, Levier et Devise_eco. Cours convertis en euros ; données potentiellement différées/incomplètes. Outil informatif, pas un conseil en investissement.")


if __name__ == "__main__": main()
