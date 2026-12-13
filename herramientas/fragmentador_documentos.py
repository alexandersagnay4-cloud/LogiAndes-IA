
from pathlib import Path
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Carpeta de documentos de normativa
CARPETA_DOCUMENTOS = BASE_DIR / "base_conocimiento"


def fragmentar_documentos():

    documentos = []

    # Buscar todos los archivos TXT disponibles
    archivos = sorted(CARPETA_DOCUMENTOS.glob("*.txt"))

    if not archivos:
        raise FileNotFoundError(
            "No se encontraron documentos de normativa."
        )

    # Cargar los documentos
    for archivo in archivos:

        contenido = archivo.read_text(encoding="utf-8")

        documento = Document(
            page_content=contenido,
            metadata={
                "fuente": archivo.name,
                "categoria": "normativa"
            }
        )

        documentos.append(documento)

    # Configurar la fragmentacion
    fragmentador = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
        separators=["\n\n", "\n", ". ", " ", ""]
    )

    # Dividir los documentos
    fragmentos = fragmentador.split_documents(documentos)

    # Identificar cada fragmento
    for indice, fragmento in enumerate(fragmentos, start=1):

        fragmento.metadata["id_fragmento"] = indice

    return fragmentos


def mostrar_fragmentos():

    print("===== FRAGMENTACION DE DOCUMENTOS =====")

    fragmentos = fragmentar_documentos()

    print("\nTotal de fragmentos:", len(fragmentos))

    for fragmento in fragmentos:

        print("\n" + "-" * 50)

        print(
            "Fragmento:",
            fragmento.metadata["id_fragmento"]
        )

        print(
            "Fuente:",
            fragmento.metadata["fuente"]
        )

        print(
            "Caracteres:",
            len(fragmento.page_content)
        )

        print("\nContenido:")
        print(fragmento.page_content)

    print("\n===== FRAGMENTACION COMPLETADA =====")
  

if __name__ == "__main__":
    mostrar_fragmentos()
   