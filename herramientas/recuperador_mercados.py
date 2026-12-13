
import re
import unicodedata

from herramientas.estructurador_mercados import (
    estructurar_mercados
)

from herramientas.vectorizador_mercados import (
    obtener_coleccion_mercados
)


def normalizar_texto(texto):

    texto = unicodedata.normalize("NFKD", texto)

    texto = "".join(
        caracter
        for caracter in texto
        if not unicodedata.combining(caracter)
    )

    texto = texto.lower().strip()

    texto = re.sub(r"\s+", " ", texto)

    return texto


def recuperar_mercados(consulta, k=3):

    if not consulta or not consulta.strip():
        return [], "consulta_vacia"

    consulta_normalizada = normalizar_texto(consulta)

    documentos = estructurar_mercados()

    # Buscar identificadores exactos
    identificadores = re.findall(
        r"\bmer-\d+\b",
        consulta_normalizada
    )

    if identificadores:

        coincidencias = [
            documento
            for documento in documentos
            if documento.metadata["id"].lower()
            in identificadores
        ]

        if coincidencias:
            return coincidencias, "identificador_exacto"

        return [], "identificador_no_encontrado"

    # Buscar nombres exactos
    coincidencias = []

    for documento in documentos:

        nombre = normalizar_texto(
            documento.metadata["nombre"]
        )

        patron = (
            r"\b" + re.escape(nombre) + r"\b"
        )

        if nombre and re.search(
            patron, consulta_normalizada
        ):
            coincidencias.append(documento)

    if coincidencias:

        return coincidencias, "nombre_exacto"

    # Controlar consultas directas por nombre
    if re.fullmatch(
        r"mercado\s+[\w\s-]+",
        consulta_normalizada
    ):
        return [], "nombre_no_encontrado"

    # Recuperacion semantica
    base_vectorial = obtener_coleccion_mercados()

    resultados = base_vectorial.similarity_search(
        consulta,
        k=k
    )

    return resultados, "busqueda_semantica"


def main():

    print("===== RECUPERADOR DE MERCADOS =====")

    while True:

        consulta = input(
            "\nIngrese una consulta: "
        ).strip()

        if consulta.lower() == "salir":
            break

        documentos, metodo = recuperar_mercados(
            consulta
        )

        print("\nMetodo:", metodo)

        if not documentos:

            print(
                "No se encontraron mercados."
            )

            continue

        for numero, documento in enumerate(
            documentos, start=1
        ):

            print("\nResultado:", numero)

            print(
                "ID:",
                documento.metadata["id"]
            )

            print(
                "Nombre:",
                documento.metadata["nombre"]
            )

            print(
                "Direccion:",
                documento.metadata["direccion"]
            )

            print(
                "Latitud:",
                documento.metadata.get("latitud")
            )

            print(
                "Longitud:",
                documento.metadata.get("longitud")
            )

    print("\n===== PRUEBA FINALIZADA =====")


if __name__ == "__main__":
    main()
 