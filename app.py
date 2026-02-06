import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import pandas_ta as ta

st.set_page_config(layout="wide", page_title="Analyseur Boursier V16 - 10 Ans")

st.title("📈 Analyseur Boursier - Expert V16")

# --- BARRE LATÉRALE ---
st.sidebar.header("1. Configuration")
ticker = st.sidebar.text_input("Symbole (Ticker)", value="KOPN").upper()

# INTERVALLE (Temps par bougie)
interval_map = {"Jour": "1d", "Semaine": "1wk", "Mois": "1mo"}
selected_int = st.sidebar.selectbox("Intervalle Graphique", list(interval_map.keys()))
interval = interval_map[selected_int]

# PÉRIODE (Durée de l'historique) - NOUVEAU
period_options = ["1 an", "2 ans", "5 ans", "10 ans", "Max"]
selected_period_label = st.sidebar.selectbox("Période Historique", period_options, index=3) # Par défaut 10 ans
# Mapping pour yfinance
period_map = {"1 an": "1y", "2 ans": "2y", "5 ans": "5y", "10 ans": "10y", "Max": "max"}
period = period_map[selected_period_label]

# --- CONFIGURATION PRIX ---
st.sidebar.header("2. Prix & Affichage")
show_candles = st.sidebar.checkbox("Afficher les Chandeliers", value=True)
ohlc_options = st.sidebar.multiselect(
    "Lignes de prix supplémentaires :", 
    ['Open', 'High', 'Low', 'Close'], 
    default=[] 
)
show_fib = st.sidebar.checkbox("Retracements Fibonacci", value=False)

# --- POINTS PIVOTS (MTF & CUSTOM RANGE) ---
st.sidebar.header("3. Points Pivots (Avancé)")
show_pivots = st.sidebar.checkbox("Activer les Pivots", value=False)
pivot_levels = {} 

if show_pivots:
    pivot_tf_label = st.sidebar.selectbox(
        "Unité de temps Pivot :", 
        ["Auto (Graphique actuel)", "Jour (D)", "Semaine (W)", "Mois (M)"]
    )
    pivot_candles = st.sidebar.number_input("Nombre de bougies (Historique)", min_value=1, value=1, step=1)
    st.sidebar.caption(f"Calcul sur les {pivot_candles} dernière(s) bougie(s) CLÔTURÉE(S).")

# --- MOYENNES MOBILES ---
st.sidebar.header("4. Moyennes Mobiles")
c_ema1, c_ema2, c_ema3 = st.sidebar.columns(3)
with c_ema1: ema1_val = st.number_input("EMA 1", value=8)
with c_ema2: ema2_val = st.number_input("EMA 2", value=21)
with c_ema3: ema3_val = st.number_input("EMA 3", value=34)

c_ema4, c_ema5 = st.sidebar.columns(2)
with c_ema4: ema4_val = st.number_input("EMA 4", value=50)
with c_ema5: ema5_val = st.number_input("EMA 5", value=200)

c_sma1, c_sma2 = st.sidebar.columns(2)
with c_sma1: sma1_val = st.number_input("SMA 1", value=0)
with c_sma2: sma2_val = st.number_input("SMA 2", value=0)

# --- VOLATILITÉ ---
st.sidebar.header("5. Volatilité")
show_bb = st.sidebar.checkbox("Bandes Bollinger", value=False)
if show_bb:
    c_bb1, c_bb2 = st.sidebar.columns(2)
    bb_len = c_bb1.number_input("BB Période", value=20)
    bb_std = c_bb2.number_input("BB Écart", value=2.0)

show_kc = st.sidebar.checkbox("Canaux Keltner", value=False)
if show_kc:
    c_kc1, c_kc2 = st.sidebar.columns(2)
    kc_len = c_kc1.number_input("KC Période", value=20)
    kc_mult = c_kc2.number_input("KC Mult", value=1.5)

# --- INDICATEURS ---
st.sidebar.header("6. Indicateurs")
show_vwap = st.sidebar.checkbox("VWAP", value=False)
show_volume = st.sidebar.checkbox("Volume", value=True)
if show_volume:
    vol_col1, vol_col2 = st.sidebar.columns(2)
    with vol_col1: vol_sma_period = st.number_input("Moy. Vol", value=20)
    with vol_col2: highlight_vol = st.checkbox("Alerte Vol", value=True)

show_rsi = st.sidebar.checkbox("RSI", value=False)
if show_rsi: rsi_len = st.sidebar.number_input("RSI Longueur", value=14)

