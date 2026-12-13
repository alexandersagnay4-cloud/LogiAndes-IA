
from herramientas.gestor_grafo import cargar_grafo

from herramientas.estructurador_mercados import (
    estructurar_mercados
)


def diagnosticar_cobertura():

    grafo = cargar_grafo()
    documentos = estructurar_mercados()

    # Coordenadas de todos los nodos del grafo
    latitudes_grafo = [
        float(datos["y"])
        for _, datos in grafo.nodes(data=True)
    ]

    longitudes_grafo = [
        float(datos["x"])
        for _, datos in grafo.nodes(data=True)
    ]

    # Limites del grafo actual
    norte_grafo = max(latitudes_grafo)
    sur_grafo = min(latitudes_grafo)

    este_grafo = max(longitudes_grafo)
    oeste_grafo = min(longitudes_grafo)

    # Coordenadas de los mercados
    latitudes_mercados = [
        float(doc.metadata["latitud"])
        for doc in documentos
    ]

    longitudes_mercados = [
        float(doc.metadata["longitud"])
        for doc in documentos
    ]

    norte_mercados = max(latitudes_mercados)
    sur_mercados = min(latitudes_mercados)

    este_mercados = max(longitudes_mercados)
    oeste_mercados = min(longitudes_mercados)

    print("===== LIMITES DEL GRAFO ACTUAL =====")

    print("Norte:", norte_grafo)
    print("Sur:", sur_grafo)
    print("Este:", este_grafo)
    print("Oeste:", oeste_grafo)

    print("\n===== LIMITES DE LOS MERCADOS =====")

    print("Norte:", norte_mercados)
    print("Sur:", sur_mercados)
    print("Este:", este_mercados)
    print("Oeste:", oeste_mercados)

    print("\n===== COMPARACION DE COBERTURA =====")

    print(
        "Cubre extremo norte:",
        norte_grafo >= norte_mercados
    )

    print(
        "Cubre extremo sur:",
        sur_grafo <= sur_mercados
    )

    print(
        "Cubre extremo este:",
        este_grafo >= este_mercados
    )

    print(
        "Cubre extremo oeste:",
        oeste_grafo <= oeste_mercados
    )

    # Identificar mercados fuera del rectangulo
    # geografico del grafo actual
    fuera_cobertura = []

    for documento in documentos:

        mercado = documento.metadata

        latitud = float(mercado["latitud"])
        longitud = float(mercado["longitud"])

        dentro = (
            sur_grafo <= latitud <= norte_grafo
            and oeste_grafo <= longitud <= este_grafo
        )

        if not dentro:

            fuera_cobertura.append(mercado)

    print("\n===== MERCADOS FUERA DE LOS LIMITES =====")

    for mercado in fuera_cobertura:

        print(
            mercado["id"],
            mercado["nombre"],
            "| Latitud:", mercado["latitud"],
            "| Longitud:", mercado["longitud"]
        )

    print("\n===== RESUMEN =====")

    print("Total de mercados:", len(documentos))

    print(
        "Dentro de los limites:",
        len(documentos) - len(fuera_cobertura)
    )

    print(
        "Fuera de los limites:",
        len(fuera_cobertura)
    )

    # Margen geografico provisional
    margen = 0.03

    norte_propuesto = max(
        norte_grafo, norte_mercados
    ) + margen

    sur_propuesto = min(
        sur_grafo, sur_mercados
    ) - margen

    este_propuesto = max(
        este_grafo, este_mercados
    ) + margen

    oeste_propuesto = min(
        oeste_grafo, oeste_mercados
    ) - margen

    print("\n===== COBERTURA PROPUESTA =====")

    print("Norte:", round(norte_propuesto, 6))
    print("Sur:", round(sur_propuesto, 6))
    print("Este:", round(este_propuesto, 6))
    print("Oeste:", round(oeste_propuesto, 6))

    print("\nBBox para OSMnx 2.x:")

    bbox = (
        round(oeste_propuesto, 6),
        round(sur_propuesto, 6),
        round(este_propuesto, 6),
        round(norte_propuesto, 6)
    )

    print(bbox)

    print("\n===== DIAGNOSTICO COMPLETADO =====")


if __name__ == "__main__":
    diagnosticar_cobertura()
    