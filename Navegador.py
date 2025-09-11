import streamlit as st
import pandas as pd
import tempfile
import datetime
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Visualizador de Inventario", layout="wide")

# ---------------- ESTADO GLOBAL ----------------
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

# Columnas a usar en Inventario Total
COLUMNAS = [
    "LOTE ALMACEN", "CLAVE/CNIS", "TIPO", "DESCRIPCION",
    "ENTRADAS 2025", "SALIDAS", "INVENTARIO DISPONIBLE",
    "FECHA DE RECEPCIÓN", "FECHA DE CADUCIDAD"
]

# Frames del 🐇 animado
FRAMES = ["🐇💨", "🐇   ", "  🐇 ", "   🐇"]

# ---------------- MENÚ LATERAL ----------------
opcion = st.sidebar.radio("📂 Selecciona vista:", ["Inventario total", "Inventario mensual"])

# ---------------- FUNCIONES AUXILIARES ----------------
def formatear_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia y da formato a las columnas para Inventario Total"""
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
    """Carga el Excel desde la ruta guardada en sesión para Inventario Total"""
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


# ---------------- VISTA INVENTARIO TOTAL ----------------
if opcion == "Inventario total":
    st.title("📊 Visualizador de Inventario Total")

    # Auto-refresh cada 2 min
    st_autorefresh(interval=120 * 1000, key="refresh")

    # 📂 Subir archivo Excel
    archivo = st.file_uploader("Selecciona un archivo Excel (.xlsx o .xlsm)", type=["xlsx", "xlsm"], key="total")
    if archivo:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        tmp.write(archivo.getbuffer())
        st.session_state.ruta_excel = tmp.name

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

        # 📅 Filtros de fecha + alerta vencimiento
        st.subheader("📅 Filtro por fechas")
        colf1, colf2 = st.columns(2)

        with colf1:
            fecha_rec_ini = st.date_input("Recepción desde:", value=None, key="rec_ini")
            fecha_rec_fin = st.date_input("Recepción hasta:", value=None, key="rec_fin")
            if fecha_rec_ini and fecha_rec_fin:
                df_temp = pd.to_datetime(resultados["FECHA DE RECEPCIÓN"], errors="coerce")
                mask = (df_temp >= pd.to_datetime(fecha_rec_ini)) & (df_temp <= pd.to_datetime(fecha_rec_fin))
                resultados = resultados[mask]

        with colf2:
            fecha_cad_ini = st.date_input("Caducidad desde:", value=None, key="cad_ini")
            fecha_cad_fin = st.date_input("Caducidad hasta:", value=None, key="cad_fin")
            if fecha_cad_ini and fecha_cad_fin:
                df_temp = pd.to_datetime(resultados["FECHA DE CADUCIDAD"], errors="coerce")
                mask = (df_temp >= pd.to_datetime(fecha_cad_ini)) & (df_temp <= pd.to_datetime(fecha_cad_fin))
                resultados = resultados[mask]

        # 🚨 Alerta vencimiento 3 meses
        fechas_cad = pd.to_datetime(resultados["FECHA DE CADUCIDAD"], errors="coerce")
        proximos = resultados[(fechas_cad - pd.Timestamp.today()).dt.days.between(0, 90)]
        if not proximos.empty:
            st.error("🚨 Atención: Hay productos que vencen en los próximos 3 meses")
            st.dataframe(proximos, use_container_width=True)

        # 📋 Mostrar tabla
        st.subheader("📋 Inventario Total")
        if resultados.empty:
            st.error("❌ No hay resultados para mostrar")
        else:
            st.dataframe(resultados, use_container_width=True)

# ---------------- VISTA INVENTARIO MENSUAL ----------------
elif opcion == "Inventario mensual":
    st.title("📊 Inventario Mensual")

    archivo = st.file_uploader("Selecciona un archivo Excel (.xlsx o .xlsm)", type=["xlsx", "xlsm"], key="mensual")
    if archivo:
        df_raw = pd.read_excel(archivo, sheet_name=0, dtype=str, engine="openpyxl")  # primera hoja
        df_raw.columns = df_raw.columns.str.strip().str.upper()

        # Columnas esperadas
        columnas_necesarias = {
            "CLAVE/CNIS": "CLAVE/CNIS",
            "EXISTENCIA (SALDO EN KARDEX)": "SALDO KARDEX",
            "UNIDAD DE MEDIDA": "UNIDAD",
            "1ERO CONTEO": "CONTEO1",
            "2DO CONTEO": "CONTEO2",
            "3ER CONTEO": "CONTEO3",
            "SALDO REAL": "SALDO REAL",
            "LOTE": "LOTE",
            "FECHA DE CADUCIDAD": "FECHA CAD",
            "FECHA DE RECEPCIÓN": "FECHA REC"
        }

        cols_presentes = {orig: alias for orig, alias in columnas_necesarias.items() if orig in df_raw.columns}
        if not cols_presentes:
            st.error("❌ No se encontraron columnas requeridas en el archivo subido")
        else:
            df = df_raw[list(cols_presentes.keys())].rename(columns=cols_presentes)

            # Convertir fechas
            for col in ["FECHA CAD", "FECHA REC"]:
                if col in df.columns:
                    df[col] = pd.to_datetime(df[col], errors="coerce")

            resultados = df.copy()

            # 🔎 Buscar por LOTE
            lote = st.text_input("Buscar por LOTE (texto parcial)", key="lote_m")
            if lote:
                resultados = resultados[resultados["LOTE"].str.contains(lote, case=False, na=False)]

            # 📅 Filtros
            st.subheader("📅 Filtro por fechas")
            col1, col2 = st.columns(2)

            with col1:
                fecha_rec_ini = st.date_input("Recepción desde:", value=None, key="rec_ini_m")
                fecha_rec_fin = st.date_input("Recepción hasta:", value=None, key="rec_fin_m")
                if fecha_rec_ini and fecha_rec_fin and "FECHA REC" in resultados.columns:
                    mask = (resultados["FECHA REC"] >= pd.to_datetime(fecha_rec_ini)) & \
                           (resultados["FECHA REC"] <= pd.to_datetime(fecha_rec_fin))
                    resultados = resultados[mask]

            with col2:
                fecha_cad_ini = st.date_input("Caducidad desde:", value=None, key="cad_ini_m")
                fecha_cad_fin = st.date_input("Caducidad hasta:", value=None, key="cad_fin_m")
                if fecha_cad_ini and fecha_cad_fin and "FECHA CAD" in resultados.columns:
                    mask = (resultados["FECHA CAD"] >= pd.to_datetime(fecha_cad_ini)) & \
                           (resultados["FECHA CAD"] <= pd.to_datetime(fecha_cad_fin))
                    resultados = resultados[mask]

            # 🚨 Alerta vencimiento 3 meses
            if "FECHA CAD" in resultados.columns:
                proximos = resultados[(resultados["FECHA CAD"] - pd.Timestamp.today()).dt.days.between(0, 90)]
                if not proximos.empty:
                    st.error("🚨 Atención: hay productos que vencen en los próximos 3 meses")
                    st.dataframe(proximos, use_container_width=True)

            # 📋 Mostrar tabla
            st.subheader("📋 Inventario Mensual")
            if resultados.empty:
                st.error("❌ No hay resultados para mostrar")
            else:
                st.dataframe(resultados, use_container_width=True)
