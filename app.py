from __future__ import annotations

from io import BytesIO
from datetime import date
import math
import re
import warnings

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
    "Denmark": ("Danemark", "Europe", "DNK"), "Unknown": ("Non renseigné", "Non renseigné", ""),
}


def read_portfolio(file_or_path) -> pd.DataFrame:
    """Read and normalize CSV or Excel portfolio data; validates essential fields."""
    if isinstance(file_or_path, pd.DataFrame):
        df = file_or_path.copy()
    elif hasattr(file_or_path, "name") and str(file_or_path.name).lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_or_path)
    elif isinstance(file_or_path, (str, bytes)) and str(file_or_path).lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_or_path)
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
    if df.empty:
        raise ValueError("Aucune ligne exploitable : vérifiez les tickers et les quantités positives.")
    # Consolidate duplicate ticker/envelope/override rows.
    keys = ["Ticker", "Enveloppe", "Secteur", "Pays"]
    df = df.groupby(keys, dropna=False, as_index=False)["Quantite"].sum()
    return df


def calculate_weights(data: pd.DataFrame) -> dict:
    """Pure aggregation helpers shared with tests and UI."""
    if data.empty or "Valeur EUR" not in data:
        return {"total": 0.0, "lines": 0, "top5": 0.0, "hhi": 0.0, "effective_lines": 0.0}
    values = pd.to_numeric(data["Valeur EUR"], errors="coerce").fillna(0).clip(lower=0)
    total = float(values.sum())
    weights = values / total if total else values * 0
    hhi = float((weights ** 2).sum())
    return {"total": total, "lines": int(len(data)), "top5": float(weights.nlargest(5).sum()),
            "hhi": hhi, "effective_lines": (1 / hhi if hhi else 0.0)}


def aggregate_positions(portfolio: pd.DataFrame, quotes: pd.DataFrame) -> pd.DataFrame:
    """Join holdings to metadata/prices and compute current market value in EUR."""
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
    out["Zone"] = [g[1] if isinstance(g, tuple) else "Autre / non renseigné" for g in geo]
    out["ISO-3"] = [g[2] if isinstance(g, tuple) else "" for g in geo]
    out["Poids"] = out["Valeur EUR"] / out["Valeur EUR"].sum() if out["Valeur EUR"].sum() else 0
    return out


def _currency_fx_ticker(currency: str) -> str | None:
    currency = str(currency or "EUR").upper()
    if currency == "EUR": return None
    direct = {"USD": "USDEUR=X", "GBP": "GBPEUR=X", "CHF": "CHFEUR=X", "JPY": "JPYEUR=X", "CAD": "CADEUR=X", "AUD": "AUDEUR=X", "CNY": "CNYEUR=X", "HKD": "HKDEUR=X", "SEK": "SEKEUR=X", "NOK": "NOKEUR=X", "DKK": "DKKEUR=X"}
    return direct.get(currency, f"{currency}EUR=X")


def _demo_quotes(tickers) -> pd.DataFrame:
    """Deterministic sample data; no network required."""
    sample = {"AIR.PA": (164.2,"EUR","Airbus SE","Industrials","France","EQUITY"), "MC.PA": (578.0,"EUR","LVMH","Consumer Cyclical","France","EQUITY"),
      "TTE.PA": (61.4,"EUR","TotalEnergies","Energy","France","EQUITY"), "CW8.PA": (525.0,"EUR","Amundi MSCI World","ETF / Diversifié","ETF / Diversifié","ETF"),
      "AAPL": (248.0,"USD","Apple Inc.","Technology","United States","EQUITY"), "MSFT": (492.0,"USD","Microsoft Corporation","Technology","United States","EQUITY"),
      "NVDA": (184.0,"USD","NVIDIA Corporation","Technology","United States","EQUITY"), "ASML.AS": (718.0,"EUR","ASML Holding","Technology","Netherlands","EQUITY"),
      "SAP.DE": (228.0,"EUR","SAP SE","Technology","Germany","EQUITY"), "NESN.SW": (79.0,"CHF","Nestlé S.A.","Consumer Defensive","Switzerland","EQUITY")}
    rows=[]
    for t in tickers:
        price,cur,name,sector,country,typ=sample.get(t,(100.0,"EUR",t,"ETF / Diversifié","Unknown","ETF"))
        fx={"EUR":1.0,"USD":0.92,"CHF":1.05,"GBP":1.18}.get(cur,1.0)
        rows.append({"Ticker":t,"Prix":price,"Devise":cur,"FX vers EUR":fx,"Nom":name,"Secteur":sector,"Pays":country,"Type":typ,"Erreur":""})
    return pd.DataFrame(rows)


