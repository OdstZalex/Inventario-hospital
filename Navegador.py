import streamlit as st
import pandas as pd
import tempfile
import datetime
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Visualizador de Inventario", layout="wide")

# Estado global
if "ruta_excel" not in st.session_state:
    st.session_state.ruta_excel = None
if "df_original" not in st.session_state:
    st.session_state.df_original = None
if "ultima_actualizacion" not in st.session_state:
    st.session_state.ultima_actualizacion = None
if "frame" not in st.session_state:
    st.session_state.frame = 0
if "cargando" not in st.session_state:
    st.session_state.cargando = False

# Columnas a usar
COLUMNAS = [
    "LOTE ALMACEN", "CLAVE/CNIS", "TIPO", "DESCRIPCION",
    "ENTRADAS 2025", "SALIDAS", "INVENTARIO DISPONIBLE",
    "FECHA DE RECEPCIÓN", "FECHA DE CADUCIDAD"
]

# Frames del 🐇 animado
FRAMES = ["🐇💨", "🐇   ", "  🐇 ", "   🐇"]

# ---------------- INTERFAZ PRINCIPAL ----------------
st.title("📊 Visualizador de Inventario")

# Auto-refresh cada 2 min
st_autorefresh(interval=120 * 1000, key="refresh")

# 📂 Subir archivo Excel
archivo = st.file_uploader("Selecciona un archivo Excel (.xlsx o .xlsm)", type=["xlsx", "xlsm"])
if archivo:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
    tmp.write(archivo.getbuffer())
    st.session_state.ruta_excel = tmp.name


