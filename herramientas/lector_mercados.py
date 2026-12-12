
from pathlib import Path

# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Ubicacion del archivo de mercados
ARCHIVO_MERCADOS = (
    BASE_DIR / "datos_mapa" /
    "fichas_mercados_quito.txt"
)


def cargar_mercados():

    if not ARCHIVO_MERCADOS.exists():
        raise FileNotFoundError(
            "No se encontro el archivo de mercados."
        )

    contenido = ARCHIVO_MERCADOS.read_text(
        encoding="utf-8"
    )

    if not contenido.strip():
        raise ValueError(
            "El archivo de mercados esta vacio."
        )

    return contenido


def validar_mercados():

    print("===== VALIDACION DE MERCADOS =====")

    contenido = cargar_mercados()

    print("Archivo cargado correctamente.")
    print("Archivo:", ARCHIVO_MERCADOS.name)
    print("Caracteres:", len(contenido))
    print("Cantidad de lineas:",
          len(contenido.splitlines()))

    print("\n===== FICHAS DE MERCADOS =====\n")

    print(contenido)

    print("\n===== VALIDACION COMPLETADA =====")


if __name__ == "__main__":
    validar_mercados()
 