show_macd = st.sidebar.checkbox("MACD", value=False)
show_stoch = st.sidebar.checkbox("Stochastique", value=False)

# --- DONNÉES OPTIONS (PUT/CALL) ---
st.sidebar.markdown("---")
st.sidebar.header("7. Données Options")
pc_ratio_text = "N/A"

# --- RÉCUPÉRATION ---
if ticker:
    try:
        stock = yf.Ticker(ticker)
        # Utilisation de la période choisie manuellement
        df = stock.history(period=period, interval=interval)
        
        # --- CALCUL RATIO PUT/CALL ---
        try:
            options_dates = stock.options
            if options_dates:
                opt_chain = stock.option_chain(options_dates[0])
                calls_vol = opt_chain.calls['volume'].sum()
                puts_vol = opt_chain.puts['volume'].sum()
                
                if calls_vol > 0:
                    pc_ratio = puts_vol / calls_vol
                    pc_ratio_text = f"{pc_ratio:.2f}"
                    st.sidebar.metric("Ratio Put/Call (Vol)", pc_ratio_text, delta=None)
                    st.sidebar.caption(f"Exp: {options_dates[0]}")
                    if pc_ratio > 1: st.sidebar.warning("Sentiment: BAISSIER")
                    else: st.sidebar.success("Sentiment: HAUSSIER")
                else:
                    st.sidebar.info("Vol options insuffisant.")
            else:
                st.sidebar.caption("Pas d'options.")
        except:
            st.sidebar.caption("Pas de données options.")

        if df.empty:
            st.error(f"Aucune donnée pour {ticker}")
        else:
            # --- LOGIQUE PIVOTS ---
            if show_pivots:
                ptf = interval 
                if "Jour" in pivot_tf_label: ptf = "1d"
                elif "Semaine" in pivot_tf_label: ptf = "1wk"
                elif "Mois" in pivot_tf_label: ptf = "1mo"
                
                # Pour les pivots, on prend toujours assez d'historique (ex: 2 ans ou max)
                # pour être sûr d'avoir les bougies précédentes même si le graph principal est court.
                p_df = stock.history(period="5y", interval=ptf)
                
                if len(p_df) >= (pivot_candles + 1):
                    start_idx = -1 - pivot_candles
                    end_idx = -1
                    window = p_df.iloc[start_idx : end_idx]
                    
                    high_val = window['High'].max()
                    low_val = window['Low'].min()
                    close_val = window['Close'].iloc[-1]
                    
                    pp = (high_val + low_val + close_val) / 3
                    r1 = (2 * pp) - low_val
                    s1 = (2 * pp) - high_val
                    
                    lbl = pivot_tf_label.split(" ")[0]
                    pivot_levels = {"P": pp, "R1": r1, "S1": s1, "Label": lbl}

            # --- CALCULS INDICATEURS ---
            if show_vwap:
                tp = (df['High'] + df['Low'] + df['Close']) / 3
                df['VWAP'] = (tp * df['Volume']).cumsum() / df['Volume'].cumsum()

            ema_vals = [ema1_val, ema2_val, ema3_val, ema4_val, ema5_val]
            for val in ema_vals:
                if val > 0: df[f'EMA_{val}'] = df['Close'].ewm(span=val, adjust=False).mean()

            if sma1_val > 0: df[f'SMA_{sma1_val}'] = df['Close'].rolling(window=sma1_val).mean()
            if sma2_val > 0: df[f'SMA_{sma2_val}'] = df['Close'].rolling(window=sma2_val).mean()

            vol_sma_col = f'VolSMA{vol_sma_period}'
            df[vol_sma_col] = df['Volume'].rolling(window=vol_sma_period).mean()

            if show_bb:
                try: 
                    bb = df.ta.bbands(length=bb_len, std=bb_std)
                    df = pd.concat([df, bb], axis=1)
                except: pass
            if show_kc:
                try:
                    kc = df.ta.kc(length=kc_len, scalar=kc_mult)
                    df = pd.concat([df, kc], axis=1)
                except: pass
            if show_rsi: 
                try: df.ta.rsi(length=rsi_len, append=True)
                except: pass
            if show_macd: 
                try: df.ta.macd(append=True)
                except: pass
            if show_stoch:
                try: 
                    st = df.ta.stoch(append=True)
                    df = pd.concat([df, st], axis=1)
                except: pass

            # --- VISUALISATION ---
            rows_count = 1
            row_titles = [f"Prix {ticker}"]
            row_heights = [0.6]
            
            panels = []
            cur_row = 2
            
            if show_volume:
                rows_count +=1; row_titles.append("Volume"); row_heights.append(0.15)
                panels.append(('Volume', cur_row)); cur_row+=1
            if show_rsi:
                rows_count +=1; row_titles.append("RSI"); row_heights.append(0.15)
                panels.append(('RSI', cur_row)); cur_row+=1
            if show_macd:
                rows_count +=1; row_titles.append("MACD"); row_heights.append(0.15)
                panels.append(('MACD', cur_row)); cur_row+=1
            if show_stoch:
                rows_count +=1; row_titles.append("Stoch"); row_heights.append(0.15)
                panels.append(('Stoch', cur_row)); cur_row+=1
            
            t_h = sum(row_heights)
            row_heights = [h/t_h for h in row_heights]

            fig = make_subplots(
                rows=rows_count, cols=1, shared_xaxes=True, 
                vertical_spacing=0.03, row_heights=row_heights,
                subplot_titles=row_titles
            )

            # --- GRAPHIQUE PRIX ---
            if show_candles:
                fig.add_trace(go.Candlestick(x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], name='Bougies'), row=1, col=1)

            colors_ohlc = {'Open': 'cyan', 'High': 'green', 'Low': 'red', 'Close': 'white'}
            for line_type in ohlc_options:
                fig.add_trace(go.Scatter(x=df.index, y=df[line_type], mode='lines', name=line_type, line=dict(color=colors_ohlc[line_type], width=1)), row=1, col=1)

            if show_vwap:
                fig.add_trace(go.Scatter(x=df.index, y=df['VWAP'], name='VWAP', line=dict(color='magenta', width=2)), row=1, col=1)

            # --- PIVOTS (Texte Droite + Valeur) ---
            if show_pivots and pivot_levels:
                # P
                fig.add_hline(
                    y=pivot_levels["P"], line_color="white", line_width=2, line_dash="dash", 
                    annotation_text=f"P {pivot_levels['P']:.2f}", 
                    annotation_position="top right", 
                    row=1, col=1
                )
                # R1
                fig.add_hline(
                    y=pivot_levels["R1"], line_color="red", line_width=2, line_dash="dash", 
                    annotation_text=f"R1 {pivot_levels['R1']:.2f}", 
                    annotation_position="top right", 
                    row=1, col=1
                )
                # S1
                fig.add_hline(
                    y=pivot_levels["S1"], line_color="green", line_width=2, line_dash="dash", 
                    annotation_text=f"S1 {pivot_levels['S1']:.2f}", 
                    annotation_position="bottom right", 
                    row=1, col=1
                )

            ema_colors = {ema1_val: 'cyan', ema2_val: 'yellow', ema3_val: 'orange', ema4_val: 'red', ema5_val: 'purple'}
            for val in ema_vals:
                if val > 0: fig.add_trace(go.Scatter(x=df.index, y=df[f'EMA_{val}'], name=f'EMA {val}', line=dict(width=1, color=ema_colors.get(val, 'white'))), row=1, col=1)
            
            if sma1_val > 0: fig.add_trace(go.Scatter(x=df.index, y=df[f'SMA_{sma1_val}'], name=f'SMA {sma1_val}', line=dict(dash='dot', color='gray')), row=1, col=1)
            if sma2_val > 0: fig.add_trace(go.Scatter(x=df.index, y=df[f'SMA_{sma2_val}'], name=f'SMA {sma2_val}', line=dict(dash='dot', color='lightgray')), row=1, col=1)

            if show_bb:
                bbu = [c for c in df.columns if c.startswith('BBU')][0]
                bbl = [c for c in df.columns if c.startswith('BBL')][0]
                fig.add_trace(go.Scatter(x=df.index, y=df[bbu], name='BB Haut', line=dict(color='green', width=1)), row=1, col=1)
                fig.add_trace(go.Scatter(x=df.index, y=df[bbl], name='BB Bas', line=dict(color='green', width=1)), row=1, col=1)
            
            if show_kc:
                kcu = [c for c in df.columns if c.startswith('KCU')][0]
                kcl = [c for c in df.columns if c.startswith('KCL')][0]
                fig.add_trace(go.Scatter(x=df.index, y=df[kcu], name='KC Haut', line=dict(color='blue', width=1, dash='dot')), row=1, col=1)
                fig.add_trace(go.Scatter(x=df.index, y=df[kcl], name='KC Bas', line=dict(color='blue', width=1, dash='dot')), row=1, col=1)

            if show_fib:
                max_h = df['High'].max()
                min_l = df['Low'].min()
                diff = max_h - min_l
                for lvl in [0, 0.382, 0.5, 0.618, 1]:
                    fig.add_hline(y=max_h - (diff*lvl), line_width=1, line_color="gray", annotation_text=f"Fib {lvl}", row=1, col=1)

            # --- SUBPLOTS ---
            for name, r in panels:
                if name == "Volume":
                    cols = ['green' if x['Close']>x['Open'] else 'red' for _,x in df.iterrows()]
                    fig.add_trace(go.Bar(x=df.index, y=df['Volume'], marker_color=cols, name='Vol'), row=r, col=1)
                    if highlight_vol:
                         hv = df[df['Volume'] > df[vol_sma_col]]
                         if not hv.empty:
                             fig.add_trace(go.Scatter(x=hv.index, y=hv['Volume'], mode='markers', name='Alert Vol', marker=dict(symbol='triangle-down', size=8, color='yellow')), row=r, col=1)
                elif name == "RSI":
                    rsi_c = [c for c in df.columns if c.startswith('RSI')][0]
                    fig.add_trace(go.Scatter(x=df.index, y=df[rsi_c], line=dict(color='purple'), name='RSI'), row=r, col=1)
                    fig.add_hline(y=70, line_color='red', line_dash='dash', row=r, col=1)
                    fig.add_hline(y=30, line_color='green', line_dash='dash', row=r, col=1)
                elif name == "MACD":
                    mc = [c for c in df.columns if c.startswith('MACD_')][0]
                    sc = [c for c in df.columns if c.startswith('MACDs')][0]
                    hc = [c for c in df.columns if c.startswith('MACDh')][0]
                    fig.add_trace(go.Scatter(x=df.index, y=df[mc], name='MACD', line=dict(color='blue')), row=r, col=1)
                    fig.add_trace(go.Scatter(x=df.index, y=df[sc], name='Signal', line=dict(color='orange')), row=r, col=1)
                    fig.add_trace(go.Bar(x=df.index, y=df[hc], name='Hist', marker_color='gray'), row=r, col=1)
                elif name == "Stoch":
                    k = [c for c in df.columns if c.startswith('STOCHk')][0]
                    d = [c for c in df.columns if c.startswith('STOCHd')][0]
                    fig.add_trace(go.Scatter(x=df.index, y=df[k], name='%K', line=dict(color='blue')), row=r, col=1)
                    fig.add_trace(go.Scatter(x=df.index, y=df[d], name='%D', line=dict(color='orange', dash='dot')), row=r, col=1)
                    fig.add_hline(y=80, line_color='red', line_dash='dash', row=r, col=1)
                    fig.add_hline(y=20, line_color='green', line_dash='dash', row=r, col=1)

            # --- DESSIN (DRAWING) & CONFIG ---
            config = {
                'modeBarButtonsToAdd': ['drawline', 'drawopenpath', 'drawrect', 'drawcircle', 'eraseshape'],
                'displaylogo': False
            }
            fig.update_layout(
                height=1000, 
                template="plotly_dark", 
                xaxis_rangeslider_visible=False,
                dragmode='pan', 
                newshape=dict(line_color='yellow')
            )
            st.plotly_chart(fig, use_container_width=True, config=config)

            # --- PROMPT IA ---
            st.markdown("---")
            pivot_text = ""
            if show_pivots and pivot_levels:
                pivot_text = f"PIVOTS ({pivot_levels['Label']}): P={pivot_levels['P']:.2f}, R1={pivot_levels['R1']:.2f}, S1={pivot_levels['S1']:.2f}"
            
            vwap_text = ""
            if show_vwap: vwap_text = f"VWAP: {df['VWAP'].iloc[-1]:.2f}"

            prompt = f"""
ANALYSE: {ticker} (Prix: {df['Close'].iloc[-1]:.2f})
SENTIMENT OPTIONS: Ratio Put/Call = {pc_ratio_text}

{pivot_text}
{vwap_text}

VOLUME: Actuel={df['Volume'].iloc[-1]} vs Moy={df[vol_sma_col].iloc[-1]:.0f}

CONTEXTE:
Analyse le prix par rapport au VWAP, aux Pivots et au sentiment des options (Put/Call).
"""
            st.info("Données IA :")
            st.code(prompt, language="markdown")

    except Exception as e:
        st.error(f"Erreur: {e}")