# -------- Funciones auxiliares --------
def formatear_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia y da formato a las columnas"""
    columnas_utiles = [c for c in COLUMNAS if c in df.columns]
    df = df[columnas_utiles]

    for col in df.columns:
        df[col] = df[col].astype(str).fillna("")

    # Formato de fechas
    for col in ["FECHA DE RECEPCIÓN", "FECHA DE CADUCIDAD"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime("%d/%m/%y").fillna("")

    return df


def cargar_excel():
    """Carga el Excel desde la ruta guardada en sesión"""
    try:
        st.session_state.cargando = True

        # Buscar fila de encabezados
        df_raw = pd.read_excel(
            st.session_state.ruta_excel,
            sheet_name="inventario (completo)",
            header=None,
            engine="openpyxl"
        )
        fila_headers = next(
            (i for i in range(10) if "LOTE" in df_raw.iloc[i].astype(str).str.upper().tolist()), 
            None
        )
        if fila_headers is None:
            st.error("❌ No se encontró fila de encabezados en la hoja 'inventario (completo)'")
            st.session_state.cargando = False
            return

        # Leer con encabezados correctos
        df = pd.read_excel(
            st.session_state.ruta_excel,
            sheet_name="inventario (completo)",
            header=fila_headers,
            dtype=str,
            engine="openpyxl"
        )
        df.columns = df.columns.str.strip()
        df = formatear_dataframe(df)

        st.session_state.df_original = df
        st.session_state.ultima_actualizacion = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        st.session_state.cargando = False

    except Exception as e:
        st.error(f"❌ No se pudo leer el archivo: {e}")
        st.session_state.cargando = False


# -------- Carga inicial / manual --------
if st.session_state.ruta_excel:
    if st.button("🐇 Actualizar ahora"):
        cargar_excel()

    if st.session_state.df_original is None:
        cargar_excel()


# -------- Mostrar datos --------
if st.session_state.df_original is not None:
    df = st.session_state.df_original.copy()

    # Estado de actualización
    if st.session_state.cargando:
        st.session_state.frame = (st.session_state.frame + 1) % len(FRAMES)
        st.info(f"{FRAMES[st.session_state.frame]} Actualizando datos...")
    else:
        st.success(f"🐇 Última actualización: {st.session_state.ultima_actualizacion}")

    # 🔎 Opciones de búsqueda
    st.subheader("🔎 Búsqueda")
    col1, col2, col3 = st.columns([1, 1, 1])

    resultados = df.copy()

    with col1:
        lote = st.text_input("Buscar por LOTE (texto parcial)")
        if lote:
            resultados = resultados[resultados["LOTE ALMACEN"].str.contains(lote, case=False, na=False)]
            if resultados.empty:
                st.warning("⚠️ No se encontraron artículos con ese número de lote en la base de datos")

    with col2:
        clave = st.text_input("Buscar por CLAVE/CNIS (texto parcial)")
        if clave:
            resultados = resultados[resultados["CLAVE/CNIS"].str.contains(clave, case=False, na=False)]
            if resultados.empty:
                st.warning("⚠️ No se encontraron artículos con esa clave en la base de datos")

    with col3:
        descripcion = st.text_input("Buscar por DESCRIPCION (texto parcial)")
        if descripcion:
            resultados = resultados[resultados["DESCRIPCION"].str.contains(descripcion, case=False, na=False)]
            if resultados.empty:
                st.warning("⚠️ No se encontraron artículos con esa descripción en la base de datos")
                    # 📅 Filtros por rango de fechas
    st.subheader("📅 Filtro por fechas")
    colf1, colf2 = st.columns(2)

    # Rango por FECHA DE RECEPCIÓN
    with colf1:
        st.markdown("**Por FECHA DE RECEPCIÓN**")
        fecha_rec_ini = st.date_input("Desde:", value=None, key="rec_ini")
        fecha_rec_fin = st.date_input("Hasta:", value=None, key="rec_fin")

        if fecha_rec_ini and fecha_rec_fin:
            resultados["FECHA DE RECEPCIÓN_DT"] = pd.to_datetime(resultados["FECHA DE RECEPCIÓN"], errors="coerce")
            mask = (resultados["FECHA DE RECEPCIÓN_DT"] >= pd.to_datetime(fecha_rec_ini)) & \
                   (resultados["FECHA DE RECEPCIÓN_DT"] <= pd.to_datetime(fecha_rec_fin))
            resultados = resultados[mask]
            resultados = resultados.drop(columns=["FECHA DE RECEPCIÓN_DT"])

    # Rango por FECHA DE CADUCIDAD
    with colf2:
        st.markdown("**Por FECHA DE CADUCIDAD**")
        fecha_cad_ini = st.date_input("Desde:", value=None, key="cad_ini")
        fecha_cad_fin = st.date_input("Hasta:", value=None, key="cad_fin")

        if fecha_cad_ini and fecha_cad_fin:
            resultados["FECHA DE CADUCIDAD_DT"] = pd.to_datetime(resultados["FECHA DE CADUCIDAD"], errors="coerce")
            mask = (resultados["FECHA DE CADUCIDAD_DT"] >= pd.to_datetime(fecha_cad_ini)) & \
                   (resultados["FECHA DE CADUCIDAD_DT"] <= pd.to_datetime(fecha_cad_fin))
            resultados = resultados[mask]
            resultados = resultados.drop(columns=["FECHA DE CADUCIDAD_DT"])

    # 🚨 Alerta de productos próximos a vencer (menos de 3 meses)
    if "FECHA DE CADUCIDAD" in resultados.columns:
        fechas_cad = pd.to_datetime(resultados["FECHA DE CADUCIDAD"], errors="coerce")
        hoy = pd.Timestamp.today()
        proximos = resultados[(fechas_cad - hoy).dt.days.between(0, 90)]

        if not proximos.empty:
            st.error("🚨 Atención: Hay productos que vencen en los próximos 3 meses")
            st.dataframe(proximos, use_container_width=True)


    # 📋 Mostrar tabla
    st.subheader("📋 Inventario")
    if resultados.empty:
        st.error("❌ No hay resultados para mostrar")
    else:
        st.dataframe(resultados, use_container_width=True)
