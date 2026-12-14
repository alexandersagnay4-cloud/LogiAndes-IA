
from pathlib import Path
from hashlib import sha256

from langchain_chroma import Chroma

from configuracion.embeddings_config import obtener_embeddings
from herramientas.fragmentador_documentos import fragmentar_documentos


# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Directorio de almacenamiento vectorial
CARPETA_VECTORIAL = BASE_DIR / "base_vectorial" / "normativa"

# Nombre de la coleccion
NOMBRE_COLECCION = "normativa_logiandes_cosine"  


def obtener_coleccion_normativa():
    """
    Abre o crea la coleccion vectorial de normativa.
    """

    embeddings = obtener_embeddings()

    return Chroma(
        collection_name=NOMBRE_COLECCION,
        embedding_function=embeddings,
        persist_directory=str(CARPETA_VECTORIAL)
    )


def vectorizar_normativa():
    """
    Convierte los fragmentos de normativa en vectores
    y los almacena en ChromaDB.
    """

    fragmentos = fragmentar_documentos()

    if not fragmentos:
        raise ValueError("No se encontraron fragmentos de normativa.")

    print("Fragmentos encontrados:", len(fragmentos))

    base_vectorial = obtener_coleccion_normativa()

    # Identificadores reproducibles para evitar duplicados
    ids = []

    for i, fragmento in enumerate(fragmentos):

        contenido = (
            str(i)
            + str(fragmento.metadata)
            + fragmento.page_content
        )

        identificador = sha256(
            contenido.encode("utf-8")
        ).hexdigest()

        ids.append(identificador)

    print("\nGenerando y almacenando vectores...")

    base_vectorial.add_documents(
        documents=fragmentos,
        ids=ids
    )

    # Eliminar fragmentos antiguos si cambio la normativa
    ids_guardados = base_vectorial.get()["ids"]
    ids_obsoletos = list(set(ids_guardados) - set(ids))

    if ids_obsoletos:
        base_vectorial.delete(ids=ids_obsoletos)

    return base_vectorial


def main():

    print("===== VECTORIZACION DE NORMATIVA =====\n")

    base_vectorial = vectorizar_normativa()

    datos = base_vectorial.get()

    print("\nVectores almacenados correctamente.")
    print("Coleccion:", NOMBRE_COLECCION)
    print("Total de registros:", len(datos["ids"]))
    print("Ubicacion:", CARPETA_VECTORIAL)

    print("\n===== PRUEBA DE RECUPERACION =====")

    consulta = input("\nIngrese una consulta de normativa: ").strip()

    if consulta:

        resultados = base_vectorial.similarity_search(
            consulta,
            k=3
        )

        for i, documento in enumerate(resultados, start=1):

            print("\n----------------------------------------")
            print("Resultado:", i)
            print("Metadatos:", documento.metadata)
            print("\nContenido:")
            print(documento.page_content)

    print("\n===== VECTORIZACION COMPLETADA =====")


if __name__ == "__main__":
    main()
  