
import os
from configuracion.embeddings_config import obtener_embeddings


def main():

    print("===== PRUEBA DE EMBEDDINGS =====")

    try:
        embeddings = obtener_embeddings()

        texto = input("\nIngrese un texto de prueba: ").strip()

        if not texto:
            print("Debe ingresar un texto.")
            return

        vector = embeddings.embed_query(texto)

        print("\nEmbeddings generados correctamente.")
        print("Modelo:", os.getenv("GEMINI_EMBEDDING_MODEL"))
        print("Texto ingresado:", texto)
        print("Dimension del vector:", len(vector))

        print("\nPrimeros 10 valores del vector:")

        for i, valor in enumerate(vector[:10], start=1):
            print(f"Valor {i}: {valor}")

        print("\n===== PRUEBA COMPLETADA =====")

    except Exception as error:
        print("\nError al generar embeddings:")
        print(error)


if __name__ == "__main__":
    main()
  