def _fetch_quotes(tickers, demo=False):
    if demo: return _demo_quotes(tickers)
    import yfinance as yf
    rows=[]
    for ticker in tickers:
        try:
            obj=yf.Ticker(ticker)
            info=obj.get_info() or {}
            fast=obj.fast_info or {}
            price=info.get("regularMarketPrice") or fast.get("lastPrice") or info.get("currentPrice")
            currency=info.get("currency") or fast.get("currency") or "EUR"
            if not price:
                hist=obj.history(period="5d", auto_adjust=True)
                price=float(hist["Close"].dropna().iloc[-1]) if not hist.empty else None
            if not price or not math.isfinite(float(price)):
                raise ValueError("cours indisponible")
            fx_ticker=_currency_fx_ticker(currency)
            fx=1.0
            if fx_ticker:
                fx_obj=yf.Ticker(fx_ticker)
                fx_info=fx_obj.fast_info or {}
                fx=fx_info.get("lastPrice")
                if not fx:
                    fxh=fx_obj.history(period="5d")
                    fx=float(fxh["Close"].dropna().iloc[-1]) if not fxh.empty else None
                if not fx or not math.isfinite(float(fx)):
                    raise ValueError(f"conversion {currency}/EUR indisponible")
            rows.append({"Ticker":ticker,"Prix":float(price),"Devise":currency,"FX vers EUR":float(fx),
              "Nom":info.get("longName") or info.get("shortName") or ticker,"Secteur":info.get("sector") or "ETF / Diversifié",
              "Pays":info.get("country") or "Unknown","Type":info.get("quoteType") or "","Erreur":""})
        except Exception as exc:
            rows.append({"Ticker":ticker,"Prix":None,"Devise":"—","FX vers EUR":None,"Nom":ticker,
              "Secteur":"ETF / Diversifié","Pays":"Unknown","Type":"","Erreur":str(exc)[:180]})
    return pd.DataFrame(rows)


def _fetch_history(portfolio, demo=False):
    """One-year daily holding value time series, with historical FX conversion."""
    if demo:
        dates=pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=252)
        result={}
        for i, row in portfolio.reset_index(drop=True).iterrows():
            ticker=row.Ticker; base=_demo_quotes([ticker]).iloc[0]
            # Deterministic synthetic paths for offline dashboard demonstration only.
            trend=pd.Series(range(len(dates)),dtype=float).to_numpy()
            noise=[math.sin((j+i*17)/11)*0.025+math.cos((j+i*7)/29)*0.018 for j in range(len(dates))]
            result[ticker]=float(base.Prix)* (1 + 0.00025*trend) * (1+pd.Series(noise).to_numpy()) * float(base["FX vers EUR"])
        return pd.DataFrame(result,index=dates)
    import yfinance as yf
    holdings=portfolio.groupby("Ticker")["Quantite"].sum()
    tickers=list(holdings.index)
    data=yf.download(tickers, period="1y", interval="1d", auto_adjust=True, progress=False, group_by="ticker", threads=True)
    if data is None or data.empty: return pd.DataFrame()
    closes={}
    for t in tickers:
        try:
            s=data[(t,"Close")] if isinstance(data.columns,pd.MultiIndex) else data["Close"]
            closes[t]=s
        except Exception: continue
    raw=pd.DataFrame(closes).dropna(how="all")
    if raw.empty: return raw
    currencies={r.Ticker:r.Devise for r in _fetch_quotes(tickers).itertuples()}
    fx_rates={}
    for cur in set(currencies.values()):
        ft=_currency_fx_ticker(cur)
        if not ft: continue
        try:
            f=yf.download(ft,period="1y",interval="1d",auto_adjust=True,progress=False)
            if not f.empty: fx_rates[cur]=f["Close"].squeeze()
        except Exception: pass
    eur=raw.copy()
    for t in tickers:
        cur=currencies.get(t,"EUR")
        if cur != "EUR":
            rate=fx_rates.get(cur)
            if rate is None: eur[t]=float("nan")
            else: eur[t]=eur[t].mul(rate.reindex(eur.index).ffill())
        eur[t]=eur[t].mul(float(holdings[t]))
    return eur.dropna(how="all")


