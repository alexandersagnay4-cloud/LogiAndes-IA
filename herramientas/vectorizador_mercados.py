
from pathlib import Path

from langchain_chroma import Chroma

from configuracion.embeddings_config import obtener_embeddings
from herramientas.estructurador_mercados import estructurar_mercados


# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Directorio de almacenamiento vectorial
CARPETA_VECTORIAL = BASE_DIR / "base_vectorial" / "mercados"

# Nombre de la coleccion
NOMBRE_COLECCION = "mercados_logiandes_cosine"

  
 
def obtener_coleccion_mercados():
    """
    Abre o crea la coleccion vectorial de mercados.
    """

    embeddings = obtener_embeddings()

    return Chroma(
        collection_name=NOMBRE_COLECCION,
        embedding_function=embeddings,
        persist_directory=str(CARPETA_VECTORIAL),
        collection_metadata={"hnsw:space": "cosine"}
    )

def vectorizar_mercados():
    """
    Convierte los mercados estructurados en vectores
    y los almacena en ChromaDB.
    """

    mercados = estructurar_mercados()

    if not mercados:
        raise ValueError("No se encontraron mercados.")

    print("Mercados encontrados:", len(mercados))

    base_vectorial = obtener_coleccion_mercados()

    ids = []

    for mercado in mercados:

        identificador = str(mercado.metadata["id"])
        ids.append(identificador)

    if len(ids) != len(set(ids)):
        raise ValueError("Existen identificadores duplicados.")

    print("\nGenerando y almacenando vectores...")

    base_vectorial.add_documents(
        documents=mercados,
        ids=ids
    )

    # Eliminar registros que ya no existen
    ids_guardados = base_vectorial.get()["ids"]

    ids_obsoletos = list(
        set(ids_guardados) - set(ids)
    )

    if ids_obsoletos:
        base_vectorial.delete(ids=ids_obsoletos)

    return base_vectorial


def main():

    print("===== VECTORIZACION DE MERCADOS =====\n")

    base_vectorial = vectorizar_mercados()

    datos = base_vectorial.get()

    print("\nVectores almacenados correctamente.")
    print("Coleccion:", NOMBRE_COLECCION)
    print("Total de registros:", len(datos["ids"]))
    print("Ubicacion:", CARPETA_VECTORIAL)

    print("\n===== PRUEBA DE RECUPERACION =====")

    consulta = input(
        "\nIngrese una consulta sobre mercados: "
    ).strip()

    if consulta:

        resultados = base_vectorial.similarity_search(
            consulta,
            k=3
        )

        for i, documento in enumerate(resultados, start=1):

            print("\n----------------------------------------")
            print("Resultado:", i)

            print("\nMetadatos:")

            for clave, valor in documento.metadata.items():
                print(f"{clave}: {valor}")

            print("\nContenido:")
            print(documento.page_content)

    print("\n===== VECTORIZACION COMPLETADA =====")


if __name__ == "__main__":
    main()
   