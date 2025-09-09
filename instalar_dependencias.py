import subprocess
import sys

# Lista de librerías necesarias
librerias = [
    "streamlit",
    "pandas",
    "openpyxl",
    "streamlit-autorefresh"
]

def instalar(paquete):
    """Instala un paquete usando pip"""
    subprocess.check_call([sys.executable, "-m", "pip", "install", paquete])

if __name__ == "__main__":
    print("🚀 Instalador de dependencias para Visualizador de Inventario")
    for lib in librerias:
        try:
            print(f"🔹 Instalando {lib}...")
            instalar(lib)
            print(f"✅ {lib} instalado correctamente.")
        except Exception as e:
            print(f"❌ Error al instalar {lib}: {e}")

    print("\n🎉 Todas las dependencias han sido instaladas.")
    print("👉 Ahora puedes ejecutar: streamlit run Navegador.py")