def main():
    import streamlit as st
    import plotly.express as px
    import plotly.graph_objects as go
    st.set_page_config(page_title="Atlas — portefeuille", page_icon="◈", layout="wide")
    st.markdown("""<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
    :root{--ink:#152824;--muted:#65736d;--paper:#f4f5ef;--mint:#d7f277;--line:#dfe5dc}
    .stApp{background:var(--paper);color:var(--ink);font-family:'Manrope',sans-serif}
    [data-testid="stSidebar"]{background:#172923;color:#edf2e9}
    [data-testid="stSidebar"] *{color:#edf2e9}
    .hero{padding:1.1rem 0 .55rem;border-bottom:1px solid var(--line);margin-bottom:1.1rem}
    .eyebrow{font:500 .72rem 'DM Mono',monospace;letter-spacing:.18em;text-transform:uppercase;color:#6b7d70}
    .hero h1{font-size:2.6rem;letter-spacing:-.07em;line-height:1.05;margin:.25rem 0;color:#152824}
    .hero p{color:#627169;margin:.35rem 0 0}
    .metric{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 18px;min-height:100px}
    .metric-label{font:500 .7rem 'DM Mono',monospace;letter-spacing:.08em;text-transform:uppercase;color:#697870}
    .metric-value{font-size:1.65rem;font-weight:800;letter-spacing:-.055em;margin-top:7px;color:#172923}
    .section-head{font-size:1.15rem;font-weight:800;letter-spacing:-.04em;margin:1.2rem 0 .1rem}
    .section-note{font-size:.82rem;color:#728078;margin-bottom:.45rem}
    .alert-box{padding:11px 14px;border-radius:10px;background:#fff4d8;border:1px solid #efcf7b;color:#624c1e;margin:.35rem 0}
    .stTabs [data-baseweb="tab-list"]{gap:1rem}.stTabs [data-baseweb="tab"]{font-weight:700}
    </style>""",unsafe_allow_html=True)
    st.markdown("<div class='hero'><div class='eyebrow'>Atlas / Allocation & exposition</div><h1>Votre portefeuille,<br>à vue d’ensemble.</h1><p>Valeur de marché en euros · sans prix de revient ni performance d’achat</p></div>",unsafe_allow_html=True)
    with st.sidebar:
        st.markdown("## ◈ Atlas")
        st.caption("TABLEAU DE BORD PATRIMONIAL")
        upload=st.file_uploader("Importer un portefeuille",type=["xlsx","csv"])
        st.caption("Colonnes requises : Ticker · Quantite · Enveloppe")
        demo=st.toggle("Mode démo (sans réseau)",value=False,help="Cours fictifs et série synthétique, à titre de démonstration uniquement.")
        st.divider()
    try:
        if upload:
            portfolio=read_portfolio(upload)
        else:
            portfolio=read_portfolio("portefeuille_modele.xlsx")
            st.info("Exemple chargé. Importez votre fichier depuis la barre latérale.")
    except Exception as exc:
        st.error(f"Impossible de lire le portefeuille : {exc}"); st.stop()

    @st.cache_data(ttl=900,show_spinner=False)
    def cached_quotes(ts,demo_mode): return _fetch_quotes(list(ts),demo_mode)
    @st.cache_data(ttl=3600,show_spinner=False)
    def cached_history(rows,demo_mode):
        df=pd.DataFrame(rows)
        return _fetch_history(df,demo_mode)
    tickers=tuple(sorted(portfolio.Ticker.unique()))
    with st.spinner("Récupération des cours et métadonnées…"):
        quotes=cached_quotes(tickers,demo)
    positions=aggregate_positions(portfolio,quotes)
    with st.sidebar:
        envs=sorted(positions.Enveloppe.unique().tolist())
        selected=st.multiselect("Filtrer par enveloppe",envs,default=envs)
        st.caption(f"Dernière actualisation des cours : {date.today().strftime('%d/%m/%Y')} · cache 15 min")
    view=positions[positions.Enveloppe.isin(selected)].copy()
    if view.empty: st.warning("Sélectionnez au moins une enveloppe."); st.stop()
    bad=positions[positions.Erreur.fillna("").ne("")]
    if not bad.empty:
        st.warning("Cours indisponibles pour : " + ", ".join(bad.Ticker.unique()) + ". Valeur affichée à 0 € pour ces lignes ; vérifiez le symbole ou la disponibilité Yahoo Finance.")
    if demo: st.info("Mode démo actif : les prix et les historiques sont fictifs, ils ne reflètent pas le marché.")
    stats=calculate_weights(view)
    weighted=view.groupby("Ticker")["Valeur EUR"].sum().sort_values(ascending=False)
    top5=float(weighted.head(5).sum()/stats["total"]) if stats["total"] else 0
    hhi=float(((weighted/stats["total"])**2).sum()) if stats["total"] else 0
    k1,k2,k3,k4=st.columns(4)
    for col,label,value in [(k1,"Valeur totale · EUR",f"{stats['total']:,.0f} €"),(k2,"Lignes détenues",f"{stats['lines']}"),(k3,"Top 5 · concentration",f"{top5:.1%}"),(k4,"Nombre effectif · HHI",f"{(1/hhi if hhi else 0):.1f}")]:
        col.markdown(f"<div class='metric'><div class='metric-label'>{label}</div><div class='metric-value'>{value}</div></div>",unsafe_allow_html=True)
    # Concentration alerts
    alerts=[]
    for r in view.itertuples():
        if r.Poids>0.10: alerts.append(f"{r.Ticker} représente {r.Poids:.1%} du portefeuille filtré (seuil 10 %).")
    sectors=view.groupby("Secteur")["Valeur EUR"].sum()/max(stats["total"],1)
    alerts += [f"Secteur {s} : {p:.1%} de l’allocation (seuil 25 %)." for s,p in sectors.items() if p>0.25]
    curr=view.groupby("Devise")["Valeur EUR"].sum()/max(stats["total"],1)
    alerts += [f"Exposition {c} : {p:.1%} de la valeur (devise de cotation)." for c,p in curr.items() if c!="EUR" and p>0.30]
    if alerts:
        st.markdown("<div class='section-head'>Points d’attention</div>",unsafe_allow_html=True)
        for a in alerts: st.markdown(f"<div class='alert-box'>↗ &nbsp;{a}</div>",unsafe_allow_html=True)
    else: st.success("Aucun seuil de concentration configuré n’est dépassé pour la sélection.")

    palette=["#173c32","#98b64a","#e1a947","#668b82","#9c7156","#b9c6b5","#4a5c80","#d6ddc6"]
    tab1,tab2,tab3=st.tabs(["Répartition","Géographie & secteurs","Historique & risque"])
    with tab1:
        c1,c2=st.columns(2)
        for col,field,title in [(c1,"Enveloppe","Par enveloppe"),(c2,"Devise","Devise de cotation")]:
            agg=view.groupby(field,as_index=False)["Valeur EUR"].sum()
            fig=px.pie(agg,names=field,values="Valeur EUR",hole=.66,color_discrete_sequence=palette)
            fig.update_traces(textposition="outside",textinfo="label+percent",hovertemplate="%{label}<br>%{value:,.0f} €<extra></extra>")
            fig.update_layout(title=title,showlegend=False,margin=dict(t=48,b=10,l=10,r=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope")
            col.plotly_chart(fig,use_container_width=True)
        c1,c2=st.columns([1.05,1])
        treemap=view.groupby(["Enveloppe","Secteur","Ticker","Nom"],as_index=False)["Valeur EUR"].sum()
        fig=px.treemap(treemap,path=["Enveloppe","Secteur","Ticker"],values="Valeur EUR",color="Valeur EUR",color_continuous_scale=["#d7e4c5","#8eaa68","#173c32"],hover_data={"Nom":True,"Valeur EUR":":,.0f"})
        fig.update_layout(title="Enveloppe → secteur → titre",margin=dict(t=45,b=8,l=5,r=5),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False)
        c1.plotly_chart(fig,use_container_width=True)
        by_ticker=view.groupby(["Ticker","Nom"],as_index=False)["Valeur EUR"].sum().sort_values("Valeur EUR")
        fig=px.bar(by_ticker,x="Valeur EUR",y="Ticker",orientation="h",text=by_ticker["Valeur EUR"].map(lambda x:f"{x:,.0f} €"),color="Valeur EUR",color_continuous_scale=["#b7cf96","#173c32"],hover_data={"Nom":True})
        fig.update_layout(title="Poids de chaque titre · valeur EUR",margin=dict(t=45,b=8,l=5,r=15),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False,xaxis_title="Valeur de marché (€)",yaxis_title="")
        c2.plotly_chart(fig,use_container_width=True)
        sect=view.groupby("Secteur",as_index=False)["Valeur EUR"].sum().sort_values("Valeur EUR",ascending=False)
        fig=px.bar(sect,x="Secteur",y="Valeur EUR",color="Valeur EUR",color_continuous_scale=["#c9d8b5","#173c32"])
        fig.update_layout(title="Poids des secteurs",showlegend=False,margin=dict(t=45,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False,xaxis_title="",yaxis_title="Valeur (€)")
        st.plotly_chart(fig,use_container_width=True)
    with tab2:
        geo=view.groupby(["Pays affiché","Zone","ISO-3"],as_index=False)["Valeur EUR"].sum()
        a,b=st.columns([1.2,1])
        world=geo[geo["ISO-3"].ne("")]
        if not world.empty:
            fig=px.choropleth(world,locations="ISO-3",color="Valeur EUR",hover_name="Pays affiché",color_continuous_scale=["#d7e4c5","#173c32"],projection="natural earth")
            fig.update_layout(title="Valeur par pays · EUR",margin=dict(t=45,b=5,l=0,r=0),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",geo=dict(bgcolor="rgba(0,0,0,0)"))
            a.plotly_chart(fig,use_container_width=True)
        else: a.info("Pas de code pays reconnu pour afficher la carte.")
        zones=view.groupby("Zone",as_index=False)["Valeur EUR"].sum().sort_values("Valeur EUR",ascending=False)
        fig=px.bar(zones,x="Valeur EUR",y="Zone",orientation="h",color="Valeur EUR",color_continuous_scale=["#b7cf96","#173c32"])
        fig.update_layout(title="Répartition par zone",margin=dict(t=45,b=10,l=5,r=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False)
        b.plotly_chart(fig,use_container_width=True)
        geo_s=view.groupby(["Zone","Pays affiché","Secteur"],as_index=False)["Valeur EUR"].sum()
        fig=px.sunburst(geo_s,path=["Zone","Pays affiché","Secteur"],values="Valeur EUR",color="Valeur EUR",color_continuous_scale=["#d7e4c5","#173c32"])
        fig.update_layout(title="Géographie → secteur",margin=dict(t=45,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope",coloraxis_showscale=False)
        st.plotly_chart(fig,use_container_width=True)
        st.caption("Pour les ETF ou fonds diversifiés, remplacez Secteur et/ou Pays dans le fichier source afin de personnaliser la cartographie et les allocations.")
    with tab3:
        st.markdown("**Évolution de la valeur actuelle des quantités détenues** · reconstitution quotidienne sur 1 an ; ce n’est pas la performance d’achat et cela ne modélise pas l’historique des quantités.")
        filt=portfolio[portfolio.Enveloppe.isin(selected)]
        try: hist=cached_history(tuple(filt.to_dict("records")),demo)
        except Exception as exc: hist=pd.DataFrame(); st.warning(f"Historique indisponible : {exc}")
        if not hist.empty:
            # Show value path in EUR and daily changes only for risk statistics.
            hist=hist.apply(pd.to_numeric,errors="coerce")
            hist=hist.dropna(how="all")
            if not hist.empty:
                basket=hist.sum(axis=1,min_count=1)
                fig=go.Figure(go.Scatter(x=basket.index,y=basket.values,mode="lines",line=dict(color="#173c32",width=2.5),fill="tozeroy",fillcolor="rgba(152,182,74,.16)",hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} €<extra></extra>"))
                fig.update_layout(title="Valeur quotidienne du panier actuel · EUR",margin=dict(t=45,b=8,l=8,r=8),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_family="Manrope",yaxis_title="Valeur (€)",xaxis_title="")
                st.plotly_chart(fig,use_container_width=True)
                returns=hist.pct_change().replace([math.inf,-math.inf],float("nan"))
                vol=returns.std()*math.sqrt(252)*100
                vdf=pd.DataFrame({"Ticker":vol.index,"Volatilité annualisée":vol.values}).dropna().sort_values("Volatilité annualisée",ascending=False)
                c1,c2=st.columns([1,1.2])
                c1.dataframe(vdf.style.format({"Volatilité annualisée":"{:.1f} %"}),use_container_width=True,hide_index=True)
                if returns.shape[1]>1:
                    corr=returns.corr(min_periods=20)
                    fig=px.imshow(corr,zmin=-1,zmax=1,color_continuous_scale=[[0,"#c86a58"],[.5,"#f3f1e8"],[1,"#4a8670"]],text_auto=".2f",aspect="auto")
                    fig.update_layout(title="Corrélation des rendements quotidiens",margin=dict(t=45,b=8,l=5,r=5),paper_bgcolor="rgba(0,0,0,0)",font_family="Manrope")
                    c2.plotly_chart(fig,use_container_width=True)
                else: c2.info("La matrice de corrélation nécessite au moins deux titres.")
            else: st.warning("Série de cours vide.")
        else: st.warning("Historique indisponible. En mode réel, vérifiez la connexion et les tickers.")
    st.markdown("<div class='section-head'>Détail des positions</div><div class='section-note'>Valeur de marché courante en EUR ; les lignes sans cotation disponible restent visibles à 0 €.</div>",unsafe_allow_html=True)
    detail=view[["Ticker","Nom","Quantite","Enveloppe","Prix","Devise","FX vers EUR","Valeur EUR","Poids","Secteur","Pays affiché","Type"]].copy()
    st.dataframe(detail.style.format({"Quantite":"{:,.4g}","Prix":"{:,.2f}","FX vers EUR":"{:.4f}","Valeur EUR":"{:,.2f} €","Poids":"{:.1%}"},na_rep="—"),use_container_width=True,hide_index=True)
    st.download_button("⇩ Exporter le détail CSV",data=detail.to_csv(index=False).encode("utf-8-sig"),file_name="portefeuille_detail.csv",mime="text/csv")
    st.caption("Sources : Yahoo Finance via yfinance. Conversion des cours en EUR par taux FX Yahoo Finance. Les données peuvent être différées, incomplètes ou sujettes à des révisions. À titre informatif, pas un conseil en investissement.")


if __name__ == "__main__":
    main()
