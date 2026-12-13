
import math

import osmnx as ox
import networkx as nx

from herramientas.gestor_grafo import (
    cargar_grafo
)

from herramientas.estructurador_mercados import (
    estructurar_mercados
)


def localizar_mercados():

    # Cargar el grafo vial
    grafo = cargar_grafo()

    # Verificar que el grafo use coordenadas geograficas
    if str(grafo.graph.get("crs")).lower() != "epsg:4326":

        raise ValueError(
            "Se esperaba un grafo con CRS EPSG:4326."
        )

    # Recuperar los mercados estructurados
    documentos = estructurar_mercados()

    if not documentos:

        raise ValueError(
            "No se encontraron mercados registrados."
        )

    # Obtener el componente fuertemente conectado principal
    componente_principal = max(
        nx.strongly_connected_components(grafo),
        key=len
    )

    mercados = []
    latitudes = []
    longitudes = []

    # Validar las coordenadas de cada mercado
    for documento in documentos:

        datos = documento.metadata.copy()

        latitud = datos.get("latitud")
        longitud = datos.get("longitud")

        if latitud is None or longitud is None:

            raise ValueError(
                f"Mercado sin coordenadas: {datos['id']}"
            )

        latitud = float(latitud)
        longitud = float(longitud)

        if not (
            math.isfinite(latitud)
            and math.isfinite(longitud)
            and -90 <= latitud <= 90
            and -180 <= longitud <= 180
        ):

            raise ValueError(
                f"Coordenadas invalidas: {datos['id']}"
            )

        mercados.append(datos)
        latitudes.append(latitud)
        longitudes.append(longitud)

    # Localizar todos los mercados en una sola operacion
    nodos, distancias = ox.distance.nearest_nodes(
        grafo,
        X=longitudes,
        Y=latitudes,
        return_dist=True
    )

    resultados = []

    # Relacionar cada mercado con su nodo vial
    for mercado, nodo, distancia in zip(
        mercados,
        nodos,
        distancias
    ):

        nodo = int(nodo)

        datos_nodo = grafo.nodes[nodo]

        mercado["nodo_osm"] = nodo

        mercado["latitud_nodo"] = float(
            datos_nodo["y"]
        )

        mercado["longitud_nodo"] = float(
            datos_nodo["x"]
        )

        mercado["distancia_nodo_m"] = float(
            distancia
        )

        mercado["componente_principal"] = (
            nodo in componente_principal
        )

        resultados.append(mercado)

    return resultados


def obtener_mercado_por_id(identificador):

    identificador = identificador.strip().upper()

    mercados = localizar_mercados()

    for mercado in mercados:

        if mercado["id"].upper() == identificador:

            return mercado

    return None


def main():

    print("===== LOCALIZADOR DE MERCADOS LOGIANDES =====")

    print("\nVinculando mercados con la red vial...")

    mercados = localizar_mercados()

    for numero, mercado in enumerate(
        mercados,
        start=1
    ):

        print("\n" + "-" * 45)

        print("Mercado:", numero)
        print("ID:", mercado["id"])
        print("Nombre:", mercado["nombre"])

        print("Latitud:", mercado["latitud"])
        print("Longitud:", mercado["longitud"])

        print("Nodo OSM:", mercado["nodo_osm"])

        print(
            "Latitud del nodo:",
            mercado["latitud_nodo"]
        )

        print(
            "Longitud del nodo:",
            mercado["longitud_nodo"]
        )

        print(
            "Distancia al nodo:",
            round(mercado["distancia_nodo_m"], 2),
            "metros"
        )

        print(
            "Componente principal:",
            mercado["componente_principal"]
        )

    # Generar resumen de localizacion
    total = len(mercados)

    conectados = sum(
        mercado["componente_principal"]
        for mercado in mercados
    )

    distancias = [
        mercado["distancia_nodo_m"]
        for mercado in mercados
    ]

    nodos_unicos = {
        mercado["nodo_osm"]
        for mercado in mercados
    }

    print("\n===== RESUMEN DE LOCALIZACION =====")

    print("Mercados localizados:", total)

    print("Nodos unicos asignados:", len(nodos_unicos))

    print(
        "Mercados en componente principal:",
        conectados
    )

    print(
        "Mercados fuera del componente principal:",
        total - conectados
    )

    print(
        "Distancia minima al nodo:",
        round(min(distancias), 2),
        "metros"
    )

    print(
        "Distancia maxima al nodo:",
        round(max(distancias), 2),
        "metros"
    )

    print(
        "Distancia promedio al nodo:",
        round(sum(distancias) / total, 2),
        "metros"
    )

    print("\n===== MERCADOS A REVISAR =====")

    observaciones = [
        mercado
        for mercado in mercados
        if mercado["distancia_nodo_m"] > 100
        or not mercado["componente_principal"]
    ]

    if not observaciones:

        print("No se detectaron observaciones.")

    else:

        for mercado in observaciones:

            print(
                mercado["id"],
                mercado["nombre"],
                "| Distancia:",
                round(mercado["distancia_nodo_m"], 2),
                "m | Componente principal:",
                mercado["componente_principal"]
            )

    print("\n===== PRUEBA DE MERCADO QUITO SUR =====")

    planta_referencia = next(
        (
            mercado
            for mercado in mercados
            if mercado["id"] == "MER-041"
        ),
        None
    )

    if planta_referencia:

        for clave, valor in planta_referencia.items():

            print(f"{clave}: {valor}")

    else:

        print("No se encontro el mercado Quito Sur.")

    print("\n===== LOCALIZACION COMPLETADA =====")


if __name__ == "__main__":
    main()
  