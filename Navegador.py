import streamlit as st
import pandas as pd
import tempfile
import datetime
from streamlit_autorefresh import st_autorefresh
import unicodedata
import re
import difflib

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

# Agregar menú de navegación
opcion = st.sidebar.selectbox(
    "Selecciona una vista:",
    ["Inventario completo", "Inventario mensual"]
)

if opcion == "Inventario completo":
    # Auto-refresh cada 2 min
    st_autorefresh(interval=120 * 1000, key="refresh")

    # 📂 Subir archivo Excel (.xlsx o .xlsm)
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

# ---------------- VISTA INVENTARIO MENSUAL ----------------
elif opcion == "Inventario mensual":
    st.title("📊 Inventario Mensual")

    archivo = st.file_uploader("Selecciona un archivo Excel (.xlsx o .xlsm)", type=["xlsx", "xlsm"], key="mensual")
    if archivo:
        def normalizar_texto(s: str) -> str:
            """Quita acentos, pone en mayúsculas, y elimina caracteres no alfanuméricos excepto / y espacios."""
            if not isinstance(s, str):
                s = str(s)
            s = s.strip().upper()
            s = ''.join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
            s = re.sub(r'[^A-Z0-9/ ]+', ' ', s)
            s = re.sub(r'\s+', ' ', s).strip()
            return s

        try:
            # Guardar a temporal (para leer múltiples veces sin problemas)
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
            tmp.write(archivo.getbuffer())
            tmp.flush()
            path = tmp.name

            # intentar detectar fila de encabezado dentro de las primeras 10 filas
            preview = pd.read_excel(path, sheet_name=0, header=None, engine="openpyxl", nrows=20)
            header_row = None
            buscables = ["LOTE", "CLAVE", "SALDO", "KARDEX", "FECHA", "CADUC", "RECEPC", "CONTEO"]
            for i in range(min(10, len(preview))):
                row_vals = preview.iloc[i].astype(str).str.upper().tolist()
                if any(any(b in str(cell) for b in buscables) for cell in row_vals):
                    header_row = i
                    break
            if header_row is None:
                header_row = 0

            # Leer con la fila de encabezado detectada
            df_raw = pd.read_excel(path, sheet_name=0, header=header_row, dtype=str, engine="openpyxl")
            df_raw.columns = df_raw.columns.astype(str)

            # Normalizar columnas del archivo
            cols_orig = list(df_raw.columns)
            cols_norm = {orig: normalizar_texto(orig) for orig in cols_orig}

            # Definir palabras clave para buscar cada columna esperada
            esperado = {
                "CLAVE/CNIS": (["CLAVE", "CNIS"], "CLAVE/CNIS"),
                "EXISTENCIA (SALDO EN KARDEX)": (["EXISTENCIA", "SALDO", "KARDEX"], "SALDO KARDEX"),
                "UNIDAD DE MEDIDA": (["UNIDAD", "UNIDAD DE MEDIDA", "U/M", "UM"], "UNIDAD"),
                "1ERO CONTEO": (["1ERO", "1ER", "CONTEO 1", "CONTEO1", "PRIMERO"], "CONTEO1"),
                "2DO CONTEO": (["2DO", "2DO CONTEO", "CONTEO 2", "CONTEO2", "SEGUNDO"], "CONTEO2"),
                "3ER CONTEO": (["3ER", "3ER CONTEO", "CONTEO 3", "CONTEO3", "TERCERO"], "CONTEO3"),
                "SALDO REAL": (["SALDO REAL", "SALDO_REAL", "SALDO"], "SALDO REAL"),
                "LOTE": (["LOTE", "NRO LOTE", "NO LOTE", "Nº LOTE"], "LOTE"),
                "FECHA DE CADUCIDAD": (["CADUCIDAD", "FECHA CAD", "VENCE", "FECHA VENCIMIENTO"], "FECHA CAD"),
                "FECHA DE RECEPCIÓN": (["RECEPCION", "FECHA REC", "FECHA RECEPCION", "FECHA DE RECEPCION"], "FECHA REC"),
            }

            # Intentar mapear columnas
            mapeo_orig_a_alias = {}  # original_col_name -> alias
            columnas_norm_list = list(cols_norm.values())
            for clave_esperada, (keywords, alias) in esperado.items():
                keywords_norm = [normalizar_texto(k) for k in keywords]
                encontrado = None
                # búsqueda por substring en las columnas normalizadas
                for orig, norm in cols_norm.items():
                    if any(kw in norm for kw in keywords_norm):
                        encontrado = orig
                        break
                # fallback: close match sobre la lista de nombres normalizados
                if encontrado is None:
                    target_norm = normalizar_texto(clave_esperada)
                    close = difflib.get_close_matches(target_norm, columnas_norm_list, n=1, cutoff=0.75)
                    if close:
                        # encontrar el original correspondiente
                        for orig, norm in cols_norm.items():
                            if norm == close[0]:
                                encontrado = orig
                                break
                if encontrado:
                    # evitar repetir alias si ya mapeado (mantener el primer match)
                    if encontrado not in mapeo_orig_a_alias:
                        mapeo_orig_a_alias[encontrado] = alias

            if not mapeo_orig_a_alias:
                st.error("❌ No se encontraron columnas requeridas en el archivo subido.")
                st.info("Columnas detectadas en el archivo (normalizadas):")
                st.write({orig: cols_norm[orig] for orig in cols_orig})
            else:
                # mostrar mapeo al usuario
                st.subheader("🔍 Columnas detectadas y mapeo")
                mapa_mostrar = {alias: orig for orig, alias in mapeo_orig_a_alias.items()}
                st.write(mapa_mostrar)

                # Crear dataframe con las columnas mapeadas
                cols_a_extraer = list(mapeo_orig_a_alias.keys())
                df = df_raw[cols_a_extraer].rename(columns=mapeo_orig_a_alias)

                # Convertir fechas si existen
                for c in ["FECHA CAD", "FECHA REC"]:
                    if c in df.columns:
                        df[c] = pd.to_datetime(df[c], errors="coerce")

                resultados = df.copy()

                # 🔎 Buscar por LOTE (solo si existe)
                if "LOTE" in resultados.columns:
                    lote = st.text_input("Buscar por LOTE (texto parcial)", key="lote_m")
                    if lote:
                        resultados = resultados[resultados["LOTE"].str.contains(lote, case=False, na=False)]
                else:
                    st.warning("⚠️ No se encontró columna 'LOTE' — el filtro por lote no estará disponible.")

                # 📅 Filtros por fechas (solo si existen)
                st.subheader("📅 Filtro por fechas")
                                 # 📅 Filtros por fechas (solo si existen)
                st.subheader("📅 Filtro por fechas")
                col1, col2 = st.columns(2)

                with col1:
                    fecha_rec_ini = st.date_input("Recepción desde:", value=None, key="rec_ini_m")
                    fecha_rec_fin = st.date_input("Recepción hasta:", value=None, key="rec_fin_m")
                    if fecha_rec_ini and fecha_rec_fin and "FECHA REC" in resultados.columns:
                        mask = (resultados["FECHA REC"] >= pd.to_datetime(fecha_rec_ini)) & \
                               (resultados["FECHA REC"] <= pd.to_datetime(fecha_rec_fin))
                        resultados = resultados[mask]
                    elif (fecha_rec_ini or fecha_rec_fin) and "FECHA REC" not in resultados.columns:
                        st.warning("⚠️ No se encontró 'FECHA REC' en el archivo — no se aplicaron filtros de recepción.")

                with col2:
                    fecha_cad_ini = st.date_input("Caducidad desde:", value=None, key="cad_ini_m")
                    fecha_cad_fin = st.date_input("Caducidad hasta:", value=None, key="cad_fin_m")
                    if fecha_cad_ini and fecha_cad_fin and "FECHA CAD" in resultados.columns:
                        mask = (resultados["FECHA CAD"] >= pd.to_datetime(fecha_cad_ini)) & \
                               (resultados["FECHA CAD"] <= pd.to_datetime(fecha_cad_fin))
                        resultados = resultados[mask]
                    elif (fecha_cad_ini or fecha_cad_fin) and "FECHA CAD" not in resultados.columns:
                        st.warning("⚠️ No se encontró 'FECHA CAD' en el archivo — no se aplicaron filtros de caducidad.")

                # Mostrar resultados
                st.subheader("📋 Resultados del Inventario Mensual")
                if resultados.empty:
                    st.error("❌ No hay resultados para mostrar")
                else:
                    st.dataframe(resultados, use_container_width=True)

        except Exception as e:
            st.error(f"❌ Error al procesar el archivo: {e}")