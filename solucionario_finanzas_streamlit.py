"""
Plataforma de Simulación e Ingeniería Financiera.

Convenciones de cálculo:
- Si el enunciado no dice "simple", se asume interés COMPUESTO.
- La tasa debe expresarse en la misma unidad de tiempo que los períodos/cuotas.
- Una tasa "mensual", "trimestral", "cuatrimestral", "semestral" o "anual" sin más
  especificación se trata como EFECTIVA de ese período: 1 + TE = (1 + i')^n.
- Una tasa NOMINAL anual con capitalización m se divide por m para obtener la tasa del período.
- Las cuotas de crédito son anualidades vencidas; cuota = amortización + interés.
- La tasa se informa también en decimales (0,1696 equivale a 16,96 %).
"""
import io
import math

import numpy_financial as npf
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Simulación e Ingeniería Financiera",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .main-header {font-size: 2.2rem; color: #2F5496; font-weight: 700; margin-bottom: 0.2rem;}
    .sub-header {font-size: 1.1rem; color: #555; margin-bottom: 1.5rem;}
    .stButton>button {background-color: #2F5496; color: white; border-radius: 5px; font-weight: 600;}
</style>
""", unsafe_allow_html=True)

# =====================================================================
# Utilidades de formato y entrada (formato chileno: 1.234.567,89)
# =====================================================================

def parse_latam_number(val_str):
    """Convierte '1.050', '$3.545.900', '1,2%', '0.125', '100.000,50' a float."""
    if val_str is None or str(val_str).strip() == "":
        return 0.0
    s = str(val_str).strip().replace("$", "").replace("%", "").replace(" ", "")
    if "." in s and "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    elif "." in s:
        parts = s.split(".")
        if len(parts) > 2:
            s = s.replace(".", "")
        elif len(parts) == 2:
            entero = parts[0].lstrip("-")
            # "1.050" = mil cincuenta; "0.125" = decimal
            if len(parts[1]) == 3 and 1 <= len(entero) <= 3 and entero != "0":
                s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def fmt_currency(val):
    try:
        val = float(val)
    except (ValueError, TypeError):
        return "$0"
    if math.isnan(val) or math.isinf(val):
        return "—"
    if abs(val) < 0.005:
        val = 0.0
    neg = val < 0
    val = abs(val)
    if abs(val - round(val)) < 1e-7:
        s = f"{int(round(val)):,}".replace(",", ".")
    else:
        s = f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if neg else ''}${s}"


def fmt_num(val, dec=2):
    try:
        val = float(val)
    except (ValueError, TypeError):
        return "0"
    if math.isnan(val) or math.isinf(val):
        return "—"
    if abs(val - round(val)) < 1e-7:
        return f"{int(round(val)):,}".replace(",", ".")
    return f"{val:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(dec_rate, d=4):
    if dec_rate is None or (isinstance(dec_rate, float) and (math.isnan(dec_rate) or math.isinf(dec_rate))):
        return "—"
    return f"{dec_rate*100:.{d}f}%".replace(".", ",")


def fmt_tasa(dec_rate, d=4):
    """Muestra la tasa en % y en decimal (formato decimal habitual en evaluaciones)."""
    dec = f"{dec_rate:.{d+2}f}".replace(".", ",")
    return f"{pct(dec_rate, d)} (decimal: {dec})"


def smart_num_input(label, default_val=0.0, key=None, is_currency=True, is_percent=False, help_text=None):
    if is_currency:
        init_str = fmt_currency(default_val) if default_val != 0 else "$0"
    elif is_percent:
        init_str = f"{default_val:.2f}%".replace(".", ",") if default_val != 0 else "0,0%"
    else:
        init_str = fmt_num(default_val) if default_val != 0 else "0"

    val_str = st.text_input(label, value=init_str, key=key, help=help_text or label)
    val_num = parse_latam_number(val_str)

    if is_currency:
        st.caption(f"📌 *Monto ingresado:* **{fmt_currency(val_num)}**")
    elif is_percent:
        st.caption(f"📌 *Tasa ingresada:* **{fmt_num(val_num, 4)}%**")
    else:
        st.caption(f"📌 *Valor ingresado:* **{fmt_num(val_num, 4)}**")
    return val_num


def excel_download(df, sheet, filename, label):
    """Exporta un DataFrame numérico a .xlsx en memoria (montos como números, tasas en decimal)."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet[:31])
        ws = writer.sheets[sheet[:31]]
        for idx, col in enumerate(df.columns, 1):
            letra = ws.cell(row=1, column=idx).column_letter
            ws.column_dimensions[letra].width = max(14, len(str(col)) + 2)
            fmt = None
            if str(col).endswith("($)"):
                fmt = "#,##0.00"
            elif str(col).endswith("(%)"):
                fmt = "0.0000%"
            elif "Factor" in str(col):
                fmt = "0.000000"
            if fmt:
                for row in range(2, len(df) + 2):
                    ws.cell(row=row, column=idx).number_format = fmt
    st.download_button(label, buf.getvalue(), file_name=filename, key=f"dl_{filename}",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def mostrar_tabla(df, archivo, hoja="Desarrollo", titulo="Tabla de desarrollo"):
    """Muestra la tabla formateada y ofrece su descarga en Excel.
    Convención de columnas: '($)' = monto, '(%)' = tasa en decimal, 'Factor' = factor financiero."""
    st.markdown(f"#### {titulo}")
    disp = df.copy()
    for c in disp.columns:
        if str(c).endswith("($)"):
            disp[c] = disp[c].apply(fmt_currency)
        elif str(c).endswith("(%)"):
            disp[c] = disp[c].apply(lambda x: "—" if pd.isna(x) else pct(x, 4))
        elif "Factor" in str(c):
            disp[c] = disp[c].apply(lambda x: fmt_num(x, 6))
    st.dataframe(disp, hide_index=True)
    excel_download(df, hoja, archivo, f"📥 Descargar Excel ({archivo})")


def tabla_capitalizacion(vp, i, n, simple=False):
    """Período a período: capital inicial, interés y capital final (admite n fraccionario en el último tramo)."""
    filas, cap = [], vp
    n_ent = int(math.floor(n))
    tramos = [1.0] * n_ent + ([n - n_ent] if n - n_ent > 1e-9 else [])
    t = 0.0
    for d in tramos:
        t += d
        interes = vp * i * d if simple else cap * ((1 + i) ** d - 1)
        filas.append({"Período": round(t, 4), "Capital inicial ($)": cap, "Interés del período ($)": interes,
                      "Interés acumulado ($)": cap + interes - vp, "Capital final ($)": cap + interes})
        cap += interes
    return pd.DataFrame(filas)


def tabla_flujos(flujos_por_periodo, i, horizonte=None):
    """flujos_por_periodo: lista de (período, monto). VP en t=0 y VF en el horizonte."""
    h = horizonte if horizonte is not None else max(p for p, _ in flujos_por_periodo)
    filas = []
    for per, monto in flujos_por_periodo:
        f_vp = (1 + i) ** (-per)
        filas.append({"Período": per, "Flujo ($)": monto, "Factor de descuento": f_vp,
                      "VP del flujo ($)": monto * f_vp, f"VF del flujo en t={h} ($)": monto * (1 + i) ** (h - per)})
    df = pd.DataFrame(filas)
    df["VP acumulado ($)"] = df["VP del flujo ($)"].cumsum()
    return df

# =====================================================================
# Núcleo financiero
# =====================================================================

# Duración de cada período en meses
PERIODOS = {
    "Diaria (año 360)": 12 / 360,
    "Mensual": 1,
    "Bimestral": 2,
    "Trimestral": 3,
    "Cuatrimestral": 4,
    "Semestral": 6,
    "Anual": 12,
}
TIPOS_TASA = ["Efectiva del período", "Nominal anual (capitalizable)"]


def tasa_a_periodo(tasa_dec, tipo, periodo_tasa, cap, periodo_destino):
    """
    Lleva una tasa a la tasa efectiva del período destino.
    - Efectiva del período: (1 + i_dest) = (1 + i)^(meses_dest / meses_tasa)
    - Nominal anual capitalizable 'cap': i' = j/m, luego se lleva al destino.
    """
    if tipo.startswith("Nominal"):
        m = 12 / PERIODOS[cap]
        i_cap = tasa_dec / m
        meses_origen = PERIODOS[cap]
    else:
        i_cap = tasa_dec
        meses_origen = PERIODOS[periodo_tasa]
    return (1 + i_cap) ** (PERIODOS[periodo_destino] / meses_origen) - 1


def selector_tasa(key, label="Tasa (%)", default_periodo="Mensual"):
    """Widget reutilizable: valor + tipo + período/capitalización."""
    c1, c2, c3 = st.columns(3)
    with c1:
        tasa = smart_num_input(label, default_val=0.0, key=f"{key}_val", is_currency=False, is_percent=True)
    with c2:
        tipo = st.selectbox("Tipo de tasa:", TIPOS_TASA, key=f"{key}_tipo")
    with c3:
        if tipo.startswith("Nominal"):
            per = "Anual"
            cap = st.selectbox("Capitalización:", list(PERIODOS.keys()),
                               index=list(PERIODOS).index("Mensual"), key=f"{key}_cap")
        else:
            per = st.selectbox("Período de la tasa:", list(PERIODOS.keys()),
                               index=list(PERIODOS).index(default_periodo), key=f"{key}_per")
            cap = per
    return tasa / 100.0, tipo, per, cap


def cuota_anualidad(vp, i, n):
    return vp / n if i == 0 else vp * i / (1 - (1 + i) ** (-n))


def vp_anualidad(r, i, n):
    return r * n if i == 0 else r * (1 - (1 + i) ** (-n)) / i


def vf_anualidad(r, i, n):
    return r * n if i == 0 else r * ((1 + i) ** n - 1) / i


def tabla_amortizacion(vp, i, n):
    cuota = cuota_anualidad(vp, i, n)
    saldo, filas = vp, []
    for k in range(1, n + 1):
        interes = saldo * i
        amort = cuota - interes
        saldo_fin = saldo - amort
        if abs(saldo_fin) < 1e-6:
            saldo_fin = 0.0
        filas.append({"Cuota N°": k, "Saldo Inicial ($)": saldo, "Cuota ($)": cuota,
                      "Interés ($)": interes, "Amortización ($)": amort, "Saldo Final ($)": saldo_fin})
        saldo = saldo_fin
    return cuota, pd.DataFrame(filas)


def vp_gradiente_aritmetico(a, g, i, n):
    """VP de A, A+G, ..., A+(n-1)G al final de los períodos 1..n."""
    if i == 0:
        return a * n + g * n * (n - 1) / 2
    p_a = (1 - (1 + i) ** (-n)) / i
    p_g = (1 / i) * (p_a - n / (1 + i) ** n)
    return a * p_a + g * p_g


def vp_gradiente_geometrico(a1, g, i, n):
    """VP de A1, A1(1+g), ..., A1(1+g)^(n-1)."""
    if abs(i - g) < 1e-12:
        return a1 * n / (1 + i)
    return a1 * (1 - ((1 + g) / (1 + i)) ** n) / (i - g)

def presupuesto_produccion_compras(productos, meses, pct_ifd_pt, ii_mp, pct_ifd_mp, costo_mp):
    """
    productos: lista de dicts {nombre, precio, ii_pt, kg_mp, ventas: [v_1..v_n, v_{n+1}]}
    Unidades a producir = Ventas + IFD PT − II PT, con IFD PT = % × ventas del mes siguiente
    Compras MP (kg)     = MP requerida + IFD MP − II MP, con IFD MP = % × MP requerida del mes siguiente
    Supuesto para el mes n+1: producción = ventas proyectadas de ese mes (inventario de PT estable).
    """
    filas_pt, req_mp = [], [0.0] * (meses + 1)
    for prod in productos:
        ii = prod["ii_pt"]
        for m in range(meses):
            ventas = prod["ventas"][m]
            ifd = pct_ifd_pt * prod["ventas"][m + 1]
            producir = ventas + ifd - ii
            filas_pt.append({"Mes": m + 1, "Producto": prod["nombre"], "Unidades a vender": ventas,
                             "(+) IFD PT": ifd, "(−) II PT": ii, "Unidades a producir": producir,
                             "MP requerida (kg)": producir * prod["kg_mp"],
                             "Ingreso por ventas ($)": ventas * prod["precio"]})
            req_mp[m] += producir * prod["kg_mp"]
            ii = ifd
        req_mp[meses] += prod["ventas"][meses] * prod["kg_mp"]
    filas_mp, ii = [], ii_mp
    for m in range(meses):
        ifd = pct_ifd_mp * req_mp[m + 1]
        compra = req_mp[m] + ifd - ii
        filas_mp.append({"Mes": m + 1, "MP requerida (kg)": req_mp[m], "(+) IFD MP (kg)": ifd,
                         "(−) II MP (kg)": ii, "Kg a comprar": compra, "Costo unitario MP ($)": costo_mp,
                         "Costo de compras ($)": compra * costo_mp})
        ii = ifd
    return pd.DataFrame(filas_pt), pd.DataFrame(filas_mp)


def clasificar_desviacion(desv, es_ingreso):
    """Gasto/costo: real > presupuesto = Desfavorable. Ingreso: real > presupuesto = Favorable."""
    if abs(desv) < 1e-9:
        return "Neutra"
    favorable = desv > 0 if es_ingreso else desv < 0
    return "F" if favorable else "D"


def medida_sugerida(clase, es_ingreso):
    if clase == "D":
        return ("Revisar política de precios, descuentos y esfuerzo comercial." if es_ingreso else
                "Investigar causa raíz y aplicar control: renegociar, ajustar consumo o reprogramar.")
    if clase == "F":
        return ("Mantener la estrategia comercial y evaluar si la mejora es sostenible." if es_ingreso else
                "Mantener la práctica de ahorro verificando que no afecte calidad ni plazos.")
    return "Sin acción: ejecución en línea con el presupuesto."


def fila_variacion(nombre, formula, valor, es_ingreso=False):
    clase = clasificar_desviacion(valor, es_ingreso)
    return {"Variación": nombre, "Fórmula": formula, "Monto ($)": valor, "F/D": clase}


# =====================================================================
# Encabezado y navegación
# =====================================================================
st.markdown('<div class="main-header">Plataforma de Simulación e Ingeniería Financiera</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Calculadoras de matemática financiera: interés, tasas, anualidades, gradientes, presupuesto y evaluación de proyectos.</div>', unsafe_allow_html=True)

st.sidebar.title("📌 Navegación")
modulo = st.sidebar.radio(
    "Selecciona un Módulo:",
    [
        "1. Fundamentos y Decisiones",
        "2. Interés Simple y Compuesto",
        "3. Conversión de Tasas (TNA/TEA)",
        "4. Anualidades y Amortización",
        "5. Gradientes Financieros",
        "6. Presupuesto y Flujo de Caja",
        "7. Evaluación de Proyectos (VAN/TIR)",
        "8. Calculadoras Especializadas y Simuladores",
        "9. Presupuesto de Producción, Compras y Costos",
        "10. Control Presupuestario y Desviaciones",
        "11. Financiamiento y Capital de Trabajo",
        "12. Riesgo, Portafolios y Estructura de Capital",
    ],
)
st.sidebar.markdown("---")
st.sidebar.info("💡 Si el enunciado no dice *simple*, usa interés **compuesto**. "
                "La tasa siempre debe estar en la misma unidad que los períodos.")

# =====================================================================
# MÓDULO 1
# =====================================================================
if modulo == "1. Fundamentos y Decisiones":
    st.header("Fundamentos y Decisiones Financieras")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("📚 Marco Teórico Clave")
        st.markdown("""
        - **Valor del dinero en el tiempo:** un peso hoy vale más que un peso mañana (intereses, inflación, riesgo). Montos de distintos períodos no se suman sin llevarlos a una misma fecha.
        - **Costo de oportunidad:** rendimiento de la mejor alternativa sacrificada.
        - **Decisiones financieras:** inversión (en qué se usan los recursos), financiamiento (de dónde salen) y dividendos/gestión de liquidez.
        - **Liquidez vs. rentabilidad:** a mayor liquidez inmediata, menor rendimiento.
        - **Tasa nominal vs. efectiva:** la efectiva incorpora la capitalización y es la única comparable.
        """)
    with col2:
        st.subheader("🎯 Evaluador de Excedente de Caja")
        monto_dec = smart_num_input("Capital o Excedente de Caja ($):", key="m1_monto")
        tasa_dec = smart_num_input("Tasa Efectiva Mensual (%):", key="m1_tasa", is_currency=False, is_percent=True)
        plazo_dec = smart_num_input("Plazo en Meses:", key="m1_plazo", is_currency=False)
        if monto_dec > 0 and tasa_dec > 0 and plazo_dec > 0:
            vf_dec = monto_dec * (1 + tasa_dec / 100.0) ** plazo_dec
            st.success(f"• **Valor Futuro Proyectado:** **{fmt_currency(vf_dec)}**")
            st.info(f"• **Intereses Generados:** **{fmt_currency(vf_dec - monto_dec)}**")
            mostrar_tabla(tabla_capitalizacion(monto_dec, tasa_dec / 100.0, plazo_dec).rename(columns={"Período": "Mes"}),
                          "excedente_caja.xlsx", "Capitalización")
        else:
            st.info("Ingresa monto, tasa y plazo mayores a cero.")

# =====================================================================
# MÓDULO 2
# =====================================================================
elif modulo == "2. Interés Simple y Compuesto":
    st.header("Interés Simple e Interés Compuesto")
    st.caption("Cuatro variables (VP, VF, i, n): conociendo tres se despeja la cuarta. "
               "La tasa y el plazo deben estar en la misma unidad de tiempo.")

    regimen = st.radio("Régimen:", ["Interés Compuesto", "Interés Simple"], horizontal=True, key="m2_reg")
    incog = st.selectbox("¿Qué quieres calcular?", ["Valor Futuro (VF)", "Valor Presente (VP)",
                                                     "Tasa del período (i)", "Plazo (n)"], key="m2_incog")
    c1, c2, c3 = st.columns(3)
    vp = vf = i = n = 0.0
    with c1:
        if incog != "Valor Presente (VP)":
            vp = smart_num_input("Valor Presente (VP $):", key="m2_vp")
        if incog != "Valor Futuro (VF)":
            vf = smart_num_input("Valor Futuro (VF $):", key="m2_vf")
    with c2:
        if incog != "Tasa del período (i)":
            i = smart_num_input("Tasa del período (%):", key="m2_tasa", is_currency=False, is_percent=True) / 100.0
    with c3:
        if incog != "Plazo (n)":
            n = smart_num_input("Plazo (n períodos, admite decimales):", key="m2_n", is_currency=False)

    simple = regimen == "Interés Simple"
    res = None
    datos_tabla = None
    try:
        if incog == "Valor Futuro (VF)" and vp > 0 and n > 0:
            res = vp * (1 + i * n) if simple else vp * (1 + i) ** n
            st.success(f"**VF = {fmt_currency(res)}** · Intereses: {fmt_currency(res - vp)}")
            datos_tabla = (vp, i, n)
            st.code("VF = VP·(1 + i·n)" if simple else "VF = VP·(1 + i)^n   |   Excel: =VF(i; n; ; -VP)")
        elif incog == "Valor Presente (VP)" and vf > 0 and n > 0:
            res = vf / (1 + i * n) if simple else vf / (1 + i) ** n
            st.success(f"**VP = {fmt_currency(res)}**")
            datos_tabla = (res, i, n)
            st.code("VP = VF / (1 + i·n)" if simple else "VP = VF / (1 + i)^n   |   Excel: =VA(i; n; ; -VF)")
        elif incog == "Tasa del período (i)" and vp > 0 and vf > 0 and n > 0:
            if vf <= vp:
                raise ValueError
            res = (vf / vp - 1) / n if simple else (vf / vp) ** (1 / n) - 1
            st.success(f"**i = {fmt_tasa(res)}** por período")
            datos_tabla = (vp, res, n)
            st.code("i = (VF/VP − 1) / n" if simple else "i = (VF/VP)^(1/n) − 1   |   Excel: =TASA(n; ; -VP; VF)")
        elif incog == "Plazo (n)" and vp > 0 and vf > 0 and i > 0:
            res = (vf / vp - 1) / i if simple else math.log(vf / vp) / math.log(1 + i)
            if res <= 0:
                raise ValueError
            st.success(f"**n = {fmt_num(res, 4)} períodos**")
            datos_tabla = (vp, i, res)
            st.code("n = (VF/VP − 1) / i" if simple else "n = [log(VF) − log(VP)] / log(1 + i)   |   Excel: =NPER(i; ; -VP; VF)")
        else:
            st.info("Completa los tres datos conocidos (mayores a cero).")
    except (ValueError, ZeroDivisionError):
        st.error("Datos inconsistentes (por ejemplo, VF menor o igual que VP al despejar tasa o plazo).")
    if datos_tabla and datos_tabla[2] <= 600:
        mostrar_tabla(tabla_capitalizacion(*datos_tabla, simple=simple),
                      f"interes_{'simple' if simple else 'compuesto'}.xlsx", "Capitalización")

    st.markdown("---")
    st.subheader("📈 Comparación gráfica simple vs. compuesto")
    g1, g2, g3 = st.columns(3)
    with g1:
        vp_g = smart_num_input("Capital (VP $):", key="m2g_vp")
    with g2:
        i_g = smart_num_input("Tasa del período (%):", key="m2g_i", is_currency=False, is_percent=True) / 100.0
    with g3:
        n_g = smart_num_input("Períodos:", key="m2g_n", is_currency=False)
    if vp_g > 0 and n_g > 0:
        n_int = int(math.ceil(n_g))
        df_m2 = pd.DataFrame({
            "Período": range(0, n_int + 1),
            "Interés Simple ($)": [vp_g * (1 + i_g * t) for t in range(0, n_int + 1)],
            "Interés Compuesto ($)": [vp_g * (1 + i_g) ** t for t in range(0, n_int + 1)],
        })
        vf_s, vf_c = vp_g * (1 + i_g * n_g), vp_g * (1 + i_g) ** n_g
        m1, m2, m3 = st.columns(3)
        m1.metric("VF Simple", fmt_currency(vf_s))
        m2.metric("VF Compuesto", fmt_currency(vf_c))
        m3.metric("Diferencia por capitalización", fmt_currency(vf_c - vf_s))
        st.line_chart(df_m2.set_index("Período"))
        df_m2["Diferencia ($)"] = df_m2["Interés Compuesto ($)"] - df_m2["Interés Simple ($)"]
        mostrar_tabla(df_m2, "simple_vs_compuesto.xlsx", "Comparación", "Tabla comparativa por período")

# =====================================================================
# MÓDULO 3
# =====================================================================
elif modulo == "3. Conversión de Tasas (TNA/TEA)":
    st.header("Conversión y Comparación de Tasas")
    st.latex(r"1 + TE = (1 + i')^{n} \qquad i' = \frac{TN}{m}")

    st.subheader("🔄 Conversor universal")
    tasa, tipo, per, cap = selector_tasa("m3")
    destino = st.selectbox("Convertir a tasa efectiva:", list(PERIODOS.keys()),
                           index=list(PERIODOS).index("Anual"), key="m3_dest")
    if tasa > 0:
        res = tasa_a_periodo(tasa, tipo, per, cap, destino)
        if tipo.startswith("Nominal"):
            st.write(f"• Tasa del período de capitalización ({cap.lower()}): **{fmt_tasa(tasa / (12 / PERIODOS[cap]))}**")
        st.metric(f"Tasa efectiva {destino.lower()}", pct(res, 4))
        st.caption(f"Decimal: {res:.6f}".replace(".", ","))
        df_eq = pd.DataFrame([{"Período": p, "Meses del período": PERIODOS[p],
                               "Tasa efectiva equivalente (%)": tasa_a_periodo(tasa, tipo, per, cap, p),
                               "Tasa nominal anual equivalente (%)": tasa_a_periodo(tasa, tipo, per, cap, p) * 12 / PERIODOS[p]}
                              for p in PERIODOS])
        mostrar_tabla(df_eq, "tasas_equivalentes.xlsx", "Equivalencias", "Tabla de tasas equivalentes")

    st.markdown("---")
    st.subheader("⚖️ Comparador de dos alternativas")
    st.caption("Ambas se llevan a tasa efectiva anual (TEA).")
    st.markdown("**Alternativa A**")
    ta, tpa, pa, ca = selector_tasa("m3a")
    st.markdown("**Alternativa B**")
    tb, tpb, pb, cb = selector_tasa("m3b")
    objetivo = st.radio("Se trata de:", ["Crédito (conviene la menor)", "Inversión (conviene la mayor)"],
                        horizontal=True, key="m3_obj")
    if ta > 0 and tb > 0:
        tea_a = tasa_a_periodo(ta, tpa, pa, ca, "Anual")
        tea_b = tasa_a_periodo(tb, tpb, pb, cb, "Anual")
        st.write(f"• **TEA A:** {fmt_tasa(tea_a)}")
        st.write(f"• **TEA B:** {fmt_tasa(tea_b)}")
        mejor = ("A" if tea_a < tea_b else "B") if objetivo.startswith("Crédito") else ("A" if tea_a > tea_b else "B")
        if abs(tea_a - tea_b) < 1e-12:
            st.info("Ambas alternativas son equivalentes.")
        else:
            st.success(f"Conviene la **Alternativa {mejor}** · diferencia: {fmt_num(abs(tea_a - tea_b)*100, 4)} puntos porcentuales")
        df_cmp = pd.DataFrame([
            {"Alternativa": "A", "Tasa ingresada (%)": ta, "Tipo": tpa, "Período / capitalización": ca,
             "TEM (%)": tasa_a_periodo(ta, tpa, pa, ca, "Mensual"), "TEA (%)": tea_a},
            {"Alternativa": "B", "Tasa ingresada (%)": tb, "Tipo": tpb, "Período / capitalización": cb,
             "TEM (%)": tasa_a_periodo(tb, tpb, pb, cb, "Mensual"), "TEA (%)": tea_b}])
        mostrar_tabla(df_cmp, "comparacion_tasas.xlsx", "Comparación", "Tabla comparativa")

# =====================================================================
# MÓDULO 4
# =====================================================================
elif modulo == "4. Anualidades y Amortización":
    st.header("Anualidades y Tablas de Amortización")
    tab1, tab2 = st.tabs(["💳 Crédito, cuota y tabla de desarrollo", "📐 VP / VF de anualidades"])

    with tab1:
        st.caption("Si la tasa no está en la periodicidad de las cuotas, se convierte automáticamente "
                   "(p. ej. cuotas mensuales con tasa cuatrimestral, o cuotas anuales con tasa semestral).")
        a1, a2, a3 = st.columns(3)
        with a1:
            vp_m4 = smart_num_input("Monto del Crédito (VP $):", key="m4_vp")
        with a2:
            n_m4 = smart_num_input("Número de cuotas (n):", key="m4_n", is_currency=False)
        with a3:
            per_cuota = st.selectbox("Periodicidad de las cuotas:", list(PERIODOS.keys()),
                                     index=list(PERIODOS).index("Mensual"), key="m4_percuota")
        tasa, tipo, per, cap = selector_tasa("m4")

        if vp_m4 > 0 and tasa > 0 and n_m4 > 0:
            n_int = int(n_m4)
            i_c = tasa_a_periodo(tasa, tipo, per, cap, per_cuota)
            cuota, df_amort = tabla_amortizacion(vp_m4, i_c, n_int)
            st.write(f"• **Tasa efectiva {per_cuota.lower()} aplicada:** {fmt_tasa(i_c)}")
            m1, m2, m3 = st.columns(3)
            m1.metric("Cuota (R)", fmt_currency(cuota))
            m2.metric("Total pagado (R·n)", fmt_currency(cuota * n_int))
            m3.metric("Intereses totales (R·n − VP)", fmt_currency(cuota * n_int - vp_m4))
            st.code("R = VP · i / (1 − (1 + i)^−n)   |   Excel: =PAGO(i; n; -VP)")

            k = int(smart_num_input("Consultar cuota N° k:", key="m4_k", is_currency=False))
            if 1 <= k <= n_int:
                fila = df_amort.iloc[k - 1]
                q1, q2, q3 = st.columns(3)
                q1.metric(f"Interés cuota {k}", fmt_currency(fila["Interés ($)"]))
                q2.metric(f"Amortización (capital) cuota {k}", fmt_currency(fila["Amortización ($)"]))
                q3.metric(f"Saldo tras pagar cuota {k}", fmt_currency(fila["Saldo Final ($)"]))
            elif k > n_int:
                st.warning("k no puede superar el número de cuotas.")

            mostrar_tabla(df_amort, "tabla_amortizacion.xlsx", "Amortización", "Tabla de desarrollo (amortización)")
        else:
            st.info("Ingresa monto, número de cuotas y tasa.")

    with tab2:
        b1, b2, b3 = st.columns(3)
        with b1:
            r_v = smart_num_input("Renta o cuota periódica (R $):", key="m4b_r")
        with b2:
            i_v = smart_num_input("Tasa efectiva del período (%):", key="m4b_i", is_currency=False, is_percent=True) / 100.0
        with b3:
            n_v = int(smart_num_input("Número de pagos (n):", key="m4b_n", is_currency=False))
        tipo_a = st.selectbox("Tipo de anualidad:", ["Vencida u ordinaria", "Anticipada", "Diferida (vencida)"],
                              key="m4b_tipo")
        k_dif = 0
        if tipo_a.startswith("Diferida"):
            k_dif = int(smart_num_input("Períodos de diferimiento (k):", key="m4b_k", is_currency=False,
                                        help_text="Los pagos comienzan al final del período k+1"))
        if r_v > 0 and n_v > 0:
            vp_o, vf_o = vp_anualidad(r_v, i_v, n_v), vf_anualidad(r_v, i_v, n_v)
            if tipo_a == "Anticipada":
                vp_r, vf_r = vp_o * (1 + i_v), vf_o * (1 + i_v)
                st.code("VP = R·[1 − (1+i)^−n]/i · (1+i)     VF = R·[(1+i)^n − 1]/i · (1+i)")
            elif tipo_a.startswith("Diferida"):
                vp_r, vf_r = vp_o / (1 + i_v) ** k_dif, vf_o
                st.code("VP = R·[1 − (1+i)^−n]/i · (1+i)^−k     (el VF al último pago no cambia)")
            else:
                vp_r, vf_r = vp_o, vf_o
                st.code("VP = R·[1 − (1+i)^−n]/i     VF = R·[(1+i)^n − 1]/i")
            c1, c2 = st.columns(2)
            c1.metric("Valor Presente (t = 0)", fmt_currency(vp_r))
            c2.metric("Valor Futuro (al último pago)" if tipo_a != "Anticipada" else "Valor Futuro (fin del período n)",
                      fmt_currency(vf_r))
            if tipo_a == "Anticipada":
                pagos, horizonte = [(t, r_v) for t in range(0, n_v)], n_v
            elif tipo_a.startswith("Diferida"):
                pagos, horizonte = [(k_dif + t, r_v) for t in range(1, n_v + 1)], k_dif + n_v
            else:
                pagos, horizonte = [(t, r_v) for t in range(1, n_v + 1)], n_v
            df_an = tabla_flujos(pagos, i_v, horizonte)
            saldo, saldos = 0.0, []
            for per_t in range(0, horizonte + 1):
                saldo = saldo * (1 + i_v) + sum(m for p_, m in pagos if p_ == per_t)
                saldos.append({"Período": per_t, "Saldo acumulado del fondo ($)": saldo})
            df_an = df_an.merge(pd.DataFrame(saldos), on="Período", how="left")
            mostrar_tabla(df_an, "anualidad.xlsx", "Anualidad", "Tabla de desarrollo de la anualidad")

# =====================================================================
# MÓDULO 5
# =====================================================================
elif modulo == "5. Gradientes Financieros":
    st.header("Gradientes Financieros (Series Variables)")
    st.latex(r"VP_{arit} = A\frac{1-(1+i)^{-n}}{i} + \frac{G}{i}\left[\frac{1-(1+i)^{-n}}{i} - \frac{n}{(1+i)^{n}}\right]")
    st.latex(r"VP_{geom} = A_1\,\frac{1-\left(\frac{1+g}{1+i}\right)^{n}}{i-g}\quad (i\neq g),\qquad VP=\frac{nA_1}{1+i}\quad (i=g)")

    tipo_g = st.radio("Tipo de gradiente:", ["Aritmético (+G constante)", "Geométrico (+g % constante)"],
                      horizontal=True, key="m5_tipo")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        a_base = smart_num_input("Primer flujo (A o A₁ $):", key="m5_base")
    with c2:
        if tipo_g.startswith("Aritmético"):
            grad = smart_num_input("Gradiente G ($, negativo si decrece):", key="m5_g")
        else:
            grad = smart_num_input("Crecimiento g (%):", key="m5_gpct", is_currency=False, is_percent=True) / 100.0
    with c3:
        i_g = smart_num_input("Tasa efectiva del período (%):", key="m5_i", is_currency=False, is_percent=True) / 100.0
    with c4:
        n_g = int(smart_num_input("Número de flujos (n):", key="m5_n", is_currency=False))
    k_g = int(smart_num_input("Diferimiento: el primer flujo ocurre al final del período k+1 (k):",
                              key="m5_k", is_currency=False))

    if a_base != 0 and n_g > 0:
        if tipo_g.startswith("Aritmético"):
            flujos = [a_base + (t - 1) * grad for t in range(1, n_g + 1)]
            vp_serie = vp_gradiente_aritmetico(a_base, grad, i_g, n_g)
        else:
            flujos = [a_base * (1 + grad) ** (t - 1) for t in range(1, n_g + 1)]
            vp_serie = vp_gradiente_geometrico(a_base, grad, i_g, n_g)
        vp_hoy = vp_serie / (1 + i_g) ** k_g
        vf_fin = vp_serie * (1 + i_g) ** n_g
        m1, m2, m3 = st.columns(3)
        m1.metric("VP de la serie (t = k)" if k_g else "VP (t = 0)", fmt_currency(vp_serie))
        m2.metric("VP hoy (t = 0)", fmt_currency(vp_hoy))
        m3.metric("VF al último flujo", fmt_currency(vf_fin))
        st.write(f"• Último flujo de la serie: **{fmt_currency(flujos[-1])}** · Suma nominal: {fmt_currency(sum(flujos))}")

        if tipo_g.startswith("Geométrico") and i_g > grad:
            st.caption(f"Perpetuidad creciente (si n → ∞): VP = A₁/(i − g) = {fmt_currency(a_base / (i_g - grad))}")

        df_g = tabla_flujos([(k_g + t, f) for t, f in enumerate(flujos, 1)], i_g, k_g + n_g)
        df_g.insert(2, "Variación vs. anterior ($)", df_g["Flujo ($)"].diff().fillna(0.0))
        st.bar_chart(df_g.set_index("Período")[["Flujo ($)", "VP del flujo ($)"]])
        mostrar_tabla(df_g, "gradiente.xlsx", "Gradiente", "Tabla de desarrollo del gradiente")
    else:
        st.info("Ingresa el primer flujo y el número de flujos.")

# =====================================================================
# MÓDULO 6
# =====================================================================
elif modulo == "6. Presupuesto y Flujo de Caja":
    st.header("Presupuesto y Control de Caja Operacional")
    st.subheader("📊 Simulador de presupuesto mensual a 12 meses con inflación")
    pc1, pc2, pc3, pc4 = st.columns(4)
    with pc1:
        v_base = smart_num_input("Ventas Mes 1 ($):", key="m6_vbase")
    with pc2:
        g_ventas = smart_num_input("Crecimiento ventas mensual (%):", key="m6_gventas", is_currency=False, is_percent=True)
    with pc3:
        inf_m = smart_num_input("Inflación costos mensual (%):", key="m6_inf", is_currency=False, is_percent=True)
    with pc4:
        caja_ini = smart_num_input("Caja inicial ($):", key="m6_caja")
    pc5, pc6, pc7 = st.columns(3)
    with pc5:
        pct_cv = smart_num_input("Costo variable (% de ventas, mes 1):", key="m6_pcv",
                                 is_currency=False, is_percent=True)
    with pc6:
        gf_base = smart_num_input("Gastos fijos mes 1 ($):", key="m6_gf")
    with pc7:
        imp = smart_num_input("Impuesto sobre utilidad (%):", key="m6_imp",
                              is_currency=False, is_percent=True)

    if v_base > 0:
        p_data, caja_acum = [], caja_ini
        for m in range(1, 13):
            v_m = v_base * (1 + g_ventas / 100.0) ** (m - 1)
            c_m = v_m * (pct_cv / 100.0) * (1 + inf_m / 100.0) ** (m - 1)
            f_m = gf_base * (1 + inf_m / 100.0) ** (m - 1)
            r_op = v_m - c_m - f_m
            r_neto = r_op - max(0.0, r_op) * imp / 100.0
            caja_acum += r_neto
            p_data.append({"Mes": f"Mes {m}", "Ventas ($)": v_m, "Costos variables ($)": c_m,
                           "Gastos fijos ($)": f_m, "Resultado operacional ($)": r_op,
                           "Resultado neto ($)": r_neto, "Caja acumulada ($)": caja_acum})
        df_pres = pd.DataFrame(p_data)
        df_pres["Mes"] = pd.Categorical(df_pres["Mes"], categories=[f"Mes {i}" for i in range(1, 13)], ordered=True)

        tot_neto = df_pres["Resultado neto ($)"].sum()
        (st.success if tot_neto >= 0 else st.error)(f"Resultado neto anual: **{fmt_currency(tot_neto)}**")
        df_x = df_pres.astype({"Mes": str})
        df_x.insert(5, "Margen bruto ($)", df_x["Ventas ($)"] - df_x["Costos variables ($)"])
        df_x.insert(7, "Impuesto ($)", df_x["Resultado operacional ($)"] - df_x["Resultado neto ($)"])
        mostrar_tabla(df_x, "presupuesto_12m.xlsx", "Presupuesto", "Presupuesto mensual")
        st.caption("Simplificación: el resultado neto se usa como proxy del flujo de caja "
                   "(no separa depreciación ni desfases de cobro/pago).")
        st.bar_chart(df_pres.set_index("Mes")[["Ventas ($)", "Costos variables ($)", "Gastos fijos ($)"]])
        st.line_chart(df_pres.set_index("Mes")[["Caja acumulada ($)"]])
    else:
        st.info("Ingresa las ventas del mes 1 para generar el presupuesto.")

# =====================================================================
# MÓDULO 7
# =====================================================================
elif modulo == "7. Evaluación de Proyectos (VAN/TIR)":
    st.header("Evaluación Financiera de Proyectos")
    st.subheader("🎯 Punto de equilibrio operacional")
    eq1, eq2, eq3 = st.columns(3)
    with eq1:
        cf_val = smart_num_input("Costos fijos totales ($):", key="m7_cf")
    with eq2:
        p_val = smart_num_input("Precio unitario ($):", key="m7_p")
    with eq3:
        cv_val = smart_num_input("Costo variable unitario ($):", key="m7_cv")
    if cf_val > 0 and p_val > cv_val:
        q_eq = cf_val / (p_val - cv_val)
        st.success(f"• **Punto de equilibrio:** **{fmt_num(q_eq)} unidades** · Ingreso: **{fmt_currency(q_eq * p_val)}**")
    else:
        st.info("Ingresa costos fijos, precio y costo variable (precio > costo variable).")

    st.markdown("---")
    st.subheader("💰 VAN y TIR")
    inv_ini = smart_num_input("Inversión inicial ($):", key="m7_inv")
    tmar_val = smart_num_input("TMAR / tasa de descuento efectiva por período (%):", key="m7_tmar",
                               is_currency=False, is_percent=True)
    n_fl = int(smart_num_input("Número de períodos con flujo (1 a 30):", key="m7_nfl", is_currency=False))
    n_fl = max(0, min(n_fl, 30))
    flujos = []
    if n_fl == 0:
        st.info("Indica cuántos períodos tienen flujo.")
    cols = st.columns(5)
    for idx in range(n_fl):
        with cols[idx % 5]:
            flujos.append(smart_num_input(f"Flujo período {idx+1} ($):", key=f"m7_f_{idx}"))

    if inv_ini > 0 and tmar_val > 0 and any(f != 0 for f in flujos):
        tmar_dec = tmar_val / 100.0
        van_val = npf.npv(tmar_dec, [-inv_ini] + flujos)
        tir_val = npf.irr([-inv_ini] + flujos)
        c1, c2 = st.columns(2)
        c1.metric("VAN", fmt_currency(van_val), delta="Viable" if van_val > 0 else "-No viable")
        if tir_val is None or math.isnan(tir_val):
            c2.metric("TIR", "No definida")
        else:
            c2.metric("TIR", pct(tir_val, 2), delta="TIR > TMAR" if tir_val > tmar_dec else "-TIR < TMAR")
        df_v = tabla_flujos([(0, -inv_ini)] + [(t, f) for t, f in enumerate(flujos, 1)], tmar_dec, n_fl)
        df_v = df_v.drop(columns=[c for c in df_v.columns if c.startswith("VF del flujo")])
        df_v["Flujo acumulado ($)"] = df_v["Flujo ($)"].cumsum()
        mostrar_tabla(df_v, "van_tir.xlsx", "VAN", "Tabla de flujos descontados (VP acumulado = VAN parcial)")
        rec = df_v[df_v["VP acumulado ($)"] >= 0]
        if not rec.empty:
            st.caption(f"Recuperación descontada de la inversión en el período {int(rec['Período'].iloc[0])}.")
        st.caption("Tip: los flujos con gradiente pueden generarse en el Módulo 5.")

# =====================================================================
# MÓDULO 8
# =====================================================================
elif modulo == "8. Calculadoras Especializadas y Simuladores":
    st.header("Calculadoras Especializadas")
    herramientas = [
        "I. Desglose de Interés y Amortización para Cuota k con Convertidor",
        "II. Valor Futuro con Interés Compuesto (Plazos Enteros y Fraccionados)",
        "III. Valor Futuro de Anualidades y Fondos de Ahorro",
        "IV. Valuación de Flujos Múltiples e Irregulares (VP y VF)",
        "V. Despeje de Plazo Requerido (n) y Tasa Implícita",
        "VI. Conversión Avanzada de Tasas Nominales/Efectivas",
        "VII. Valor Presente (VP) de Pagos Futuros Específicos Discretos",
        "VIII. Valor Futuro (VF) de Depósitos Proyectados Discretos (Tasas Variables)",
        "IX. Comparador de Ofertas Bancarias a Plazo Fijo (Múltiples Bancos y Tasas)",
        "X. Crédito Comercial / Bienes de Capital",
        "XI. Tasa Implícita Anual para Créditos o Inversiones de Pago Único",
        "XII. Valor Presente de Pago Único / Descuento (4 Decimales)",
        "XIII. Calculadora Universal de Cuotas e Intereses de Préstamos (4 Decimales)",
        "XIV. Calculadora de Costo Financiero Total (CFT) y Comisiones",
    ]
    h_sel = st.selectbox("Selecciona la herramienta:", herramientas)

    # ---------------- I ----------------
    if h_sel.startswith("I. "):
        st.subheader("I. Desglose de interés y amortización para la cuota k")
        c1, c2, c3 = st.columns(3)
        with c1:
            vp_h1 = smart_num_input("Monto del préstamo ($):", key="h1_vp")
        with c2:
            n_h1 = int(smart_num_input("Número de cuotas (n):", key="h1_n", is_currency=False))
        with c3:
            k_h1 = int(smart_num_input("Cuota a consultar (k):", key="h1_k", is_currency=False))
        per_c = st.selectbox("Periodicidad de las cuotas:", list(PERIODOS.keys()),
                             index=list(PERIODOS).index("Mensual"), key="h1_percuota")
        tasa, tipo, per, cap = selector_tasa("h1")
        if k_h1 > n_h1 > 0:
            st.warning("La cuota k no puede ser mayor que n.")
        elif vp_h1 > 0 and tasa > 0 and n_h1 > 0 and k_h1 > 0:
            i_c = tasa_a_periodo(tasa, tipo, per, cap, per_c)
            pmt, df = tabla_amortizacion(vp_h1, i_c, n_h1)
            f = df.iloc[k_h1 - 1]
            st.write(f"• Tasa efectiva {per_c.lower()} aplicada: **{fmt_tasa(i_c)}**")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Cuota (R)", fmt_currency(pmt))
            m2.metric(f"Interés cuota {k_h1}", fmt_currency(f["Interés ($)"]))
            m3.metric(f"Amortización cuota {k_h1}", fmt_currency(f["Amortización ($)"]))
            m4.metric(f"Saldo tras cuota {k_h1}", fmt_currency(f["Saldo Final ($)"]))
            mostrar_tabla(df, "cuota_k_amortizacion.xlsx", "Amortización", "Tabla de desarrollo (amortización)")
        else:
            st.info("Ingresa los datos del préstamo.")

    # ---------------- II ----------------
    elif h_sel.startswith("II. "):
        st.subheader("II. Valor futuro con interés compuesto")
        c1, c2, c3 = st.columns(3)
        with c1:
            vp_h2 = smart_num_input("Capital inicial (VP $):", key="h2_vp")
        with c2:
            tasa_h2 = smart_num_input("Tasa efectiva anual (%):", key="h2_tasa", is_currency=False, is_percent=True)
        with c3:
            meses_h2 = smart_num_input("Plazo en meses:", key="h2_meses", is_currency=False)
        if vp_h2 > 0 and tasa_h2 > 0 and meses_h2 > 0:
            vf_h2 = vp_h2 * (1 + tasa_h2 / 100.0) ** (meses_h2 / 12.0)
            st.success(f"• **Valor futuro:** **{fmt_currency(vf_h2)}** · intereses {fmt_currency(vf_h2 - vp_h2)}")
            tem_h2 = (1 + tasa_h2 / 100.0) ** (1 / 12.0) - 1
            st.caption(f"TEM equivalente: {fmt_tasa(tem_h2)}")
            mostrar_tabla(tabla_capitalizacion(vp_h2, tem_h2, meses_h2).rename(columns={"Período": "Mes"}),
                          "vf_compuesto.xlsx", "Capitalización")

    # ---------------- III ----------------
    elif h_sel.startswith("III. "):
        st.subheader("III. Valor futuro de anualidades y fondos de ahorro")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            r_h3 = smart_num_input("Aporte periódico (R $):", key="h3_r")
        with c2:
            tasa_h3 = smart_num_input("Tasa efectiva del período (%):", key="h3_tasa", is_currency=False, is_percent=True)
        with c3:
            n_h3 = int(smart_num_input("Número de períodos (n):", key="h3_n", is_currency=False))
        with c4:
            tipo_h3 = st.selectbox("Modalidad:", ["Vencida (fin de período)", "Anticipada (inicio de período)"], key="h3_tipo")
        if r_h3 > 0 and tasa_h3 > 0 and n_h3 > 0:
            i_dec = tasa_h3 / 100.0
            vf_h3 = vf_anualidad(r_h3, i_dec, n_h3) * ((1 + i_dec) if "Anticipada" in tipo_h3 else 1)
            st.success(f"• **Valor futuro acumulado:** **{fmt_currency(vf_h3)}** · aportado {fmt_currency(r_h3 * n_h3)}")
            antic = "Anticipada" in tipo_h3
            saldo, filas = 0.0, []
            for t in range(1, n_h3 + 1):
                ini = saldo + (r_h3 if antic else 0.0)
                interes = ini * i_dec
                fin = ini + interes + (0.0 if antic else r_h3)
                filas.append({"Período": t, "Saldo inicial ($)": saldo, "Aporte ($)": r_h3,
                              "Interés ganado ($)": interes, "Saldo final ($)": fin,
                              "Total aportado ($)": r_h3 * t, "Intereses acumulados ($)": fin - r_h3 * t})
                saldo = fin
            mostrar_tabla(pd.DataFrame(filas), "fondo_ahorro.xlsx", "Fondo", "Tabla de desarrollo del fondo")

    # ---------------- IV ----------------
    elif h_sel.startswith("IV. "):
        st.subheader("IV. Flujos múltiples consecutivos (períodos 1..N)")
        c1, c2 = st.columns(2)
        with c1:
            tasa_h4 = smart_num_input("Tasa efectiva del período (%):", key="h4_tasa", is_currency=False, is_percent=True)
        with c2:
            n_cant = int(smart_num_input("Cantidad de flujos:", key="h4_cant", is_currency=False))
        if n_cant > 0 and tasa_h4 > 0:
            flujos_h4 = []
            f_cols = st.columns(min(n_cant, 5))
            for idx in range(n_cant):
                with f_cols[idx % 5]:
                    flujos_h4.append(smart_num_input(f"Flujo período {idx+1} ($):", key=f"h4_f_{idx}"))
            r_dec = tasa_h4 / 100.0
            vp_tot = sum(f / (1 + r_dec) ** (idx + 1) for idx, f in enumerate(flujos_h4))
            st.metric("Valor presente (t = 0)", fmt_currency(vp_tot))
            st.metric(f"Valor futuro (t = {n_cant})", fmt_currency(vp_tot * (1 + r_dec) ** n_cant))
            mostrar_tabla(tabla_flujos([(t, f) for t, f in enumerate(flujos_h4, 1)], r_dec, n_cant),
                          "flujos_multiples.xlsx", "Flujos", "Tabla de flujos")
            st.caption("Para flujos en meses no consecutivos usa las herramientas VII (VP) y VIII (VF).")

    # ---------------- V ----------------
    elif h_sel.startswith("V. "):
        st.subheader("V. Despeje de plazo (n) y tasa implícita — interés compuesto")
        c1, c2 = st.columns(2)
        with c1:
            vp_h5 = smart_num_input("Capital inicial (VP $):", key="h5_vp")
        with c2:
            vf_h5 = smart_num_input("Meta de capital (VF $):", key="h5_vf")
        c3, c4 = st.columns(2)
        with c3:
            tasa_h5 = smart_num_input("Tasa efectiva anual (%) → calcula plazo:", key="h5_tasa",
                                      is_currency=False, is_percent=True)
        with c4:
            plazo_h5 = smart_num_input("Plazo en años → calcula tasa:", key="h5_plazo", is_currency=False)
        if vp_h5 > 0 and vf_h5 > vp_h5:
            if tasa_h5 > 0:
                n_anos = math.log(vf_h5 / vp_h5) / math.log(1 + tasa_h5 / 100.0)
                st.success(f"• **Plazo requerido:** **{fmt_num(n_anos, 4)} años** ({fmt_num(n_anos * 12, 2)} meses)")
                if n_anos <= 600:
                    mostrar_tabla(tabla_capitalizacion(vp_h5, tasa_h5 / 100.0, n_anos).rename(columns={"Período": "Año"}),
                                  "plazo_requerido.xlsx", "Plazo", "Tabla de crecimiento hasta la meta")
            if plazo_h5 > 0:
                i_impl = (vf_h5 / vp_h5) ** (1.0 / plazo_h5) - 1.0
                st.success(f"• **Tasa efectiva anual implícita:** **{fmt_tasa(i_impl)}**")
                if plazo_h5 <= 600:
                    mostrar_tabla(tabla_capitalizacion(vp_h5, i_impl, plazo_h5).rename(columns={"Período": "Año"}),
                                  "tasa_implicita.xlsx", "Tasa", "Tabla de crecimiento con la tasa implícita")

    # ---------------- VI ----------------
    elif h_sel.startswith("VI. "):
        st.subheader("VI. Conversión de tasa nominal (frecuencia libre) a TEA")
        c1, c2 = st.columns(2)
        with c1:
            tna_h6 = smart_num_input("Tasa nominal anual (%):", key="h6_tna", is_currency=False, is_percent=True)
        with c2:
            m_h6 = smart_num_input("Capitalizaciones por año (m):", key="h6_m", is_currency=False)
        if tna_h6 > 0 and m_h6 > 0:
            i_per = tna_h6 / 100.0 / m_h6
            st.write(f"• Tasa del período: **{fmt_tasa(i_per)}**")
            st.metric("TEA", pct(((1 + i_per) ** m_h6 - 1), 4))
            tea_h6 = (1 + i_per) ** m_h6 - 1
            df6 = pd.DataFrame([{"Período": p, "Tasa efectiva equivalente (%)": (1 + tea_h6) ** (PERIODOS[p] / 12) - 1}
                                for p in PERIODOS])
            mostrar_tabla(df6, "conversion_nominal.xlsx", "Conversión", "Tabla de tasas equivalentes")

    # ---------------- VII ----------------
    elif h_sel.startswith("VII. "):
        st.subheader("VII. Valor presente de pagos en meses específicos")
        c1, c2 = st.columns(2)
        with c1:
            tasa_h7 = smart_num_input("Tasa efectiva mensual (%):", key="h7_tasa", is_currency=False, is_percent=True)
        with c2:
            n_cant = int(smart_num_input("Cantidad de pagos:", key="h7_cant", is_currency=False))
        if n_cant > 0 and tasa_h7 > 0:
            pagos = []
            for idx in range(n_cant):
                cm, cv = st.columns(2)
                with cm:
                    m_pago = int(smart_num_input(f"Mes del pago #{idx+1}:", key=f"h7_m_{idx}", is_currency=False))
                with cv:
                    v_pago = smart_num_input(f"Monto pago #{idx+1} ($):", key=f"h7_v_{idx}")
                pagos.append((m_pago, v_pago))
            r_dec = tasa_h7 / 100.0
            vp_tot = sum(v / (1 + r_dec) ** m for m, v in pagos if m >= 0)
            st.success(f"• **Valor presente consolidado (t = 0):** **{fmt_currency(vp_tot)}**")
            validos = sorted([(m, v) for m, v in pagos if m >= 0 and v != 0])
            if validos:
                df7 = tabla_flujos(validos, r_dec)
                mostrar_tabla(df7.rename(columns={"Período": "Mes"}), "vp_pagos.xlsx", "VP", "Tabla de pagos descontados")

    # ---------------- VIII ----------------
    elif h_sel.startswith("VIII. "):
        st.subheader("VIII. Valor futuro de depósitos discretos con cambio de tasa")
        c1, c2, c3 = st.columns(3)
        with c1:
            N_int = int(smart_num_input("Horizonte total en meses (N):", key="h8_horizonte", is_currency=False))
        with c2:
            tasa_ini = smart_num_input("Tasa inicial mensual (%):", key="h8_tasa_ini", is_currency=False, is_percent=True)
        with c3:
            modo = st.selectbox("Momento del depósito:", ["Fin del mes (vencido)", "Inicio del mes (anticipado)"], key="h8_modo")
        c4, c5 = st.columns(2)
        with c4:
            m_camb = int(smart_num_input("Mes desde el cual rige la nueva tasa:", key="h8_mcamb", is_currency=False))
        with c5:
            tasa_new = smart_num_input("Nueva tasa mensual (%):", key="h8_tnueva", is_currency=False, is_percent=True)
        n_deps = int(smart_num_input("Cantidad de depósitos:", key="h8_cdeps", is_currency=False))

        if N_int > 0 and tasa_ini > 0 and n_deps > 0:
            deps = {}
            d_cols = st.columns(min(n_deps, 4))
            for d in range(n_deps):
                with d_cols[d % 4]:
                    m_dep = int(smart_num_input(f"Mes depósito #{d+1}:", key=f"h8_mdep_{d}", is_currency=False))
                    v_dep = smart_num_input(f"Monto depósito #{d+1} ($):", key=f"h8_vdep_{d}")
                    if 0 < m_dep <= N_int and v_dep > 0:
                        deps[m_dep] = deps.get(m_dep, 0.0) + v_dep
            tasas = [(tasa_new if (m_camb > 0 and m >= m_camb and tasa_new > 0) else tasa_ini) / 100.0
                     for m in range(1, N_int + 1)]
            vencido = modo.startswith("Fin")
            filas = []
            for m_dep, monto in sorted(deps.items()):
                desde = m_dep + 1 if vencido else m_dep
                factor = math.prod(1 + tasas[m - 1] for m in range(desde, N_int + 1))
                filas.append({"Mes del depósito": m_dep, "Monto ($)": monto,
                              "Meses capitalizados": N_int - desde + 1, "VF ($)": monto * factor})
            if filas:
                df8 = pd.DataFrame(filas)
                df8["Factor de capitalización"] = df8["VF ($)"] / df8["Monto ($)"]
                df8["Intereses ($)"] = df8["VF ($)"] - df8["Monto ($)"]
                mostrar_tabla(df8, "vf_depositos.xlsx", "Depósitos", "Tabla de depósitos capitalizados")
                saldo, evo = 0.0, []
                for m in range(1, N_int + 1):
                    dep = deps.get(m, 0.0)
                    ini = saldo + (0.0 if vencido else dep)
                    interes = ini * tasas[m - 1]
                    saldo = ini + interes + (dep if vencido else 0.0)
                    evo.append({"Mes": m, "Tasa del mes (%)": tasas[m - 1], "Depósito ($)": dep,
                                "Interés ($)": interes, "Saldo final ($)": saldo})
                mostrar_tabla(pd.DataFrame(evo), "evolucion_saldo.xlsx", "Evolución", "Evolución mensual del saldo")
                st.success(f"• **Valor futuro total (t = {N_int}):** **{fmt_currency(df8['VF ($)'].sum())}**")

    # ---------------- IX ----------------
    elif h_sel.startswith("IX. "):
        st.subheader("IX. Comparador de depósitos a plazo")
        c1, c2 = st.columns(2)
        with c1:
            monto_h9 = smart_num_input("Monto del depósito ($):", key="h9_monto")
        with c2:
            plazo_h9 = smart_num_input("Plazo total en meses:", key="h9_plazo_m", is_currency=False)
        n_b = min(5, int(smart_num_input("Cantidad de bancos (2 a 5):", key="h9_n_bancos", is_currency=False)))
        regimen_h9 = ["Compuesto", "Simple"]
        if monto_h9 > 0 and plazo_h9 > 0 and n_b < 2:
            st.info("Indica entre 2 y 5 bancos para comparar.")
        elif monto_h9 > 0 and plazo_h9 > 0:
            datos = []
            for idx in range(n_b):
                st.markdown(f"**Banco #{idx+1}**")
                b_name = st.text_input(f"Nombre banco #{idx+1}:", value="", placeholder=f"Banco {idx+1}", key=f"h9_name_{idx}")
                reg = st.selectbox(f"Régimen banco #{idx+1}:", regimen_h9, key=f"h9_reg_{idx}")
                tasa, tipo, per, cap = selector_tasa(f"h9_{idx}")
                if tasa > 0:
                    if reg == "Simple":
                        # tasa simple del período → simple anual proporcional
                        tasa_anual = tasa * (12 / PERIODOS[per])
                        vf_b = monto_h9 * (1 + tasa_anual * plazo_h9 / 12.0)
                        tea_b = (vf_b / monto_h9) ** (12 / plazo_h9) - 1
                        tm_simple = tasa_anual / 12.0               # tasa simple mensual proporcional
                        tem_b = (1 + tea_b) ** (1 / 12.0) - 1       # mensual compuesta equivalente
                    else:
                        tea_b = tasa_a_periodo(tasa, tipo, per, cap, "Anual")
                        tem_b = tasa_a_periodo(tasa, tipo, per, cap, "Mensual")
                        tm_simple = None
                        vf_b = monto_h9 * (1 + tea_b) ** (plazo_h9 / 12.0)
                    datos.append({"Banco": b_name.strip() or f"Banco {idx+1}",
                                  "Tasa ofrecida": f"{pct(tasa, 4)} {tipo.split()[0].lower()} ({per.lower() if not tipo.startswith('Nominal') else 'cap. ' + cap.lower()}) · {reg.lower()}",
                                  "Tasa mensual simple (%)": tm_simple,
                                  "TEM equivalente (%)": tem_b,
                                  "TEA equivalente (%)": tea_b,
                                  "Monto final ($)": vf_b, "Intereses ($)": vf_b - monto_h9})
            if datos:
                df9 = pd.DataFrame(datos).sort_values("Monto final ($)", ascending=False)
                mejor = df9["Monto final ($)"].iloc[0]
                df9["Diferencia vs. mejor"] = ["🥇 Mejor oferta" if mejor - v < 1e-6 else f"-{fmt_currency(mejor - v)}"
                                               for v in df9["Monto final ($)"]]
                if df9["Tasa mensual simple (%)"].isna().all():
                    df9 = df9.drop(columns=["Tasa mensual simple (%)"])
                ganador = df9.iloc[0]
                st.success(f"🥇 Mejor oferta: **{ganador['Banco']}** · TEM {fmt_tasa(ganador['TEM equivalente (%)'])} · "
                           f"TEA {pct(ganador['TEA equivalente (%)'], 4)} · monto final {fmt_currency(ganador['Monto final ($)'])}")
                mostrar_tabla(df9, "comparacion_bancos.xlsx", "Bancos", "Tabla comparativa de bancos")

    # ---------------- X ----------------
    elif h_sel.startswith("X. "):
        st.subheader("X. Crédito comercial con tasa semestral")
        c1, c2, c3 = st.columns(3)
        with c1:
            monto_h10 = smart_num_input("Monto del préstamo ($):", key="hx_monto")
        with c2:
            tasa_sem = smart_num_input("Tasa efectiva semestral (%):", key="hx_tsem", is_currency=False, is_percent=True)
        with c3:
            anos = int(smart_num_input("Plazo en años:", key="hx_anos", is_currency=False))
        if monto_h10 > 0 and tasa_sem > 0 and anos > 0:
            tea = (1 + tasa_sem / 100.0) ** 2 - 1
            tem = (1 + tea) ** (1 / 12.0) - 1
            pmt_a, pmt_m = cuota_anualidad(monto_h10, tea, anos), cuota_anualidad(monto_h10, tem, anos * 12)
            st.metric("TEA", pct(tea, 4))
            st.metric("Cuota anual", fmt_currency(pmt_a))
            st.write(f"• Intereses totales con cuota anual: **{fmt_currency(pmt_a * anos - monto_h10)}**")
            st.metric("Cuota mensual equivalente", fmt_currency(pmt_m))
            st.write(f"• Intereses totales con cuota mensual: **{fmt_currency(pmt_m * anos * 12 - monto_h10)}**")
            mostrar_tabla(tabla_amortizacion(monto_h10, tea, anos)[1], "credito_cuota_anual.xlsx", "Anual",
                          "Tabla de desarrollo — cuotas anuales")
            mostrar_tabla(tabla_amortizacion(monto_h10, tem, anos * 12)[1], "credito_cuota_mensual.xlsx", "Mensual",
                          "Tabla de desarrollo — cuotas mensuales")

    # ---------------- XI ----------------
    elif h_sel.startswith("XI. "):
        st.subheader("XI. Tasa implícita de pago único (en trimestres)")
        c1, c2, c3 = st.columns(3)
        with c1:
            vp_h11 = smart_num_input("Monto inicial ($):", key="hxi_vp")
        with c2:
            vf_h11 = smart_num_input("Monto final ($):", key="hxi_vf")
        with c3:
            trim = smart_num_input("Plazo en trimestres:", key="hxi_trim", is_currency=False)
        if vp_h11 > 0 and vf_h11 > vp_h11 and trim > 0:
            i_t = (vf_h11 / vp_h11) ** (1.0 / trim) - 1.0
            st.metric("Tasa trimestral implícita", pct(i_t, 4))
            st.metric("TEA implícita", pct(((1 + i_t) ** 4 - 1), 4))
            st.caption(f"Decimal TEA: {(1 + i_t) ** 4 - 1:.6f}".replace(".", ","))
            if trim <= 600:
                mostrar_tabla(tabla_capitalizacion(vp_h11, i_t, trim).rename(columns={"Período": "Trimestre"}),
                              "tasa_implicita_trimestral.xlsx", "Trimestres", "Tabla de crecimiento trimestral")

    # ---------------- XII ----------------
    elif h_sel.startswith("XII. "):
        st.subheader("XII. Valor presente de un pago único")
        c1, c2, c3 = st.columns(3)
        with c1:
            vf_h12 = smart_num_input("Monto futuro (VF $):", key="h12_vf")
        with c2:
            tea_h12 = smart_num_input("TEA (%):", key="h12_tea", is_currency=False, is_percent=True)
        with c3:
            meses_h12 = smart_num_input("Plazo en meses:", key="h12_meses", is_currency=False)
        if vf_h12 > 0 and tea_h12 > 0 and meses_h12 > 0:
            vp_h12 = vf_h12 / (1 + tea_h12 / 100.0) ** (meses_h12 / 12.0)
            st.success(f"• **Valor presente:** **{vp_h12:.4f}** ({fmt_currency(vp_h12)})")
            tem_h12 = (1 + tea_h12 / 100.0) ** (1 / 12.0) - 1
            df12 = tabla_capitalizacion(vp_h12, tem_h12, meses_h12).rename(columns={"Período": "Mes"})
            mostrar_tabla(df12, "vp_pago_unico.xlsx", "Descuento", "Tabla de desarrollo (del VP al VF)")

    # ---------------- XIII ----------------
    elif h_sel.startswith("XIII. "):
        st.subheader("XIII. Cuota de préstamo (tasa y cuotas de igual periodicidad)")
        c1, c2, c3 = st.columns(3)
        with c1:
            vp_h13 = smart_num_input("Monto del préstamo ($):", key="h13_vp")
        with c2:
            tasa_h13 = smart_num_input("Tasa efectiva del período (%):", key="h13_tasa", is_currency=False, is_percent=True)
        with c3:
            n_h13 = int(smart_num_input("Número de cuotas (n):", key="h13_n", is_currency=False))
        if vp_h13 > 0 and tasa_h13 > 0 and n_h13 > 0:
            pmt = cuota_anualidad(vp_h13, tasa_h13 / 100.0, n_h13)
            st.write(f"• **Cuota exacta:** **{pmt:.4f}**")
            st.success(f"• **Cuota:** **{fmt_currency(pmt)}** · intereses totales {fmt_currency(pmt * n_h13 - vp_h13)}")
            mostrar_tabla(tabla_amortizacion(vp_h13, tasa_h13 / 100.0, n_h13)[1], "cuota_prestamo.xlsx",
                          "Amortización", "Tabla de desarrollo (amortización)")

    # ---------------- XIV ----------------
    elif h_sel.startswith("XIV. "):
        st.subheader("XIV. Costo financiero total (CFT) y comisiones")
        c1, c2, c3 = st.columns(3)
        with c1:
            monto_h14 = smart_num_input("Monto del préstamo ($):", key="h14_monto")
        with c2:
            tea_h14 = smart_num_input("TEA (%):", key="h14_tea", is_currency=False, is_percent=True)
        with c3:
            com_h14 = smart_num_input("Comisión anual ($):", key="h14_com")
        if monto_h14 > 0:
            pct_com = com_h14 / monto_h14 * 100.0
            st.metric("Comisión sobre el crédito", pct(pct_com / 100.0, 2))
            st.metric("CFT", pct((tea_h14 + pct_com) / 100.0, 2))
            st.metric("Costo total en dinero (1 año)", fmt_currency(monto_h14 * tea_h14 / 100.0 + com_h14))
            df14 = pd.DataFrame([
                {"Concepto": "Intereses (TEA × monto)", "Tasa (%)": tea_h14 / 100.0, "Monto ($)": monto_h14 * tea_h14 / 100.0},
                {"Concepto": "Comisión", "Tasa (%)": pct_com / 100.0, "Monto ($)": com_h14},
                {"Concepto": "Costo financiero total", "Tasa (%)": (tea_h14 + pct_com) / 100.0,
                 "Monto ($)": monto_h14 * tea_h14 / 100.0 + com_h14}])
            mostrar_tabla(df14, "cft.xlsx", "CFT", "Desglose del costo financiero total")
            st.caption("Aproximación simplificada (horizonte de 1 año): CFT ≈ TEA + comisión/monto. "
                       "Para créditos en cuotas, el CFT exacto es la TIR de los flujos netos.")

# =====================================================================
# MÓDULO 9
# =====================================================================
if modulo == "9. Presupuesto de Producción, Compras y Costos":
    st.header("Presupuestos Operacionales: Producción, Compras y Costos")
    tab_p, tab_c = st.tabs(["🏭 Presupuesto de producción y compras", "🧮 Costo unitario y precio"])

    with tab_p:
        st.latex(r"\text{Producir} = \text{Ventas} + IFD_{PT} - II_{PT} \qquad "
                 r"\text{Comprar (kg)} = MP_{req} + IFD_{MP} - II_{MP}")
        c1, c2 = st.columns(2)
        with c1:
            n_prod = int(smart_num_input("Número de productos (1 a 10):", key="m9_nprod", is_currency=False))
        with c2:
            n_mes = int(smart_num_input("Meses a presupuestar (1 a 12):", key="m9_nmes", is_currency=False))
        n_prod, n_mes = max(0, min(n_prod, 10)), max(0, min(n_mes, 12))

        c3, c4, c5, c6 = st.columns(4)
        with c3:
            pct_pt = smart_num_input("IFD PT (% ventas mes siguiente):", key="m9_ifdpt", is_currency=False, is_percent=True)
        with c4:
            pct_mp = smart_num_input("IFD MP (% MP req. mes siguiente):", key="m9_ifdmp", is_currency=False, is_percent=True)
        with c5:
            ii_mp = smart_num_input("II de MP al inicio (kg):", key="m9_iimp", is_currency=False)
        with c6:
            costo_mp = smart_num_input("Costo de MP ($/kg):", key="m9_costomp")

        if n_prod > 0 and n_mes > 0:
            st.markdown("**Datos por producto** (edita la tabla; 'Ventas mes siguiente' se usa para el IFD del último mes)")
            cols_v = [f"Ventas mes {m}" for m in range(1, n_mes + 1)] + ["Ventas mes siguiente"]
            base = pd.DataFrame({"Producto": [f"Producto {k}" for k in range(1, n_prod + 1)],
                                 "Precio ($)": [0.0] * n_prod, "II PT (unid.)": [0.0] * n_prod,
                                 "MP por unidad (kg)": [0.0] * n_prod,
                                 **{c: [0.0] * n_prod for c in cols_v}})
            edit = st.data_editor(base, hide_index=True, key=f"m9_editor_{n_prod}_{n_mes}", num_rows="fixed")
            usar_constante = st.checkbox("Ventas constantes: copiar 'Ventas mes 1' a todos los meses", key="m9_const")

            productos = []
            for _, r in edit.iterrows():
                ventas = [float(r[c] or 0) for c in cols_v]
                if usar_constante:
                    ventas = [ventas[0]] * len(ventas)
                productos.append({"nombre": str(r["Producto"]), "precio": float(r["Precio ($)"] or 0),
                                  "ii_pt": float(r["II PT (unid.)"] or 0), "kg_mp": float(r["MP por unidad (kg)"] or 0),
                                  "ventas": ventas})

            if any(sum(p["ventas"]) > 0 for p in productos):
                df_pt, df_mp = presupuesto_produccion_compras(productos, n_mes, pct_pt / 100.0, ii_mp,
                                                              pct_mp / 100.0, costo_mp)
                if (df_pt["Unidades a producir"] < 0).any():
                    st.warning("Hay meses con producción negativa: el inventario inicial supera lo requerido.")
                if (df_mp["Kg a comprar"] < 0).any():
                    st.warning("Hay meses con compra negativa: el inventario inicial de MP supera lo requerido.")

                m1, m2, m3 = st.columns(3)
                m1.metric("Unidades vendidas (total)", fmt_num(df_pt["Unidades a vender"].sum()))
                m2.metric("Unidades producidas (total)", fmt_num(df_pt["Unidades a producir"].sum()))
                m3.metric("Costo total de compras", fmt_currency(df_mp["Costo de compras ($)"].sum()))

                mostrar_tabla(df_pt, "presupuesto_produccion.xlsx", "Producción", "Presupuesto de producción (unidades)")
                resumen = df_pt.groupby("Producto", sort=False)[["Unidades a vender", "Unidades a producir",
                                                                 "MP requerida (kg)", "Ingreso por ventas ($)"]].sum().reset_index()
                resumen["Diferencia producción − ventas"] = resumen["Unidades a producir"] - resumen["Unidades a vender"]
                mostrar_tabla(resumen, "resumen_produccion.xlsx", "Resumen", "Resumen del período por producto")

                tot = {"Mes": "Total", "MP requerida (kg)": df_mp["MP requerida (kg)"].sum(),
                       "(+) IFD MP (kg)": df_mp["(+) IFD MP (kg)"].iloc[-1], "(−) II MP (kg)": df_mp["(−) II MP (kg)"].iloc[0],
                       "Kg a comprar": df_mp["Kg a comprar"].sum(), "Costo unitario MP ($)": costo_mp,
                       "Costo de compras ($)": df_mp["Costo de compras ($)"].sum()}
                df_mp_tot = pd.concat([df_mp.astype({"Mes": object}), pd.DataFrame([tot])], ignore_index=True)
                mostrar_tabla(df_mp_tot, "presupuesto_compras.xlsx", "Compras", "Presupuesto de compras de materia prima")
                st.caption("En el total, el IFD es el del último mes y el II el del primero (los intermedios se compensan).")
                st.bar_chart(df_mp.set_index("Mes")[["MP requerida (kg)", "Kg a comprar"]])

                st.markdown("#### Sensibilidad de la política de inventario de MP")
                pct_alt = smart_num_input("IFD MP alternativo (%):", key="m9_ifdalt", is_currency=False, is_percent=True)
                if pct_alt > 0:
                    _, df_alt = presupuesto_produccion_compras(productos, n_mes, pct_pt / 100.0, ii_mp,
                                                               pct_alt / 100.0, costo_mp)
                    c_base, c_alt = df_mp["Costo de compras ($)"], df_alt["Costo de compras ($)"]
                    df_sens = pd.DataFrame({"Mes": df_mp["Mes"],
                                            f"Compra con IFD {fmt_num(pct_mp)}% ($)": c_base,
                                            f"Compra con IFD {fmt_num(pct_alt)}% ($)": c_alt,
                                            "Diferencia ($)": c_alt - c_base})
                    base1 = c_base.iloc[0]
                    var1 = (c_alt.iloc[0] - base1) / base1 if base1 else 0.0
                    st.info(f"Mes 1: la compra pasa de **{fmt_currency(base1)}** a **{fmt_currency(c_alt.iloc[0])}** "
                            f"({'+' if var1 >= 0 else ''}{pct(var1, 2)}). Capital de trabajo adicional inmovilizado al cierre: "
                            f"**{fmt_currency((df_alt['(+) IFD MP (kg)'].iloc[-1] - df_mp['(+) IFD MP (kg)'].iloc[-1]) * costo_mp)}**.")
                    mostrar_tabla(df_sens, "sensibilidad_ifd_mp.xlsx", "Sensibilidad", "Comparación de políticas de inventario")
                    st.caption("Mayor IFD: menos riesgo de quiebre de stock, pero más caja inmovilizada y costos de "
                               "almacenamiento/obsolescencia. Menor IFD: más liquidez, mayor riesgo ante demoras o alzas de demanda.")
            else:
                st.info("Ingresa las ventas proyectadas en la tabla.")
        else:
            st.info("Indica el número de productos y de meses.")

    with tab_c:
        st.caption("Costos directos (MP y MOD) varían con el volumen; los gastos generales (arriendo, servicios, "
                   "seguros, publicidad) son fijos y se distribuyen entre las unidades producidas.")
        c1, c2, c3 = st.columns(3)
        with c1:
            mp_u = smart_num_input("Materia prima por unidad ($):", key="m9c_mp")
            mod_u = smart_num_input("Mano de obra directa por unidad ($):", key="m9c_mod")
        with c2:
            otros_u = smart_num_input("Otros costos variables por unidad ($):", key="m9c_otros")
            fijos = smart_num_input("Costos y gastos fijos del período ($):", key="m9c_fijos")
        with c3:
            vol = smart_num_input("Unidades producidas en el período:", key="m9c_vol", is_currency=False)
            margen = smart_num_input("Margen deseado sobre costo (%):", key="m9c_margen", is_currency=False, is_percent=True)
        c4, c5 = st.columns(2)
        with c4:
            var_mp = smart_num_input("Variación del precio de la MP (%, ej. 20):", key="m9c_varmp", is_currency=False, is_percent=True)
        with c5:
            precio_actual = smart_num_input("Precio de venta actual ($, opcional):", key="m9c_precio")

        if vol > 0 and (mp_u + mod_u + otros_u + fijos) > 0:
            cv_u = mp_u + mod_u + otros_u
            cf_u = fijos / vol
            costo_u = cv_u + cf_u
            precio_sug = costo_u * (1 + margen / 100.0)
            costo_u_alza = costo_u + mp_u * var_mp / 100.0
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Costo variable unitario", fmt_currency(cv_u))
            m2.metric("Costo fijo unitario", fmt_currency(cf_u))
            m3.metric("Costo total unitario", fmt_currency(costo_u))
            m4.metric("Precio sugerido", fmt_currency(precio_sug))
            if var_mp != 0:
                st.info(f"Con una variación de {fmt_num(var_mp)}% en la MP, el costo unitario pasa a "
                        f"**{fmt_currency(costo_u_alza)}** ({pct((costo_u_alza - costo_u) / costo_u, 2)}); "
                        f"para mantener el margen, el precio debería ser **{fmt_currency(costo_u_alza * (1 + margen / 100.0))}**.")
            if precio_actual > 0:
                mc = precio_actual - cv_u
                st.write(f"• Margen bruto unitario: **{fmt_currency(precio_actual - costo_u)}** "
                         f"({pct((precio_actual - costo_u) / precio_actual, 2)} del precio)")
                if mc > 0:
                    st.write(f"• Punto de equilibrio: **{fmt_num(fijos / mc)} unidades** por período")
                else:
                    st.error("El precio no cubre el costo variable unitario.")

            desglose = pd.DataFrame([
                {"Componente": "Materia prima", "Tipo": "Costo directo variable", "Por unidad ($)": mp_u, "Total del período ($)": mp_u * vol},
                {"Componente": "Mano de obra directa", "Tipo": "Costo directo variable", "Por unidad ($)": mod_u, "Total del período ($)": mod_u * vol},
                {"Componente": "Otros variables", "Tipo": "Costo variable", "Por unidad ($)": otros_u, "Total del período ($)": otros_u * vol},
                {"Componente": "Costos y gastos fijos", "Tipo": "Fijo (se prorratea)", "Por unidad ($)": cf_u, "Total del período ($)": fijos},
                {"Componente": "Costo total", "Tipo": "", "Por unidad ($)": costo_u, "Total del período ($)": costo_u * vol}])
            mostrar_tabla(desglose, "costo_unitario.xlsx", "Costos", "Composición del costo")

            factores = [0.2, 0.5, 1.0, 1.5, 2.0, 3.0]
            escala = pd.DataFrame([{"Unidades": vol * f, "Costo variable unitario ($)": cv_u,
                                    "Costo fijo unitario ($)": fijos / (vol * f), "Costo total unitario ($)": cv_u + fijos / (vol * f),
                                    "Costo total del período ($)": cv_u * vol * f + fijos} for f in factores])
            st.line_chart(escala.set_index("Unidades")[["Costo total unitario ($)"]])
            mostrar_tabla(escala, "economia_escala.xlsx", "Escala",
                          "Efecto del volumen en el costo unitario (economías de escala)")
        else:
            st.info("Ingresa costos por unidad, costos fijos y unidades producidas.")

# =====================================================================
# MÓDULO 10
# =====================================================================
if modulo == "10. Control Presupuestario y Desviaciones":
    st.header("Control Presupuestario y Análisis de Desviaciones")
    st.caption("Desviación = Real − Presupuesto · % Desviación = Desviación / Presupuesto. "
               "En gastos y costos, gastar más de lo presupuestado es Desfavorable (D); en ingresos, vender más es Favorable (F).")
    t1, t2, t6, t3, t4, t5 = st.tabs(["📋 Desviaciones por partida", "📐 Presupuesto flexible",
                                      "🧩 Flexible multiproducto", "💵 Ingresos (precio y volumen)",
                                      "🧱 Costos directos (MD y MOD)", "🏭 CIF"])

    # ---------- Tab 1: partidas ----------
    with t1:
        n_items = int(smart_num_input("Número de partidas (1 a 30):", key="m10_n", is_currency=False))
        n_items = max(0, min(n_items, 30))
        if n_items > 0:
            base = pd.DataFrame({"Concepto": [""] * n_items, "Tipo": ["Gasto / costo"] * n_items,
                                 "Presupuesto ($)": [0.0] * n_items, "Real ($)": [0.0] * n_items,
                                 "Causa técnica probable (opcional)": [""] * n_items,
                                 "Medida correctiva (opcional)": [""] * n_items})
            edit = st.data_editor(
                base, hide_index=True, num_rows="fixed", key=f"m10_editor_{n_items}",
                column_config={"Tipo": st.column_config.SelectboxColumn(options=["Gasto / costo", "Ingreso"], required=True)})
            filas = []
            for k, r in edit.iterrows():
                ppto, real = float(r["Presupuesto ($)"] or 0), float(r["Real ($)"] or 0)
                if ppto == 0 and real == 0:
                    continue
                es_ing = r["Tipo"] == "Ingreso"
                desv = real - ppto
                clase = clasificar_desviacion(desv, es_ing)
                medida = str(r["Medida correctiva (opcional)"] or "").strip() or medida_sugerida(clase, es_ing)
                filas.append({"Concepto": str(r["Concepto"] or f"Partida {k+1}"), "Tipo": r["Tipo"],
                              "Presupuesto ($)": ppto, "Real ($)": real, "Desviación ($)": desv,
                              "% Desviación (%)": desv / ppto if ppto else float("nan"),
                              "F/D": clase,
                              "Causa técnica probable": str(r["Causa técnica probable (opcional)"] or "").strip()
                              or ("—" if clase == "Neutra" else "Por diagnosticar: precio, cantidad/eficiencia o volumen"),
                              "Medida correctiva": medida})
            if filas:
                df_d = pd.DataFrame(filas)
                gastos = df_d[df_d["Tipo"] != "Ingreso"]
                m1, m2, m3 = st.columns(3)
                if not gastos.empty:
                    tp, tr = gastos["Presupuesto ($)"].sum(), gastos["Real ($)"].sum()
                    m1.metric("Gasto presupuestado", fmt_currency(tp))
                    m2.metric("Gasto real", fmt_currency(tr))
                    m3.metric("Desviación total de gastos", fmt_currency(tr - tp),
                              delta=(f"{pct((tr - tp) / tp, 2)} " if tp else "") + ("D" if tr > tp else "F"),
                              delta_color="inverse")
                tp_all, tr_all = df_d["Presupuesto ($)"].sum(), df_d["Real ($)"].sum()
                if gastos.shape[0] == df_d.shape[0]:
                    total = {"Concepto": "TOTAL", "Tipo": "", "Presupuesto ($)": tp_all, "Real ($)": tr_all,
                             "Desviación ($)": tr_all - tp_all,
                             "% Desviación (%)": (tr_all - tp_all) / tp_all if tp_all else float("nan"),
                             "F/D": clasificar_desviacion(tr_all - tp_all, False), "Causa técnica probable": "",
                             "Medida correctiva": ""}
                    df_out = pd.concat([df_d, pd.DataFrame([total])], ignore_index=True)
                else:
                    df_out = df_d
                mostrar_tabla(df_out, "control_desviaciones.xlsx", "Desviaciones", "Tabla analítica de desviaciones")
                n_d = int((df_d["F/D"] == "D").sum())
                st.write(f"• Partidas desfavorables: **{n_d}** de {len(df_d)} · "
                         f"desviaciones D suman **{fmt_currency(df_d.loc[df_d['F/D'] == 'D', 'Desviación ($)'].sum())}**, "
                         f"F suman **{fmt_currency(df_d.loc[df_d['F/D'] == 'F', 'Desviación ($)'].sum())}**")
                st.bar_chart(df_d.set_index("Concepto")[["Desviación ($)"]])
                mayor = df_d.loc[df_d["Desviación ($)"].abs().idxmax()]
                st.info(f"Mayor desviación absoluta: **{mayor['Concepto']}** ({fmt_currency(mayor['Desviación ($)'])}, "
                        f"{mayor['F/D']}). Prioriza su análisis de causa raíz.")
                st.caption("Las medidas sugeridas automáticamente son genéricas; reemplázalas por una acción concreta "
                           "en la columna 'Medida correctiva (opcional)'.")
            else:
                st.info("Ingresa presupuesto y ejecución real de cada partida.")
        else:
            st.info("Indica el número de partidas a controlar.")

    # ---------- Tab 2: presupuesto flexible ----------
    with t2:
        st.caption("El presupuesto flexible ajusta el estático al nivel real de actividad y separa la variación "
                   "por volumen (PF − PE) de la variación flexible o de eficiencia (Real − PF).")
        c1, c2, c3 = st.columns(3)
        with c1:
            q_pe = smart_num_input("Unidades presupuestadas:", key="m10f_qpe", is_currency=False)
            q_real = smart_num_input("Unidades reales:", key="m10f_qr", is_currency=False)
        with c2:
            p_pe = smart_num_input("Precio unitario presupuestado ($):", key="m10f_p")
            cvu_pe = smart_num_input("Costo variable unitario presupuestado ($):", key="m10f_cvu")
            cf_pe = smart_num_input("Costos fijos presupuestados ($):", key="m10f_cf")
        with c3:
            ing_r = smart_num_input("Ingresos reales ($):", key="m10f_ir")
            cv_r = smart_num_input("Costos variables reales ($):", key="m10f_cvr")
            cf_r = smart_num_input("Costos fijos reales ($):", key="m10f_cfr")
        if q_pe > 0 and q_real > 0 and p_pe > 0:
            def bloque(q, p, cvu, cf):
                return {"Ingresos": q * p, "Costos variables": q * cvu, "Margen de contribución": q * (p - cvu),
                        "Costos fijos": cf, "Resultado operacional": q * (p - cvu) - cf}
            pe, pf = bloque(q_pe, p_pe, cvu_pe, cf_pe), bloque(q_real, p_pe, cvu_pe, cf_pe)
            real = {"Ingresos": ing_r, "Costos variables": cv_r, "Margen de contribución": ing_r - cv_r,
                    "Costos fijos": cf_r, "Resultado operacional": ing_r - cv_r - cf_r}
            filas = []
            for k in pe:
                es_ing = k not in ("Costos variables", "Costos fijos")
                v_flex, v_vol = real[k] - pf[k], pf[k] - pe[k]
                filas.append({"Partida": k, "Real ($)": real[k], "Variación flexible ($)": v_flex,
                              "F/D flexible": clasificar_desviacion(v_flex, es_ing), "Presupuesto flexible ($)": pf[k],
                              "Variación por volumen ($)": v_vol, "F/D volumen": clasificar_desviacion(v_vol, es_ing),
                              "Presupuesto estático ($)": pe[k], "Variación total ($)": real[k] - pe[k],
                              "F/D total": clasificar_desviacion(real[k] - pe[k], es_ing)})
            df_f = pd.DataFrame(filas)
            mostrar_tabla(df_f, "presupuesto_flexible.xlsx", "Flexible", "Real vs. presupuesto flexible vs. estático")
            st.caption("Unidades: estático " + fmt_num(q_pe) + " · real/flexible " + fmt_num(q_real) +
                       ". Precio real implícito: " + fmt_currency(ing_r / q_real) +
                       " · CV unitario real: " + fmt_currency(cv_r / q_real))
            u_pe, u_pf, u_r = pe["Resultado operacional"], pf["Resultado operacional"], real["Resultado operacional"]
            m1, m2, m3 = st.columns(3)
            m1.metric("Eficacia (Flexible − PPTO)", fmt_currency(u_pf - u_pe),
                      delta="F" if u_pf > u_pe else ("-D" if u_pf < u_pe else None))
            m2.metric("Eficiencia (Real − Flexible)", fmt_currency(u_r - u_pf),
                      delta="F" if u_r > u_pf else ("-D" if u_r < u_pf else None))
            m3.metric("Variación total (Real − PPTO)", fmt_currency(u_r - u_pe))
            p_real, cvu_real = ing_r / q_real, cv_r / q_real
            v_p, v_cv, v_cf = (p_real - p_pe) * q_real, (cvu_real - cvu_pe) * q_real, cf_r - cf_pe
            df_ef = pd.DataFrame([
                fila_variacion("Precio de venta", "(P real − P ppto) · Q real", v_p, True),
                fila_variacion("Costo variable unitario", "(CVu real − CVu ppto) · Q real", v_cv),
                fila_variacion("Costo fijo", "CF real − CF ppto", v_cf),
                {"Variación": "Eficiencia (efecto en utilidad)", "Fórmula": "Precio − Costo variable − Costo fijo",
                 "Monto ($)": v_p - v_cv - v_cf, "F/D": clasificar_desviacion(v_p - v_cv - v_cf, True)}])
            mostrar_tabla(df_ef, "detalle_eficiencia.xlsx", "Eficiencia", "Detalle de la variación por eficiencia")
            st.caption("Eficacia: depende solo del volumen de ventas/producción. Eficiencia: cómo resultaron precios y "
                       "costos reales frente a los presupuestados, al mismo volumen real.")
        else:
            st.info("Ingresa unidades presupuestadas, reales y el precio presupuestado.")

    # ---------- Tab 6: flexible multiproducto ----------
    with t6:
        st.caption("Para cada producto: precio, cantidad y estándares unitarios de MP y MOD (precio × cantidad por unidad). "
                   "El presupuesto flexible usa precios y estándares presupuestados con la cantidad real.")
        n_pm = int(smart_num_input("Número de productos (1 a 10):", key="m10m_n", is_currency=False))
        n_pm = max(0, min(n_pm, 10))
        if n_pm > 0:
            cols_m = ["Precio", "Cantidad", "Precio MP", "Cant. MP por unidad", "Precio MOD", "Cant. MOD por unidad"]
            st.markdown("**Presupuesto (estándar)**")
            ed_p = st.data_editor(pd.DataFrame({"Producto": [f"Producto {k}" for k in range(1, n_pm + 1)],
                                                **{c: [0.0] * n_pm for c in cols_m}}),
                                  hide_index=True, num_rows="fixed", key=f"m10m_ppto_{n_pm}")
            st.markdown("**Real**")
            ed_r = st.data_editor(pd.DataFrame({"Producto": [f"Producto {k}" for k in range(1, n_pm + 1)],
                                                **{c: [0.0] * n_pm for c in cols_m}}),
                                  hide_index=True, num_rows="fixed", key=f"m10m_real_{n_pm}")
            c1, c2 = st.columns(2)
            with c1:
                cf_pm_p = smart_num_input("Costos fijos presupuestados ($):", key="m10m_cfp")
            with c2:
                cf_pm_r = smart_num_input("Costos fijos reales ($):", key="m10m_cfr")
            pp, rr = ed_p.fillna(0), ed_r.fillna(0)
            if (pp["Cantidad"] > 0).any() and (rr["Cantidad"] > 0).any():
                def util(df_px, q):
                    ing = (q * df_px["Precio"]).sum()
                    mp = (q * df_px["Precio MP"] * df_px["Cant. MP por unidad"]).sum()
                    mod = (q * df_px["Precio MOD"] * df_px["Cant. MOD por unidad"]).sum()
                    return ing, mp, mod
                qp, qr = pp["Cantidad"], rr["Cantidad"]
                i_pe, mp_pe, mo_pe = util(pp, qp)
                i_pf, mp_pf, mo_pf = util(pp, qr)
                i_r, mp_r, mo_r = util(rr, qr)
                est = pd.DataFrame([
                    {"Partida": "Ingresos", "PPTO estático ($)": i_pe, "Flexible ($)": i_pf, "Real ($)": i_r},
                    {"Partida": "Materia prima", "PPTO estático ($)": mp_pe, "Flexible ($)": mp_pf, "Real ($)": mp_r},
                    {"Partida": "Mano de obra directa", "PPTO estático ($)": mo_pe, "Flexible ($)": mo_pf, "Real ($)": mo_r},
                    {"Partida": "Costos fijos", "PPTO estático ($)": cf_pm_p, "Flexible ($)": cf_pm_p, "Real ($)": cf_pm_r},
                    {"Partida": "Utilidad", "PPTO estático ($)": i_pe - mp_pe - mo_pe - cf_pm_p,
                     "Flexible ($)": i_pf - mp_pf - mo_pf - cf_pm_p, "Real ($)": i_r - mp_r - mo_r - cf_pm_r}])
                u_pe, u_pf, u_r = est["PPTO estático ($)"].iloc[-1], est["Flexible ($)"].iloc[-1], est["Real ($)"].iloc[-1]
                m1, m2, m3 = st.columns(3)
                m1.metric("Eficacia (Flexible − PPTO)", fmt_currency(u_pf - u_pe))
                m2.metric("Eficiencia (Real − Flexible)", fmt_currency(u_r - u_pf))
                m3.metric("Variación total", fmt_currency(u_r - u_pe))
                mostrar_tabla(est, "flexible_multiproducto.xlsx", "Estados", "Estado de resultados: PPTO, flexible y real")
                det = []
                for k in range(n_pm):
                    nom = str(pp["Producto"].iloc[k])
                    q = qr.iloc[k]
                    vp = (rr["Precio"].iloc[k] - pp["Precio"].iloc[k]) * q
                    vmp = (rr["Precio MP"].iloc[k] * rr["Cant. MP por unidad"].iloc[k]
                           - pp["Precio MP"].iloc[k] * pp["Cant. MP por unidad"].iloc[k]) * q
                    vmo = (rr["Precio MOD"].iloc[k] * rr["Cant. MOD por unidad"].iloc[k]
                           - pp["Precio MOD"].iloc[k] * pp["Cant. MOD por unidad"].iloc[k]) * q
                    det += [{"Producto": nom, **fila_variacion("Precio de venta", "(P real − P ppto) · Q real", vp, True)},
                            {"Producto": nom, **fila_variacion("Materia prima (costo unitario)", "(Costo MP u. real − ppto) · Q real", vmp)},
                            {"Producto": nom, **fila_variacion("Mano de obra (costo unitario)", "(Costo MOD u. real − ppto) · Q real", vmo)}]
                det.append({"Producto": "Total", **fila_variacion("Costo fijo", "CF real − CF ppto", cf_pm_r - cf_pm_p)})
                df_det = pd.DataFrame(det)
                signo = df_det.apply(lambda r: r["Monto ($)"] if r["Variación"] == "Precio de venta" else -r["Monto ($)"], axis=1)
                df_det = pd.concat([df_det, pd.DataFrame([{"Producto": "Total", "Variación": "Eficiencia (efecto en utilidad)",
                                                           "Fórmula": "Precio − MP − MOD − CF", "Monto ($)": signo.sum(),
                                                           "F/D": clasificar_desviacion(signo.sum(), True)}])], ignore_index=True)
                mostrar_tabla(df_det, "detalle_eficiencia_multiproducto.xlsx", "Detalle", "Detalle de la eficiencia por producto")
                st.caption("Para separar MP o MOD en efecto precio y efecto cantidad, usa la pestaña de costos directos.")
            else:
                st.info("Ingresa cantidades presupuestadas y reales.")
        else:
            st.info("Indica el número de productos.")

    # ---------- Tab 3: ingresos ----------
    with t3:
        st.latex(r"VPV = (P_{real} - P_{ppto})\cdot Q_{real} \qquad VVV = (Q_{real} - Q_{ppto})\cdot P_{ppto}")
        c1, c2 = st.columns(2)
        with c1:
            p_r = smart_num_input("Precio real ($):", key="m10i_pr")
            p_p = smart_num_input("Precio presupuestado ($):", key="m10i_pp")
        with c2:
            q_r = smart_num_input("Volumen real vendido:", key="m10i_qr", is_currency=False)
            q_p = smart_num_input("Volumen presupuestado:", key="m10i_qp", is_currency=False)
        if p_p > 0 and q_p > 0 and (p_r > 0 or q_r > 0):
            vpv, vvv = (p_r - p_p) * q_r, (q_r - q_p) * p_p
            df_i = pd.DataFrame([
                fila_variacion("Variación en precio de venta (VPV)", "(P real − P ppto) · Q real", vpv, True),
                fila_variacion("Variación en volumen de venta (VVV)", "(Q real − Q ppto) · P ppto", vvv, True),
                fila_variacion("Variación total de ingresos", "Ingreso real − Ingreso presupuestado", vpv + vvv, True)])
            m1, m2, m3 = st.columns(3)
            m1.metric("Ingreso presupuestado", fmt_currency(p_p * q_p))
            m2.metric("Ingreso real", fmt_currency(p_r * q_r))
            m3.metric("Variación total", fmt_currency(vpv + vvv))
            mostrar_tabla(df_i, "variaciones_ingresos.xlsx", "Ingresos", "Descomposición de la variación de ingresos")
            st.caption("Causas típicas — precio: política de precios, descuentos, mezcla de productos. "
                       "Volumen: condiciones de mercado, calidad, publicidad.")
        else:
            st.info("Ingresa precios y volúmenes real y presupuestado.")

    # ---------- Tab 4: costos directos ----------
    with t4:
        st.caption("Costeo estándar: cada variación se separa en precio/tarifa (responsable típico: Compras o RR.HH.) "
                   "y eficiencia/uso (responsable típico: Producción/Operaciones). Valor positivo = D.")
        st.markdown("**Materiales directos (MD)**")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            md_pr = smart_num_input("Precio real por unidad de MD ($):", key="m10md_pr")
        with c2:
            md_ps = smart_num_input("Precio estándar ($):", key="m10md_ps")
        with c3:
            md_qr = smart_num_input("Cantidad real comprada/usada:", key="m10md_qr", is_currency=False)
        with c4:
            md_qs = smart_num_input("Cantidad estándar permitida:", key="m10md_qs", is_currency=False)
        st.markdown("**Mano de obra directa (MOD)**")
        c5, c6, c7, c8 = st.columns(4)
        with c5:
            mo_tr = smart_num_input("Tasa salarial real ($/h):", key="m10mo_tr")
        with c6:
            mo_ts = smart_num_input("Tasa salarial estándar ($/h):", key="m10mo_ts")
        with c7:
            mo_hr = smart_num_input("Horas reales trabajadas:", key="m10mo_hr", is_currency=False)
        with c8:
            mo_hs = smart_num_input("Horas estándar permitidas:", key="m10mo_hs", is_currency=False)
        filas = []
        if md_ps > 0 and (md_qr > 0 or md_qs > 0):
            vp_md, ve_md = (md_pr - md_ps) * md_qr, (md_qr - md_qs) * md_ps
            filas += [fila_variacion("MD · Variación en precio (Compras)", "(P real − P estándar) · Q real", vp_md),
                      fila_variacion("MD · Variación en eficiencia/uso (Producción)", "(Q real − Q estándar) · P estándar", ve_md),
                      fila_variacion("MD · Variación total", "Costo real − Costo estándar", vp_md + ve_md)]
        if mo_ts > 0 and (mo_hr > 0 or mo_hs > 0):
            vp_mo, ve_mo = (mo_tr - mo_ts) * mo_hr, (mo_hr - mo_hs) * mo_ts
            filas += [fila_variacion("MOD · Variación en tarifa (RR.HH.)", "(Tasa real − Tasa estándar) · Horas reales", vp_mo),
                      fila_variacion("MOD · Variación en eficiencia (Operaciones)", "(Horas reales − Horas estándar) · Tasa estándar", ve_mo),
                      fila_variacion("MOD · Variación total", "Costo real − Costo estándar", vp_mo + ve_mo)]
        if filas:
            mostrar_tabla(pd.DataFrame(filas), "variaciones_costos_directos.xlsx", "Costos directos",
                          "Variaciones de costos directos")
            st.caption("Medidas — corto plazo: revisar especificaciones de compra (precio D), reprogramar turnos "
                       "(eficiencia MOD D). Largo plazo: reingeniería de procesos (eficiencia crónica), cambio de "
                       "proveedor o cobertura financiera (precio volátil).")
        else:
            st.info("Ingresa los datos estándar y reales de materiales y/o mano de obra.")

    # ---------- Tab 5: CIF ----------
    with t5:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**CIF variable**")
            cifv_r = smart_num_input("CIF variable real ($):", key="m10c_cifvr")
            cifv_f = smart_num_input("CIF variable flexible ($):", key="m10c_cifvf")
            st.markdown("**CIF fijo — gasto**")
            ciff_r = smart_num_input("CIF fijo real ($):", key="m10c_ciffr")
            ciff_p = smart_num_input("CIF fijo presupuestado ($):", key="m10c_ciffp")
        with c2:
            st.markdown("**CIF fijo — volumen/capacidad**")
            h_est = smart_num_input("Horas estándar (producción real):", key="m10c_hest", is_currency=False)
            h_pre = smart_num_input("Horas presupuestadas:", key="m10c_hpre", is_currency=False)
            tasa_f = smart_num_input("Tasa fija estándar ($/h):", key="m10c_tasa")
        filas = []
        if cifv_r > 0 or cifv_f > 0:
            filas.append(fila_variacion("CIF variable · Variación en gasto", "CIFV real − CIFV flexible", cifv_r - cifv_f))
        if ciff_r > 0 or ciff_p > 0:
            filas.append(fila_variacion("CIF fijo · Variación en gasto/presupuestal", "CIFF real − CIFF presupuestado",
                                        ciff_r - ciff_p))
        if tasa_f > 0 and (h_est > 0 or h_pre > 0):
            v_vol = (h_est - h_pre) * tasa_f
            filas.append({"Variación": "CIF fijo · Variación en volumen/capacidad",
                          "Fórmula": "(Horas estándar − Horas presupuestadas) · Tasa fija estándar", "Monto ($)": v_vol,
                          "F/D": "Neutra" if abs(v_vol) < 1e-9 else ("F (sobreaplicación)" if v_vol > 0 else "D (subaplicación)")})
        if filas:
            mostrar_tabla(pd.DataFrame(filas), "variaciones_cif.xlsx", "CIF", "Variaciones de costos indirectos de fabricación")
            st.caption("La variación de volumen es la más sensible: producir bajo lo presupuestado deja CIF fijos "
                       "sin absorber y eleva el costo unitario.")
        else:
            st.info("Ingresa los datos de CIF variable y/o fijo.")

# =====================================================================
# MÓDULO 11
# =====================================================================
if modulo == "11. Financiamiento y Capital de Trabajo":
    st.header("Financiamiento Empresarial y Capital de Trabajo")
    f1, f5, f6, f2, f3, f4 = st.tabs(["🏦 Comparador de financiamiento", "📜 Bonos (precio, YTM y costo)",
                                      "🧾 Factoring detallado", "🔄 Capital de trabajo y ciclo de caja",
                                      "💧 Presupuesto de caja", "⚖️ Estructura de capital (WACC)"])

    # ---------- Comparador ----------
    with f1:
        st.caption("Compara alternativas en un mismo horizonte. El costo efectivo (CAE) es la TIR de los flujos netos: "
                   "fondos recibidos (descontadas comisiones) contra pagos de intereses, comisiones y capital.")
        n_alt = int(smart_num_input("Número de alternativas (1 a 4):", key="m11_n", is_currency=False))
        n_alt = max(0, min(n_alt, 4))
        horizonte = int(smart_num_input("Horizonte de uso de los fondos (meses):", key="m11_h", is_currency=False))
        t_comp = smart_num_input("Tasa de impuesto corporativo (%, opcional: escudo tributario de los intereses):",
                                 key="m11_tax", is_currency=False, is_percent=True) / 100.0
        tipos = ["Crédito con cuotas (francés)", "Crédito con interés mensual y capital al final",
                 "Factoring / descuento (interés anticipado)", "Línea de crédito (interés sobre lo usado)",
                 "Leasing (cuotas, opción de compra)",
                 "Pago único al vencimiento (capitalización compuesta M = P(1+i)^n)"]
        resultados, flujos_tab = [], []
        for a in range(n_alt):
            with st.expander(f"Alternativa {a+1}", expanded=True):
                c1, c2, c3 = st.columns(3)
                with c1:
                    nom = st.text_input("Nombre:", value="", placeholder=f"Alternativa {a+1}", key=f"m11_nom_{a}")
                    tipo = st.selectbox("Instrumento:", tipos, key=f"m11_tipo_{a}")
                with c2:
                    monto = smart_num_input("Monto financiado ($):", key=f"m11_monto_{a}")
                    plazo = int(smart_num_input("Plazo del instrumento (meses):", key=f"m11_plazo_{a}", is_currency=False))
                with c3:
                    com_pct = smart_num_input("Comisión de apertura (% del monto):", key=f"m11_com_{a}",
                                              is_currency=False, is_percent=True)
                    gastos = smart_num_input("Otros gastos iniciales ($):", key=f"m11_gas_{a}")
                tasa, tt, tp_, tc = selector_tasa(f"m11_t_{a}")
                opcion = 0.0
                if tipo.startswith("Leasing"):
                    opcion = smart_num_input("Opción de compra al final ($):", key=f"m11_op_{a}")
                garantia = st.text_input("Garantías / restricciones (texto):", value="", key=f"m11_gar_{a}")
            if monto <= 0 or plazo <= 0 or tasa <= 0:
                continue
            i_m = tasa_a_periodo(tasa, tt, tp_, tc, "Mensual")
            comision = monto * com_pct / 100.0 + gastos
            meses_uso = min(plazo, horizonte) if horizonte > 0 else plazo
            flujos = [0.0] * (plazo + 1)
            intereses = 0.0
            if tipo.startswith("Crédito con cuotas") or tipo.startswith("Leasing"):
                cuota, df_am = tabla_amortizacion(monto, i_m, plazo)
                flujos[0] = monto - comision
                for k in range(1, plazo + 1):
                    flujos[k] = -cuota
                flujos[plazo] -= opcion
                intereses = df_am["Interés ($)"].sum()
                int_horiz = df_am["Interés ($)"].iloc[:meses_uso].sum()
                cuota_txt = fmt_currency(cuota)
            elif tipo.startswith("Crédito con interés"):
                flujos[0] = monto - comision
                for k in range(1, plazo + 1):
                    flujos[k] = -monto * i_m
                flujos[plazo] -= monto
                intereses = monto * i_m * plazo
                int_horiz = monto * i_m * meses_uso
                cuota_txt = fmt_currency(monto * i_m) + " (solo interés)"
            elif tipo.startswith("Pago único"):
                flujos = [monto - comision] + [0.0] * (plazo - 1) + [-monto * (1 + i_m) ** plazo]
                intereses = monto * ((1 + i_m) ** plazo - 1)
                int_horiz = monto * ((1 + i_m) ** meses_uso - 1)
                cuota_txt = f"{fmt_currency(monto * (1 + i_m) ** plazo)} al vencimiento"
            elif tipo.startswith("Factoring"):
                # interés compuesto del período descontado por anticipado
                descuento = monto * ((1 + i_m) ** plazo - 1) / (1 + i_m) ** plazo
                flujos = [monto - descuento - comision] + [0.0] * (plazo - 1) + [-monto]
                intereses = descuento
                int_horiz = descuento
                cuota_txt = "Sin cuotas (lo paga el deudor al vencimiento)"
            else:
                flujos[0] = monto - comision
                for k in range(1, plazo + 1):
                    flujos[k] = -monto * i_m
                flujos[plazo] -= monto
                intereses = monto * i_m * plazo
                int_horiz = monto * i_m * meses_uso
                cuota_txt = fmt_currency(monto * i_m) + " por mes (si se usa todo)"
            tir_m = npf.irr(flujos)
            cae = (1 + tir_m) ** 12 - 1 if tir_m is not None and not math.isnan(tir_m) else float("nan")
            nombre = nom.strip() or f"Alternativa {a+1}"
            resultados.append({"Alternativa": nombre, "Instrumento": tipo.split(" (")[0], "Monto ($)": monto,
                               "Plazo (meses)": plazo, "Tasa mensual efectiva (%)": i_m,
                               "TEA nominal (%)": (1 + i_m) ** 12 - 1, "Comisiones y gastos ($)": comision,
                               "Fondos netos recibidos ($)": flujos[0],
                               "Intereses en todo el plazo ($)": intereses,
                               f"Costo en el horizonte ({meses_uso} m) ($)": int_horiz + comision,
                               "Costo total ($)": intereses + comision, "CAE (%)": cae,
                               "CAE después de impuestos (%)": cae * (1 - t_comp),
                               "Costo total después de impuestos ($)": (intereses + comision) * (1 - t_comp),
                               "Cuota / pago": cuota_txt, "Garantías / restricciones": garantia or "—"})
            for k, f in enumerate(flujos):
                flujos_tab.append({"Alternativa": nombre, "Mes": k, "Flujo neto ($)": f})
        if resultados:
            df_r = pd.DataFrame(resultados)
            col_h = [c for c in df_r.columns if c.startswith("Costo en el horizonte")]
            if len(col_h) > 1:
                df_r["Costo en el horizonte ($)"] = df_r[col_h].bfill(axis=1).iloc[:, 0]
                df_r = df_r.drop(columns=col_h)
            elif col_h:
                df_r = df_r.rename(columns={col_h[0]: "Costo en el horizonte ($)"})
            mejor = df_r.loc[df_r["CAE (%)"].idxmin()] if df_r["CAE (%)"].notna().any() else None
            if mejor is not None:
                st.success(f"Menor costo efectivo: **{mejor['Alternativa']}** · CAE {fmt_tasa(mejor['CAE (%)'], 2)} · "
                           f"costo en el horizonte {fmt_currency(mejor['Costo en el horizonte ($)'])}")
            mostrar_tabla(df_r, "comparacion_financiamiento.xlsx", "Comparación", "Comparación de alternativas")
            mostrar_tabla(pd.DataFrame(flujos_tab), "flujos_financiamiento.xlsx", "Flujos",
                          "Flujos netos por alternativa (+ recibe, − paga)")
            st.caption("Regla de decisión: financiar solo si la rentabilidad esperada supera el costo efectivo (R > C). "
                       "Considera además calce de plazos, garantías, covenants (p. ej., liquidez > 1,5), flexibilidad y "
                       "relación con clientes (factoring).")
        elif n_alt > 0:
            st.info("Completa monto, plazo y tasa de cada alternativa.")
        else:
            st.info("Indica cuántas alternativas quieres comparar.")

    # ---------- Bonos ----------
    with f5:
        st.latex(r"P = C\cdot\frac{1-(1+y)^{-n}}{y} + \frac{VN}{(1+y)^{n}} \qquad C = VN\cdot\frac{\text{tasa cupón}}{m}")
        st.caption("Si el rendimiento exigido (YTM) supera la tasa cupón, el bono se coloca bajo la par (con descuento); "
                   "si es menor, sobre la par (con premio).")
        c1, c2, c3 = st.columns(3)
        with c1:
            vn = smart_num_input("Valor nominal por bono ($):", key="m11b_vn")
            cupon = smart_num_input("Tasa cupón anual (%):", key="m11b_cup", is_currency=False, is_percent=True)
            ytm = smart_num_input("YTM / rendimiento exigido anual (%):", key="m11b_ytm", is_currency=False, is_percent=True)
        with c2:
            anos_b = smart_num_input("Plazo (años):", key="m11b_anos", is_currency=False)
            m_b = st.selectbox("Pagos de cupón por año:", [1, 2, 4, 12], index=1, key="m11b_m")
            conv = st.selectbox("Conversión de la YTM a tasa del período:", ["Proporcional (YTM / m)", "Equivalente efectiva"],
                                key="m11b_conv")
        with c3:
            neto_obj = smart_num_input("Monto NETO a recaudar ($):", key="m11b_obj")
            gastos_pct = smart_num_input("Costos de emisión (% del monto bruto):", key="m11b_gas",
                                         is_currency=False, is_percent=True)
        n_b = int(round(anos_b * m_b))
        if vn > 0 and n_b > 0 and ytm > 0:
            y_p = ytm / 100.0 / m_b if conv.startswith("Proporcional") else (1 + ytm / 100.0) ** (1 / m_b) - 1
            c_p = vn * cupon / 100.0 / m_b
            precio = vp_anualidad(c_p, y_p, n_b) + vn / (1 + y_p) ** n_b
            m1, m2, m3 = st.columns(3)
            m1.metric("Precio de emisión por bono", fmt_currency(precio))
            m2.metric("Precio (% del nominal)", pct(precio / vn, 2))
            m3.metric("Cupón por período", fmt_currency(c_p))
            st.write("• Se coloca " + ("**bajo la par** (descuento)" if precio < vn - 1e-9 else
                                        "**sobre la par** (premio)" if precio > vn + 1e-9 else "**a la par**"))
            df_b = tabla_flujos([(t, c_p + (vn if t == n_b else 0.0)) for t in range(1, n_b + 1)], y_p, n_b)
            mostrar_tabla(df_b, "precio_bono.xlsx", "Bono", "Flujos del bono descontados a la YTM (por bono)")
            if neto_obj > 0:
                g = gastos_pct / 100.0
                bruto_req = neto_obj / (1 - g) if g < 1 else float("nan")
                n_bonos = math.ceil(bruto_req / precio - 1e-9)
                bruto = n_bonos * precio
                neto = bruto * (1 - g)
                flujos_e = [neto] + [-c_p * n_bonos] * (n_b - 1) + [-(c_p + vn) * n_bonos]
                tir_p = npf.irr(flujos_e)
                kd_anual = (1 + tir_p) ** m_b - 1
                st.markdown("#### Emisión")
                e1, e2, e3, e4 = st.columns(4)
                e1.metric("Monto bruto requerido", fmt_currency(bruto_req))
                e2.metric("Bonos a emitir", fmt_num(n_bonos))
                e3.metric("Neto efectivamente recibido", fmt_currency(neto))
                e4.metric("Costo efectivo anual (TIR)", pct(kd_anual, 4))
                st.write(f"• Bonos exactos: {fmt_num(bruto_req / precio, 4)} → se redondea hacia arriba a {fmt_num(n_bonos)}. "
                         f"Deuda nominal a devolver: **{fmt_currency(n_bonos * vn)}** · costos de emisión: "
                         f"**{fmt_currency(bruto * g)}** · TIR por período: {fmt_tasa(tir_p)}")
                total_int = c_p * n_bonos * n_b
                st.write(f"• Costo financiero total = cupones + (nominal − neto recibido) = "
                         f"**{fmt_currency(total_int + n_bonos * vn - neto)}**")
                mostrar_tabla(pd.DataFrame([{"Período": k, "Flujo para la empresa ($)": f} for k, f in enumerate(flujos_e)]),
                              "flujos_emision.xlsx", "Emisión", "Flujos de la emisión para la empresa (+ recibe, − paga)")
        else:
            st.info("Ingresa valor nominal, YTM y plazo.")

    # ---------- Factoring ----------
    with f6:
        st.caption("Neto recibido = anticipo − comisión (aforo) − intereses. El costo efectivo se mide sobre el neto recibido "
                   "y se anualiza según el plazo.")
        c1, c2, c3 = st.columns(3)
        with c1:
            fact = smart_num_input("Valor nominal de las facturas ($):", key="m11f_vn")
            ant_pct = smart_num_input("Anticipo (% del nominal):", key="m11f_ant", is_currency=False, is_percent=True)
        with c2:
            com_f = smart_num_input("Comisión / aforo (% del nominal):", key="m11f_com", is_currency=False, is_percent=True)
            t_f = smart_num_input("Tasa de descuento (% mensual sobre el anticipo):", key="m11f_t",
                                  is_currency=False, is_percent=True)
        with c3:
            dias_f = smart_num_input("Plazo de las facturas (días):", key="m11f_d", is_currency=False)
            reg_f = st.selectbox("Cálculo del interés:", ["Simple (tasa × meses)", "Compuesto (1+i)^n − 1"], key="m11f_reg")
        if fact > 0 and ant_pct > 0 and dias_f > 0:
            meses_f = dias_f / 30.0
            ant = fact * ant_pct / 100.0
            com = fact * com_f / 100.0
            inter = ant * t_f / 100.0 * meses_f if reg_f.startswith("Simple") else ant * ((1 + t_f / 100.0) ** meses_f - 1)
            neto = ant - com - inter
            costo = com + inter
            tasa_per = costo / neto if neto > 0 else float("nan")
            tea_f = (1 + tasa_per) ** (360 / dias_f) - 1 if neto > 0 else float("nan")
            tem_f = (1 + tasa_per) ** (30 / dias_f) - 1 if neto > 0 else float("nan")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Anticipo", fmt_currency(ant))
            m2.metric("Neto recibido hoy", fmt_currency(neto))
            m3.metric("Costo financiero total", fmt_currency(costo))
            m4.metric("TEA del factoring", pct(tea_f, 2))
            df_fa = pd.DataFrame([
                {"Concepto": "Valor nominal de facturas", "Monto ($)": fact, "Base": "—"},
                {"Concepto": "Anticipo", "Monto ($)": ant, "Base": f"{fmt_num(ant_pct)}% del nominal"},
                {"Concepto": "(−) Comisión / aforo", "Monto ($)": -com, "Base": f"{fmt_num(com_f)}% del nominal"},
                {"Concepto": "(−) Intereses", "Monto ($)": -inter, "Base": f"{fmt_num(t_f)}% mensual × {fmt_num(meses_f, 2)} meses sobre el anticipo"},
                {"Concepto": "Neto recibido", "Monto ($)": neto, "Base": "Anticipo − comisión − intereses"},
                {"Concepto": "Saldo retenido (se libera al cobro)", "Monto ($)": fact - ant, "Base": f"{fmt_num(100 - ant_pct)}% del nominal"},
                {"Concepto": "Costo financiero total", "Monto ($)": costo, "Base": "Comisión + intereses"}])
            mostrar_tabla(df_fa, "factoring.xlsx", "Factoring", "Liquidación del factoring")
            st.write(f"• Costo del período: {fmt_tasa(tasa_per)} · TEM equivalente: {fmt_tasa(tem_f)} · "
                     f"TEA (año de 360 días): {fmt_tasa(tea_f)}")
            st.caption("Es financiamiento de corto plazo: barato en monto absoluto, caro en tasa anual. No calza con "
                       "inversiones de largo plazo (CAPEX) y sin recurso traslada el riesgo de no pago al factor.")
        else:
            st.info("Ingresa el valor de las facturas, el anticipo y el plazo.")

    # ---------- Capital de trabajo ----------
    with f2:
        st.latex(r"CCE = PPI + PPC - PPP \qquad CTN = AC - PC")
        c1, c2, c3 = st.columns(3)
        with c1:
            ventas = smart_num_input("Ventas anuales ($):", key="m11c_v")
            costo_v = smart_num_input("Costo de ventas anual ($):", key="m11c_cv")
            dias = smart_num_input("Días del año (360 o 365):", key="m11c_d", is_currency=False)
        with c2:
            inv = smart_num_input("Inventario promedio ($):", key="m11c_inv")
            cxc = smart_num_input("Cuentas por cobrar promedio ($):", key="m11c_cxc")
            cxp = smart_num_input("Cuentas por pagar promedio ($):", key="m11c_cxp")
        with c3:
            ac = smart_num_input("Activo corriente ($):", key="m11c_ac")
            pc_ = smart_num_input("Pasivo corriente ($):", key="m11c_pc")
            efe = smart_num_input("Efectivo y equivalentes ($):", key="m11c_efe")
        if dias > 0 and (ventas > 0 or costo_v > 0):
            ppi = inv / costo_v * dias if costo_v else 0.0
            ppc = cxc / ventas * dias if ventas else 0.0
            ppp = cxp / costo_v * dias if costo_v else 0.0
            cce = ppi + ppc - ppp
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Período promedio de inventario", f"{fmt_num(ppi, 1)} días")
            m2.metric("Período promedio de cobro", f"{fmt_num(ppc, 1)} días")
            m3.metric("Período promedio de pago", f"{fmt_num(ppp, 1)} días")
            m4.metric("Ciclo de conversión del efectivo", f"{fmt_num(cce, 1)} días")
            gasto_diario = costo_v / dias if costo_v else 0.0
            st.write(f"• Necesidad de financiar el ciclo ≈ costo diario × CCE = **{fmt_currency(gasto_diario * max(cce, 0))}**")
            filas = [{"Indicador": "Rotación de inventario (veces)", "Fórmula": "Costo de ventas / Inventario",
                      "Valor": costo_v / inv if inv else float("nan")},
                     {"Indicador": "Rotación de cuentas por cobrar (veces)", "Fórmula": "Ventas / CxC",
                      "Valor": ventas / cxc if cxc else float("nan")},
                     {"Indicador": "Rotación de cuentas por pagar (veces)", "Fórmula": "Costo de ventas / CxP",
                      "Valor": costo_v / cxp if cxp else float("nan")},
                     {"Indicador": "PPI (días)", "Fórmula": "Inventario / Costo de ventas × días", "Valor": ppi},
                     {"Indicador": "PPC (días)", "Fórmula": "CxC / Ventas × días", "Valor": ppc},
                     {"Indicador": "PPP (días)", "Fórmula": "CxP / Costo de ventas × días", "Valor": ppp},
                     {"Indicador": "CCE (días)", "Fórmula": "PPI + PPC − PPP", "Valor": cce}]
            if ac > 0 and pc_ > 0:
                filas += [{"Indicador": "Capital de trabajo neto ($)", "Fórmula": "AC − PC", "Valor": ac - pc_},
                          {"Indicador": "Liquidez corriente (veces)", "Fórmula": "AC / PC", "Valor": ac / pc_},
                          {"Indicador": "Prueba ácida (veces)", "Fórmula": "(AC − Inventario) / PC", "Valor": (ac - inv) / pc_},
                          {"Indicador": "Razón de efectivo (veces)", "Fórmula": "Efectivo / PC", "Valor": efe / pc_}]
            df_ct = pd.DataFrame(filas)
            st.markdown("#### Indicadores de capital de trabajo")
            disp = df_ct.copy()
            disp["Valor"] = [fmt_currency(v) if "($)" in i else fmt_num(v, 2) for i, v in zip(df_ct["Indicador"], df_ct["Valor"])]
            st.dataframe(disp, hide_index=True)
            excel_download(df_ct, "Capital de trabajo", "capital_de_trabajo.xlsx", "📥 Descargar Excel (capital_de_trabajo.xlsx)")
            st.caption("Reducir el CCE (cobrar antes, rotar más el inventario, negociar plazos con proveedores sin "
                       "perder descuentos por pronto pago) libera caja sin endeudarse.")
        else:
            st.info("Ingresa ventas, costo de ventas y días del año.")

    # ---------- Presupuesto de caja ----------
    with f3:
        st.caption("Saldo final = saldo inicial + ingresos − egresos. Si cae bajo el saldo mínimo, se requiere financiamiento.")
        c1, c2, c3 = st.columns(3)
        with c1:
            unidad = st.selectbox("Período:", ["Mes", "Semana"], key="m11p_u",
                                  help="La proyección semanal a 13 semanas es la práctica recomendada para tesorería.")
            n_p = int(smart_num_input("Número de períodos (1 a 52):", key="m11p_n", is_currency=False))
        with c2:
            saldo0 = smart_num_input("Saldo inicial de caja ($):", key="m11p_s0")
        with c3:
            minimo = smart_num_input("Saldo mínimo deseado ($):", key="m11p_min")
        tasa_cp = smart_num_input("Tasa del financiamiento de corto plazo (% por período, opcional):", key="m11p_t",
                                  is_currency=False, is_percent=True) / 100.0
        n_p = max(0, min(n_p, 52))
        if n_p > 0:
            ed = st.data_editor(pd.DataFrame({"Mes": list(range(1, n_p + 1)), "Ingresos ($)": [0.0] * n_p,
                                              "Egresos ($)": [0.0] * n_p}).rename(columns={"Mes": unidad}),
                                hide_index=True, num_rows="fixed", disabled=[unidad], key=f"m11p_ed_{n_p}_{unidad}")
            ed = ed.rename(columns={unidad: "Mes"})
            if (ed[["Ingresos ($)", "Egresos ($)"]].fillna(0).abs().sum().sum()) > 0:
                saldo, deuda, filas = saldo0, 0.0, []
                for _, r in ed.fillna(0).iterrows():
                    interes = deuda * tasa_cp
                    flujo = r["Ingresos ($)"] - r["Egresos ($)"] - interes
                    antes = saldo + flujo
                    pedir = max(0.0, minimo - antes)
                    pagar = min(deuda, max(0.0, antes - minimo)) if pedir == 0 else 0.0
                    deuda += pedir - pagar
                    saldo = antes + pedir - pagar
                    filas.append({"Mes": int(r["Mes"]), "Ingresos ($)": r["Ingresos ($)"], "Egresos ($)": r["Egresos ($)"],
                                  "Intereses CP ($)": interes, "Flujo neto ($)": flujo,
                                  "Saldo antes de financiar ($)": antes, "Financiamiento obtenido ($)": pedir,
                                  "Amortización ($)": pagar, "Deuda CP acumulada ($)": deuda, "Saldo final ($)": saldo})
                df_c = pd.DataFrame(filas)
                m1, m2 = st.columns(2)
                m1.metric("Máxima deuda de corto plazo requerida", fmt_currency(df_c["Deuda CP acumulada ($)"].max()))
                peor = df_c.loc[df_c["Saldo antes de financiar ($)"].idxmin()]
                st.caption(f"Punto más crítico: período {int(peor['Mes'])} con saldo antes de financiar "
                           f"{fmt_currency(peor['Saldo antes de financiar ($)'])}.")
                m2.metric("Saldo final del horizonte", fmt_currency(df_c["Saldo final ($)"].iloc[-1]))
                df_c = df_c.rename(columns={"Mes": unidad})
                mostrar_tabla(df_c, "presupuesto_caja.xlsx", "Caja", "Presupuesto de caja con financiamiento")
                st.line_chart(df_c.set_index(unidad)[["Saldo antes de financiar ($)", "Saldo final ($)"]])
            else:
                st.info("Ingresa los ingresos y egresos de cada mes.")
        else:
            st.info("Indica el número de meses.")

    # ---------- WACC ----------
    with f4:
        st.latex(r"WACC = \frac{E}{D+E}K_e + \frac{D}{D+E}K_d(1-T) \qquad K_d^{neto} = i(1-T)")
        c1, c2, c3 = st.columns(3)
        with c1:
            deuda_w = smart_num_input("Deuda (D, $):", key="m11w_d")
            kd = smart_num_input("Costo de la deuda antes de impuestos (Kd, %):", key="m11w_kd", is_currency=False, is_percent=True)
        with c2:
            patr = smart_num_input("Patrimonio (E, $):", key="m11w_e")
            ke = smart_num_input("Costo del patrimonio (Ke, %):", key="m11w_ke", is_currency=False, is_percent=True)
        with c3:
            t_imp = smart_num_input("Tasa de impuesto (T, %):", key="m11w_t", is_currency=False, is_percent=True)
            roa = smart_num_input("Rentabilidad del proyecto/activos (R, %, opcional):", key="m11w_r",
                                  is_currency=False, is_percent=True)
        if deuda_w + patr > 0 and (kd > 0 or ke > 0):
            v = deuda_w + patr
            kd_n = kd / 100.0 * (1 - t_imp / 100.0)
            wacc = patr / v * ke / 100.0 + deuda_w / v * kd_n
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Kd después de impuestos", pct(kd_n, 2))
            m2.metric("WACC", pct(wacc, 2))
            m3.metric("Deuda / Patrimonio", fmt_num(deuda_w / patr, 2) if patr else "—")
            m4.metric("Deuda / Activos", pct(deuda_w / v, 2))
            df_w = pd.DataFrame([
                {"Fuente": "Deuda", "Monto ($)": deuda_w, "Peso (%)": deuda_w / v, "Costo antes de impuestos (%)": kd / 100.0,
                 "Costo después de impuestos (%)": kd_n, "Aporte al WACC (%)": deuda_w / v * kd_n},
                {"Fuente": "Patrimonio", "Monto ($)": patr, "Peso (%)": patr / v, "Costo antes de impuestos (%)": ke / 100.0,
                 "Costo después de impuestos (%)": ke / 100.0, "Aporte al WACC (%)": patr / v * ke / 100.0},
                {"Fuente": "Total", "Monto ($)": v, "Peso (%)": 1.0, "Costo antes de impuestos (%)": float("nan"),
                 "Costo después de impuestos (%)": float("nan"), "Aporte al WACC (%)": wacc}])
            mostrar_tabla(df_w, "wacc.xlsx", "WACC", "Costo de capital promedio ponderado")
            if roa > 0:
                r = roa / 100.0
                if r > wacc:
                    st.success(f"R = {pct(r, 2)} > WACC = {pct(wacc, 2)}: el proyecto crea valor.")
                else:
                    st.error(f"R = {pct(r, 2)} ≤ WACC = {pct(wacc, 2)}: el proyecto destruye valor.")
                if patr > 0 and kd > 0:
                    roe = (r * v - kd / 100.0 * deuda_w) * (1 - t_imp / 100.0) / patr
                    roe_sin = r * (1 - t_imp / 100.0)
                    st.write(f"• Apalancamiento: ROE con deuda **{pct(roe, 2)}** vs. sin deuda **{pct(roe_sin, 2)}** "
                             f"→ efecto {'positivo' if roe > roe_sin else 'negativo'} (R {'>' if r > kd / 100 else '≤'} Kd).")
        else:
            st.info("Ingresa la deuda, el patrimonio y sus costos.")

# =====================================================================
# MÓDULO 12
# =====================================================================
if modulo == "12. Riesgo, Portafolios y Estructura de Capital":
    st.header("Riesgo, Portafolios y Estructura de Capital")
    r1, r7, r2, r4, r5, r8, r3, r6 = st.tabs(["📊 Portafolio de dos activos (Markowitz)", "🧺 Portafolio de N activos",
                                              "📈 CAPM y beta apalancada", "🏗️ WACC por escenarios",
                                              "🔧 Grados de apalancamiento (GAO, GAF, GAT)",
                                              "🧮 Escenarios de estructura (AF y EPS)",
                                              "⚖️ Deuda vs. patrimonio", "🎯 Estructura óptima (trade-off)"])

    # ---------- Portafolio ----------
    with r1:
        st.latex(r"E(R_p)=w_1E(R_1)+w_2E(R_2) \qquad \sigma_p=\sqrt{w_1^2\sigma_1^2+w_2^2\sigma_2^2+2w_1w_2\rho\sigma_1\sigma_2}")
        c1, c2, c3 = st.columns(3)
        with c1:
            e1 = smart_num_input("Retorno esperado activo 1 (%):", key="m12_e1", is_currency=False, is_percent=True) / 100.0
            s1 = smart_num_input("Desviación estándar activo 1 (%):", key="m12_s1", is_currency=False, is_percent=True) / 100.0
        with c2:
            e2 = smart_num_input("Retorno esperado activo 2 (%):", key="m12_e2", is_currency=False, is_percent=True) / 100.0
            s2 = smart_num_input("Desviación estándar activo 2 (%):", key="m12_s2", is_currency=False, is_percent=True) / 100.0
        with c3:
            rho_txt = st.text_input("Correlación ρ (entre −1 y 1):", value="", key="m12_rho")
            w1 = smart_num_input("Peso del activo 1 (%):", key="m12_w1", is_currency=False, is_percent=True) / 100.0
        rho = parse_latam_number(rho_txt) if rho_txt.strip() else None
        if rho is not None and not -1 <= rho <= 1:
            st.error("La correlación debe estar entre −1 y 1.")
        elif rho is not None and (s1 > 0 or s2 > 0):
            def port(w):
                var = w ** 2 * s1 ** 2 + (1 - w) ** 2 * s2 ** 2 + 2 * w * (1 - w) * rho * s1 * s2
                return w * e1 + (1 - w) * e2, math.sqrt(max(var, 0.0))
            er, sp = port(w1)
            den = s1 ** 2 + s2 ** 2 - 2 * rho * s1 * s2
            w_min = min(1.0, max(0.0, (s2 ** 2 - rho * s1 * s2) / den)) if den > 0 else 0.5
            er_m, sp_m = port(w_min)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("E(Rp) con tus pesos", pct(er, 2))
            m2.metric("σp con tus pesos", pct(sp, 2))
            m3.metric("Peso activo 1 de mínima varianza", pct(w_min, 2))
            m4.metric("σ mínima alcanzable", pct(sp_m, 2))
            sp_lin = w1 * s1 + (1 - w1) * s2
            st.write(f"• Reducción de riesgo por diversificación con tus pesos: **{pct(sp_lin - sp, 2)}** "
                     f"(σ ponderada simple {pct(sp_lin, 2)} vs. σp {pct(sp, 2)})."
                     + (" Con ρ = +1 no hay reducción: el riesgo es solo el promedio ponderado." if abs(rho - 1) < 1e-12 else ""))
            front = pd.DataFrame([{"Peso activo 1 (%)": w / 20, "Peso activo 2 (%)": 1 - w / 20,
                                   "Retorno esperado (%)": port(w / 20)[0], "Riesgo σ (%)": port(w / 20)[1]}
                                  for w in range(0, 21)])
            front["Eficiente"] = ["Sí" if r_ >= er_m - 1e-12 else "No (dominado)" for r_ in front["Retorno esperado (%)"]]
            st.scatter_chart(front, x="Riesgo σ (%)", y="Retorno esperado (%)")
            mostrar_tabla(front, "frontera_dos_activos.xlsx", "Frontera", "Combinaciones de riesgo y retorno")
        else:
            st.info("Ingresa retornos, desviaciones estándar y correlación.")

    # ---------- Portafolio N activos ----------
    with r7:
        st.latex(r"E(R_p)=\sum w_iE(R_i)\qquad \sigma_p^2=\sum_i\sum_j w_iw_j\rho_{ij}\sigma_i\sigma_j")
        n_a = int(smart_num_input("Número de activos (2 a 6):", key="m12n_n", is_currency=False))
        n_a = max(0, min(n_a, 6))
        if n_a >= 2:
            st.markdown("**Activos** (retorno y σ en %)")
            ed_a = st.data_editor(pd.DataFrame({"Activo": [f"Activo {k}" for k in range(1, n_a + 1)],
                                                "Retorno esperado (%)": [0.0] * n_a, "σ (%)": [0.0] * n_a,
                                                "Peso propuesto (%)": [0.0] * n_a}),
                                  hide_index=True, num_rows="fixed", key=f"m12n_a_{n_a}").fillna(0)
            nombres = [str(x) for x in ed_a["Activo"]]
            st.markdown("**Correlaciones entre pares** (completa el triángulo superior; la diagonal es 1)")
            pares = [(i, j) for i in range(n_a) for j in range(i + 1, n_a)]
            ed_c = st.data_editor(pd.DataFrame({"Par": [f"{nombres[i]} – {nombres[j]}" for i, j in pares],
                                                "ρ": [0.0] * len(pares)}),
                                  hide_index=True, num_rows="fixed", disabled=["Par"], key=f"m12n_c_{n_a}").fillna(0)
            mu = ed_a["Retorno esperado (%)"].to_numpy(dtype=float) / 100.0
            sg = ed_a["σ (%)"].to_numpy(dtype=float) / 100.0
            rho_m = [[1.0 if i == j else 0.0 for j in range(n_a)] for i in range(n_a)]
            for (i, j), r_ in zip(pares, ed_c["ρ"]):
                rho_m[i][j] = rho_m[j][i] = float(r_)
            if (sg > 0).all() and all(-1 <= float(r_) <= 1 for r_ in ed_c["ρ"]):
                cov = [[rho_m[i][j] * sg[i] * sg[j] for j in range(n_a)] for i in range(n_a)]
                def stats(w):
                    e = sum(w[i] * mu[i] for i in range(n_a))
                    v = sum(w[i] * w[j] * cov[i][j] for i in range(n_a) for j in range(n_a))
                    return e, math.sqrt(max(v, 0.0))
                paso = 0.02 if n_a <= 4 else 0.05
                k_max = int(round(1 / paso))
                def grid(n, k):
                    if n == 1:
                        yield (k,)
                        return
                    for a in range(k + 1):
                        for rest in grid(n - 1, k - a):
                            yield (a,) + rest
                carteras = []
                for comb in grid(n_a, k_max):
                    w = [c * paso for c in comb]
                    e, sd = stats(w)
                    carteras.append((w, e, sd))
                w_mv, e_mv, s_mv = min(carteras, key=lambda x: x[2])
                pesos_p = ed_a["Peso propuesto (%)"].to_numpy(dtype=float) / 100.0
                m1, m2 = st.columns(2)
                m1.metric("Mínima varianza: retorno", pct(e_mv, 2))
                m2.metric("Mínima varianza: σ", pct(s_mv, 2))
                st.write("• Pesos de mínima varianza: " + ", ".join(f"{nombres[i]} {pct(w_mv[i], 0)}" for i in range(n_a)))
                if abs(pesos_p.sum() - 1) < 1e-6:
                    e_p, s_p = stats(list(pesos_p))
                    s_lin = float((pesos_p * sg).sum())
                    st.success(f"Cartera propuesta: E(Rp) = **{pct(e_p, 2)}**, σp = **{pct(s_p, 2)}** "
                               f"(sin diversificar sería {pct(s_lin, 2)}: reducción de {pct(s_lin - s_p, 2)}).")
                    dom = [nombres[i] for i in range(n_a) if mu[i] <= e_p + 1e-12 and sg[i] > s_p]
                    if dom:
                        st.write("• La cartera domina a: " + ", ".join(dom) + " (igual o más retorno con menos riesgo).")
                elif pesos_p.sum() > 0:
                    st.warning(f"Los pesos propuestos suman {pct(pesos_p.sum(), 0)}; deben sumar 100%.")
                objetivo = smart_num_input("Retorno objetivo para la cartera eficiente (%):", key="m12n_obj",
                                           is_currency=False, is_percent=True) / 100.0
                if objetivo > 0:
                    cand = [c for c in carteras if c[1] >= objetivo - 1e-9]
                    if cand:
                        w_o, e_o, s_o = min(cand, key=lambda x: x[2])
                        st.info(f"Cartera eficiente para ≥ {pct(objetivo, 2)}: " +
                                ", ".join(f"{nombres[i]} {pct(w_o[i], 0)}" for i in range(n_a)) +
                                f" → E(Rp) {pct(e_o, 2)}, σp {pct(s_o, 2)}")
                    else:
                        st.warning("Ningún activo ni combinación alcanza ese retorno.")
                ef = {}
                for w, e, sd in carteras:
                    clave = round(e, 3)
                    if clave not in ef or sd < ef[clave][2]:
                        ef[clave] = (w, e, sd)
                front = pd.DataFrame([{**{f"Peso {nombres[i]} (%)": w[i] for i in range(n_a)},
                                       "Retorno esperado (%)": e, "Riesgo σ (%)": sd}
                                      for w, e, sd in sorted(ef.values(), key=lambda x: x[1]) if e >= e_mv - 1e-12])
                st.scatter_chart(front, x="Riesgo σ (%)", y="Retorno esperado (%)")
                mostrar_tabla(front, "frontera_eficiente.xlsx", "Frontera",
                              f"Frontera eficiente (rejilla de pesos cada {pct(paso, 0)})")
                st.caption("Interpretación de 'correlación' por activo en un enunciado: si el caso da un solo ρ por "
                           "instrumento, decláralo como supuesto y asígnalo a un par (ej. bonos–acciones).")
            else:
                st.info("Completa retornos, σ (mayores a 0) y correlaciones entre −1 y 1.")
        else:
            st.info("Indica el número de activos.")

    # ---------- Escenarios AF y EPS ----------
    with r8:
        st.latex(r"AF = \frac{EBIT}{EBIT - I}\qquad EPS = \frac{(EBIT - I)(1-T)}{N^{\circ}\ acciones}")
        c1, c2, c3 = st.columns(3)
        with c1:
            ebit_e = smart_num_input("EBIT ($):", key="m12e_ebit")
        with c2:
            t_e = smart_num_input("Tasa de impuesto (%):", key="m12e_t", is_currency=False, is_percent=True) / 100.0
        with c3:
            n_e = int(smart_num_input("Número de escenarios (1 a 6):", key="m12e_n", is_currency=False))
        unidad = st.selectbox("Unidades de las acciones respecto del dinero:",
                              ["Mismas unidades (EPS directo)", "Dinero en millones y acciones en miles (EPS × 1.000)",
                               "Dinero en millones y acciones en millones"], key="m12e_u")
        factor = 1000.0 if "miles" in unidad else 1.0
        n_e = max(0, min(n_e, 6))
        if n_e > 0:
            ed_e = st.data_editor(pd.DataFrame({"Escenario": [chr(65 + k) for k in range(n_e)],
                                                "Deuda ($)": [0.0] * n_e, "Tasa de interés (%)": [0.0] * n_e,
                                                "N° de acciones": [0.0] * n_e, "Patrimonio ($, opcional)": [0.0] * n_e}),
                                  hide_index=True, num_rows="fixed", key=f"m12e_ed_{n_e}").fillna(0)
            caida_e = smart_num_input("Caída del EBIT para prueba de estrés (%, opcional):", key="m12e_c",
                                      is_currency=False, is_percent=True) / 100.0
            if ebit_e > 0 and (ed_e["N° de acciones"] > 0).all():
                filas = []
                for _, r in ed_e.iterrows():
                    i_ = r["Deuda ($)"] * r["Tasa de interés (%)"] / 100.0
                    for etiqueta, eb in [("Base", ebit_e)] + ([("Estrés", ebit_e * (1 - caida_e))] if caida_e > 0 else []):
                        uai = eb - i_
                        un = uai - max(uai, 0) * t_e
                        filas.append({"Escenario": r["Escenario"], "Caso": etiqueta, "EBIT ($)": eb, "Intereses ($)": i_,
                                      "UAI ($)": uai, "Impuesto ($)": uai - un, "Utilidad neta ($)": un,
                                      "N° de acciones": r["N° de acciones"],
                                      "EPS ($ por acción)": un / r["N° de acciones"] * factor,
                                      "AF (veces)": eb / uai if uai > 0 else float("nan"),
                                      "Cobertura de intereses (veces)": eb / i_ if i_ > 0 else float("nan"),
                                      "ROE (%)": un / r["Patrimonio ($, opcional)"] if r["Patrimonio ($, opcional)"] > 0 else float("nan")})
                df_e = pd.DataFrame(filas)
                disp = df_e.copy()
                for col in disp.columns:
                    if col.endswith("($)"):
                        disp[col] = disp[col].apply(fmt_currency)
                    elif col.endswith("(%)"):
                        disp[col] = disp[col].apply(lambda x: pct(x, 2))
                    elif col in ("EPS ($ por acción)",):
                        disp[col] = disp[col].apply(lambda x: fmt_currency(round(x, 2)))
                    elif col in ("AF (veces)", "Cobertura de intereses (veces)", "N° de acciones"):
                        disp[col] = disp[col].apply(lambda x: fmt_num(x, 4))
                st.markdown("#### AF y EPS por escenario")
                st.dataframe(disp, hide_index=True)
                excel_download(df_e, "AF y EPS", "af_eps_escenarios.xlsx", "📥 Descargar Excel (af_eps_escenarios.xlsx)")
                base = df_e[df_e["Caso"] == "Base"]
                st.bar_chart(base.set_index("Escenario")[["EPS ($ por acción)"]])
                if caida_e > 0:
                    st.caption("Compara la variación del EPS entre Base y Estrés: cuanto mayor el AF, más cae el EPS "
                               "(la deuda amplifica en ambos sentidos).")
                st.caption("Cobertura > 3 veces: holgada; 1,5–3: ajustada; < 1,5: riesgo de insolvencia.")
            else:
                st.info("Ingresa el EBIT y el número de acciones de cada escenario.")
        else:
            st.info("Indica el número de escenarios.")

    # ---------- CAPM ----------
    with r2:
        st.latex(r"K_e = R_f + \beta\,(R_m - R_f) \qquad \beta_L = \beta_U\left[1+(1-T)\frac{D}{E}\right]")
        c1, c2, c3 = st.columns(3)
        with c1:
            rf = smart_num_input("Tasa libre de riesgo Rf (%):", key="m12_rf", is_currency=False, is_percent=True) / 100.0
            rm = smart_num_input("Retorno de mercado Rm (%):", key="m12_rm", is_currency=False, is_percent=True) / 100.0
        with c2:
            beta_u = smart_num_input("Beta desapalancada βU (o beta de la acción):", key="m12_bu", is_currency=False)
            t_c = smart_num_input("Tasa de impuesto (%):", key="m12_t", is_currency=False, is_percent=True) / 100.0
        with c3:
            d_e = smart_num_input("Razón deuda/patrimonio D/E (opcional):", key="m12_de", is_currency=False)
        if beta_u > 0 and rm > 0:
            beta_l = beta_u * (1 + (1 - t_c) * d_e)
            ke = rf + beta_l * (rm - rf)
            m1, m2, m3 = st.columns(3)
            m1.metric("Prima de mercado (Rm − Rf)", pct(rm - rf, 2))
            m2.metric("β apalancada", fmt_num(beta_l, 4))
            m3.metric("Ke (CAPM)", pct(ke, 2))
            tabla = pd.DataFrame([{"D/E": x / 4, "β apalancada": beta_u * (1 + (1 - t_c) * x / 4),
                                   "Ke (%)": rf + beta_u * (1 + (1 - t_c) * x / 4) * (rm - rf)} for x in range(0, 13)])
            mostrar_tabla(tabla, "beta_apalancamiento.xlsx", "Beta", "Efecto del apalancamiento en β y Ke")
            st.caption("Al subir D/E con el riesgo operativo constante, β y Ke suben: los accionistas exigen más por el "
                       "riesgo financiero. El CAPM solo premia el riesgo sistemático (β), no la volatilidad total.")
        else:
            st.info("Ingresa Rf, Rm y la beta.")

    # ---------- WACC por escenarios ----------
    with r4:
        st.latex(r"WACC=\frac{E}{V}K_e+\frac{D}{V}K_d(1-T) \qquad ROE=\left[ROA+(ROA-K_d)\frac{D}{E}\right](1-T)")
        st.markdown("**Tasa de descuento simple (sin financiamiento externo):** Rs = tasa libre de riesgo + primas por riesgo")
        q1, q2, q3, q4 = st.columns(4)
        with q1:
            tlr_s = smart_num_input("Tasa libre de riesgo (%):", key="m12s_tlr", is_currency=False, is_percent=True)
        with q2:
            inf_s = smart_num_input("Inflación esperada (%):", key="m12s_inf", is_currency=False, is_percent=True)
        with q3:
            dev_s = smart_num_input("Devaluación (%):", key="m12s_dev", is_currency=False, is_percent=True)
        with q4:
            co_s = smart_num_input("Costo de oportunidad (%):", key="m12s_co", is_currency=False, is_percent=True)
        if tlr_s > 0:
            st.write(f"• **Rs = {fmt_num(tlr_s + inf_s + dev_s + co_s, 2)}%**")
        st.markdown("---")
        c1, c2, c3 = st.columns(3)
        with c1:
            rf_w = smart_num_input("Rf (%):", key="m12w_rf", is_currency=False, is_percent=True) / 100.0
            prima_w = smart_num_input("Prima de mercado Rm − Rf (%):", key="m12w_pr", is_currency=False, is_percent=True) / 100.0
        with c2:
            beta_w = smart_num_input("Beta (β):", key="m12w_b", is_currency=False)
            tipo_b = st.selectbox("La beta ingresada es:", ["Apalancada a la D/E actual", "Desapalancada (βU, negocio puro)"],
                                  key="m12w_tb")
            de_act = smart_num_input("D/E actual de esa beta (si es apalancada):", key="m12w_de0", is_currency=False)
        with c3:
            kd_w = smart_num_input("Kd antes de impuestos (%):", key="m12w_kd", is_currency=False, is_percent=True) / 100.0
            t_w = smart_num_input("Tasa de impuesto (%):", key="m12w_t", is_currency=False, is_percent=True) / 100.0
            roa_w = smart_num_input("ROA / rendimiento operativo (%, opcional):", key="m12w_roa", is_currency=False, is_percent=True) / 100.0
        n_esc = int(smart_num_input("Número de escenarios (1 a 5):", key="m12w_n", is_currency=False))
        n_esc = max(0, min(n_esc, 5))
        deudas = []
        cols_e = st.columns(max(n_esc, 1))
        for k in range(n_esc):
            with cols_e[k]:
                deudas.append(smart_num_input(f"% deuda escenario {chr(65 + k)}:", key=f"m12w_d{k}",
                                              is_currency=False, is_percent=True) / 100.0)
        if beta_w > 0 and prima_w > 0 and n_esc > 0:
            beta_u_w = beta_w / (1 + (1 - t_w) * de_act) if tipo_b.startswith("Apalancada") else beta_w
            ke_base = rf_w + beta_w * prima_w
            kd_n = kd_w * (1 - t_w)
            filas = []
            for k, dv in enumerate(deudas):
                if not 0 <= dv < 1:
                    continue
                de = dv / (1 - dv)
                bl = beta_u_w * (1 + (1 - t_w) * de)
                ke_r = rf_w + bl * prima_w
                fila = {"Escenario": chr(65 + k), "D/V (%)": dv, "E/V (%)": 1 - dv, "D/E": de,
                        "Ke con β constante (%)": ke_base,
                        "WACC con β constante (%)": (1 - dv) * ke_base + dv * kd_n,
                        "β reapalancada": bl, "Ke con β reapalancada (%)": ke_r,
                        "WACC con β reapalancada (%)": (1 - dv) * ke_r + dv * kd_n}
                if roa_w > 0:
                    fila["ROE (%)"] = (roa_w + (roa_w - kd_w) * de) * (1 - t_w)
                    fila["Apalancamiento"] = "Positivo" if roa_w > kd_w else ("Negativo" if roa_w < kd_w else "Neutro")
                filas.append(fila)
            m1, m2, m3 = st.columns(3)
            m1.metric("Ke (CAPM) con la β ingresada", pct(ke_base, 2))
            m2.metric("Kd después de impuestos", pct(kd_n, 2))
            m3.metric("β desapalancada", fmt_num(beta_u_w, 4))
            if filas:
                df_w = pd.DataFrame(filas)
                mostrar_tabla(df_w, "wacc_escenarios.xlsx", "WACC", "WACC por estructura de capital")
                st.caption("β constante: método simplificado (mismo Ke en todos los escenarios). β reapalancada (Hamada): "
                           "el Ke sube con la deuda porque los accionistas asumen más riesgo financiero; es el criterio "
                           "consistente con la teoría (Modigliani-Miller). El apalancamiento es positivo si ROA > Kd "
                           "(ambos antes de impuestos) o, equivalentemente, ROA(1−T) > Kd(1−T).")
        else:
            st.info("Ingresa Rf, prima de mercado, beta y los escenarios de deuda.")

    # ---------- Grados de apalancamiento ----------
    with r5:
        st.latex(r"GAO=\frac{MC}{EBIT}\qquad GAF=\frac{EBIT}{EBIT-I}\qquad GAT=GAO\cdot GAF")
        c1, c2, c3 = st.columns(3)
        with c1:
            v_g = smart_num_input("Ventas ($):", key="m12g_v")
            cv_pct = smart_num_input("Costos variables (% de ventas):", key="m12g_cv", is_currency=False, is_percent=True) / 100.0
        with c2:
            cf_g = smart_num_input("Costos fijos ($):", key="m12g_cf")
            int_g = smart_num_input("Intereses ($):", key="m12g_i")
        with c3:
            t_g = smart_num_input("Tasa de impuesto (%):", key="m12g_t", is_currency=False, is_percent=True) / 100.0
            acc_g = smart_num_input("N° de acciones (opcional, para UPA):", key="m12g_acc", is_currency=False)
            dv_g = smart_num_input("Variación de ventas a simular (%):", key="m12g_dv", is_currency=False, is_percent=True) / 100.0
        if v_g > 0:
            def eres(vv):
                mc = vv * (1 - cv_pct)
                ebit_ = mc - cf_g
                uai_ = ebit_ - int_g
                un_ = uai_ - max(uai_, 0) * t_g
                return {"Ventas ($)": vv, "Costos variables ($)": vv * cv_pct, "Margen de contribución ($)": mc,
                        "Costos fijos ($)": cf_g, "EBIT ($)": ebit_, "Intereses ($)": int_g,
                        "Utilidad antes de impuestos ($)": uai_, "Impuesto ($)": uai_ - un_, "Utilidad neta ($)": un_,
                        **({"UPA ($)": un_ / acc_g} if acc_g > 0 else {})}
            b = eres(v_g)
            if b["EBIT ($)"] == 0 or b["EBIT ($)"] - int_g == 0:
                st.warning("EBIT o EBIT − intereses igual a cero: los grados no están definidos (punto de equilibrio).")
            else:
                gao = b["Margen de contribución ($)"] / b["EBIT ($)"]
                gaf = b["EBIT ($)"] / (b["EBIT ($)"] - int_g)
                m1, m2, m3 = st.columns(3)
                m1.metric("GAO", fmt_num(gao, 4))
                m2.metric("GAF", fmt_num(gaf, 4))
                m3.metric("GAT", fmt_num(gao * gaf, 4))
                st.write(f"• Por cada 1% de cambio en ventas: EBIT cambia {fmt_num(gao, 2)}% y la utilidad neta/UPA "
                         f"{fmt_num(gao * gaf, 2)}%.")
                if dv_g != 0:
                    e = eres(v_g * (1 + dv_g))
                    df_g2 = pd.DataFrame([{"Partida": k.replace(" ($)", ""), "Base ($)": b[k], "Escenario ($)": e[k],
                                           "Variación (%)": (e[k] - b[k]) / abs(b[k]) if b[k] else float("nan")} for k in b])
                    mostrar_tabla(df_g2, "grados_apalancamiento.xlsx", "Apalancamiento",
                                  f"Estado de resultados: base vs. ventas {'+' if dv_g > 0 else ''}{fmt_num(dv_g * 100, 2)}%")
                    st.caption(f"Verificación: Δ%EBIT / Δ%Ventas = {fmt_num(((e['EBIT ($)'] / b['EBIT ($)']) - 1) / dv_g, 4)} · "
                               f"Δ%UN / Δ%EBIT = {fmt_num(((e['Utilidad neta ($)'] / b['Utilidad neta ($)']) - 1) / ((e['EBIT ($)'] / b['EBIT ($)']) - 1), 4)} "
                               "(con impuesto proporcional coinciden con las fórmulas).")
                else:
                    df_b = pd.DataFrame([{"Partida": k.replace(" ($)", ""), "Monto ($)": v} for k, v in b.items()])
                    mostrar_tabla(df_b, "estado_resultados_base.xlsx", "Base", "Estado de resultados base")
                st.caption("Un GAT alto implica más oportunidad y más riesgo: las caídas de ventas se amplifican en la misma "
                           "proporción. Conviene un GAO alto solo con ventas estables y crecientes.")
        else:
            st.info("Ingresa ventas, % de costos variables, costos fijos e intereses.")

    # ---------- Deuda vs patrimonio ----------
    with r3:
        st.caption("Compara el impacto de financiar con deuda o con nuevas acciones sobre la utilidad de los dueños "
                   "actuales, el control, la cobertura de intereses y el riesgo.")
        c1, c2, c3 = st.columns(3)
        with c1:
            monto_x = smart_num_input("Monto a financiar ($):", key="m12d_m")
            ebit = smart_num_input("UAII / EBIT esperado después de la expansión ($):", key="m12d_ebit")
        with c2:
            i_d = smart_num_input("Tasa de la deuda anual (%):", key="m12d_i", is_currency=False, is_percent=True) / 100.0
            int_prev = smart_num_input("Intereses de deuda ya existente ($/año):", key="m12d_ip")
            t_x = smart_num_input("Tasa de impuesto (%):", key="m12d_t", is_currency=False, is_percent=True) / 100.0
        with c3:
            acc = smart_num_input("Acciones actuales (N°):", key="m12d_acc", is_currency=False)
            ced = smart_num_input("% del capital cedido a nuevos inversionistas:", key="m12d_ced",
                                  is_currency=False, is_percent=True) / 100.0
            pat = smart_num_input("Patrimonio actual ($, opcional para ROE):", key="m12d_pat")
        if monto_x > 0 and ebit != 0 and acc > 0 and 0 < ced < 1:
            nuevas = acc * ced / (1 - ced)
            int_d = int_prev + monto_x * i_d
            def esc(eb, deuda):
                inter = int_d if deuda else int_prev
                uai = eb - inter
                un = uai - max(uai, 0) * t_x
                n_acc = acc if deuda else acc + nuevas
                pat_f = (pat if deuda else pat + monto_x) if pat > 0 else float("nan")
                return {"Intereses ($)": inter, "Utilidad antes de impuestos ($)": uai, "Utilidad neta ($)": un,
                        "N° de acciones": n_acc, "UPA ($)": un / n_acc,
                        "ROE (%)": un / pat_f if pat > 0 else float("nan"),
                        "Cobertura de intereses (veces)": eb / inter if inter > 0 else float("nan"),
                        "Control de los dueños actuales (%)": 1.0 if deuda else 1 - ced}
            d_res, e_res = esc(ebit, True), esc(ebit, False)
            comp = pd.DataFrame([{"Indicador": k, "Deuda": d_res[k], "Patrimonio (acciones)": e_res[k]} for k in d_res])
            st.markdown("#### Comparación en el escenario esperado")
            disp = comp.copy()
            for col in ["Deuda", "Patrimonio (acciones)"]:
                disp[col] = [fmt_currency(v) if "($)" in k else pct(v, 2) if "(%)" in k else fmt_num(v, 2)
                             for k, v in zip(comp["Indicador"], comp[col])]
            st.dataframe(disp, hide_index=True)
            excel_download(comp, "Deuda vs patrimonio", "deuda_vs_patrimonio.xlsx",
                           "📥 Descargar Excel (deuda_vs_patrimonio.xlsx)")
            # punto de indiferencia en UPA
            n_d, n_e = acc, acc + nuevas
            ebit_ind = (n_e * int_d - n_d * int_prev) / (n_e - n_d)
            st.write(f"• **Punto de indiferencia** (misma UPA con ambas opciones): EBIT = **{fmt_currency(ebit_ind)}**. "
                     f"Sobre ese nivel conviene la deuda (apalancamiento positivo); bajo él, las acciones.")
            st.write(f"• Nuevas acciones a emitir: **{fmt_num(nuevas, 2)}** · costo anual de la deuda después de impuestos: "
                     f"**{pct(i_d * (1 - t_x), 2)}**")
            escenarios = pd.DataFrame([{"Variación del EBIT (%)": f, "EBIT ($)": ebit * (1 + f),
                                        "UPA con deuda ($)": esc(ebit * (1 + f), True)["UPA ($)"],
                                        "UPA con acciones ($)": esc(ebit * (1 + f), False)["UPA ($)"],
                                        "Cobertura con deuda (veces)": esc(ebit * (1 + f), True)["Cobertura de intereses (veces)"]}
                                       for f in [-0.5, -0.3, -0.1, 0.0, 0.1, 0.3]])
            mostrar_tabla(escenarios, "sensibilidad_ebit.xlsx", "Escenarios", "Sensibilidad al EBIT (riesgo financiero)")
            cob = d_res["Cobertura de intereses (veces)"]
            if not math.isnan(cob):
                st.caption(f"Cobertura con deuda de {fmt_num(cob, 2)} veces: "
                           + ("holgada (> 3)." if cob > 3 else "ajustada (1,5 a 3): riesgo ante caídas de ventas." if cob >= 1.5
                              else "insuficiente (< 1,5): alto riesgo de no pago."))
        else:
            st.info("Ingresa monto, EBIT, acciones actuales y el % de capital a ceder.")

if modulo == "12. Riesgo, Portafolios y Estructura de Capital":
    with r6:
        st.latex(r"V_L = V_U + T\cdot D - VP(\text{costos de insolvencia}) \qquad V = \frac{EBIT(1-T)}{WACC}")
        st.caption("Simula niveles de deuda. Para cada uno indica el Kd que exigirían los acreedores, la probabilidad de "
                   "dificultades financieras y el costo de quiebra. La estructura óptima es la de mayor valor / menor WACC.")
        c1, c2, c3 = st.columns(3)
        with c1:
            ebit_o = smart_num_input("EBIT anual esperado (perpetuo, $):", key="m12o_ebit")
            t_o = smart_num_input("Tasa de impuesto (%):", key="m12o_t", is_currency=False, is_percent=True) / 100.0
        with c2:
            rf_o = smart_num_input("Rf (%):", key="m12o_rf", is_currency=False, is_percent=True) / 100.0
            pr_o = smart_num_input("Prima de mercado (%):", key="m12o_pr", is_currency=False, is_percent=True) / 100.0
        with c3:
            bu_o = smart_num_input("Beta desapalancada βU:", key="m12o_bu", is_currency=False)
            n_o = int(smart_num_input("Niveles de deuda a simular (2 a 12):", key="m12o_n", is_currency=False))
        n_o = max(0, min(n_o, 12))
        if n_o >= 2:
            ed_o = st.data_editor(pd.DataFrame({"D/V (%)": [0.0] * n_o, "Kd antes de impuestos (%)": [0.0] * n_o,
                                                "Prob. de dificultades (%)": [0.0] * n_o,
                                                "Costo de quiebra (% de VU)": [0.0] * n_o}),
                                  hide_index=True, num_rows="fixed", key=f"m12o_ed_{n_o}")
            ed_o = ed_o.fillna(0)
            if ebit_o > 0 and bu_o > 0 and pr_o > 0 and (ed_o["D/V (%)"] > 0).any():
                ke_u = rf_o + bu_o * pr_o
                vu = ebit_o * (1 - t_o) / ke_u
                filas = []
                for _, r in ed_o.iterrows():
                    dv = r["D/V (%)"] / 100.0
                    if not 0 <= dv < 1:
                        continue
                    kd_o = r["Kd antes de impuestos (%)"] / 100.0
                    de = dv / (1 - dv)
                    bl = bu_o * (1 + (1 - t_o) * de)
                    ke = rf_o + bl * pr_o
                    wacc = (1 - dv) * ke + dv * kd_o * (1 - t_o)
                    v_wacc = ebit_o * (1 - t_o) / wacc if wacc > 0 else float("nan")
                    deuda = dv * v_wacc
                    pv_ins = r["Prob. de dificultades (%)"] / 100.0 * r["Costo de quiebra (% de VU)"] / 100.0 * vu
                    vl = vu + t_o * deuda - pv_ins
                    interes = deuda * kd_o
                    filas.append({"D/V (%)": dv, "D/E": de, "β apalancada": bl, "Ke (%)": ke,
                                  "Kd después de impuestos (%)": kd_o * (1 - t_o), "WACC (%)": wacc,
                                  "Valor por WACC ($)": v_wacc, "Deuda ($)": deuda,
                                  "Escudo fiscal T·D ($)": t_o * deuda, "VP costos de insolvencia ($)": pv_ins,
                                  "VL trade-off ($)": vl, "Intereses anuales ($)": interes,
                                  "Cobertura EBIT/Intereses": ebit_o / interes if interes > 0 else float("nan")})
                if filas:
                    df_o = pd.DataFrame(filas).sort_values("D/V (%)")
                    opt = df_o.loc[df_o["VL trade-off ($)"].idxmax()]
                    opt_w = df_o.loc[df_o["WACC (%)"].idxmin()]
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Valor sin deuda (VU)", fmt_currency(vu))
                    m2.metric("Óptimo trade-off (máx. VL)", f"D/V {pct(opt['D/V (%)'], 0)}")
                    m3.metric("Mínimo WACC", f"{pct(opt_w['WACC (%)'], 2)} con D/V {pct(opt_w['D/V (%)'], 0)}")
                    mostrar_tabla(df_o, "estructura_optima.xlsx", "Estructura", "Simulación de estructura de capital")
                    st.line_chart(df_o.set_index("D/V (%)")[["WACC (%)", "Ke (%)", "Kd después de impuestos (%)"]])
                    st.line_chart(df_o.set_index("D/V (%)")[["VL trade-off ($)"]])
                    st.markdown("#### Prueba de estrés (caída del EBIT)")
                    caida = smart_num_input("Caída del EBIT a simular (%):", key="m12o_caida", is_currency=False, is_percent=True) / 100.0
                    if caida > 0:
                        df_s = df_o[["D/V (%)", "Intereses anuales ($)"]].copy()
                        df_s["EBIT estresado ($)"] = ebit_o * (1 - caida)
                        df_s["Cobertura estresada (veces)"] = [ebit_o * (1 - caida) / i_ if i_ > 0 else float("nan")
                                                               for i_ in df_s["Intereses anuales ($)"]]
                        df_s["Diagnóstico"] = ["Sin deuda" if i_ == 0 else "Holgada (> 3)" if c_ > 3 else
                                               "Ajustada (1,5–3)" if c_ >= 1.5 else "Riesgo de insolvencia (< 1,5)"
                                               for i_, c_ in zip(df_s["Intereses anuales ($)"], df_s["Cobertura estresada (veces)"])]
                        mostrar_tabla(df_s, "prueba_estres.xlsx", "Estrés", "Cobertura de intereses bajo estrés")
                    st.caption("Si VL cae al seguir subiendo la deuda, los costos de insolvencia ya superan al escudo fiscal: "
                               "ese es el límite del trade-off. Empresas con flujos estables y activos tangibles (manufactura) "
                               "toleran más deuda que las tecnológicas, cuyos activos intangibles pierden valor en una quiebra.")
                else:
                    st.info("Completa la tabla con los niveles de deuda (D/V entre 0% y 99%).")
            else:
                st.info("Ingresa EBIT, prima de mercado, beta desapalancada y los niveles de deuda en la tabla.")
        else:
            st.info("Indica cuántos niveles de deuda quieres simular.")

st.markdown("---")
st.caption("Plataforma de Simulación e Ingeniería Financiera")
