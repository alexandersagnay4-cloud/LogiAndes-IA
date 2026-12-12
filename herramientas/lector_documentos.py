
from pathlib import Path

# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Carpeta de la base de conocimiento
CARPETA_CONOCIMIENTO = BASE_DIR / "base_conocimiento"


def cargar_documentos():

    documentos = []

    if not CARPETA_CONOCIMIENTO.exists():
        raise FileNotFoundError(
            "No se encontro la base de conocimiento."
        )

    for archivo in sorted(CARPETA_CONOCIMIENTO.glob("*.txt")):

        contenido = archivo.read_text(encoding="utf-8")

        documentos.append({
            "nombre": archivo.name,
            "contenido": contenido
        })

    return documentos


def mostrar_documentos():

    documentos = cargar_documentos()

    print("===== BASE DE CONOCIMIENTO =====")
    print(f"Documentos encontrados: {len(documentos)}")

    for documento in documentos:

        print("\n------------------------------")
        print("Archivo:", documento["nombre"])
        print("Caracteres:", len(documento["contenido"]))
        print("Vista previa:")
        print(documento["contenido"][:300])

    print("\n===== LECTURA COMPLETADA =====")


if __name__ == "__main__":
    mostrar_documentos()
    