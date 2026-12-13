
from pathlib import Path
from collections import defaultdict
from statistics import mean
import math

import osmnx as ox
import networkx as nx

from herramientas.gestor_grafo import cargar_grafo

from herramientas.estructurador_mercados import (
    estructurar_mercados
)


BASE_DIR = Path(__file__).resolve().parent.parent

ARCHIVO_AMPLIADO = (
    BASE_DIR
    / "datos_mapa"
    / "grafo_logiandes_ampliado.graphml"
)

# Umbral provisional de advertencia
UMBRAL_DISTANCIA = 100

# Mercado de referencia para la planta
ID_PLANTA_REFERENCIA = "MER-041"


def validar_grafo(grafo):

    if not grafo.is_directed():
        raise ValueError("El grafo debe ser dirigido.")

    if not grafo.is_multigraph():
        raise ValueError("Se esperaba un multigrafo.")

    if grafo.number_of_nodes() == 0:
        raise ValueError("El grafo no tiene nodos.")

    if grafo.number_of_edges() == 0:
        raise ValueError("El grafo no tiene aristas.")

    if str(grafo.graph.get("crs")).lower() != "epsg:4326":
        raise ValueError("CRS incorrecto.")

    for nodo, datos in grafo.nodes(data=True):

        if not (
            math.isfinite(float(datos["x"]))
            and math.isfinite(float(datos["y"]))
        ):
            raise ValueError(
                f"Coordenadas invalidas: {nodo}"
            )

    for origen, destino, clave, datos in grafo.edges(
        keys=True,
        data=True
    ):

        longitud = float(datos["length"])

        if not math.isfinite(longitud) or longitud < 0:
            raise ValueError(
                f"Longitud invalida: "
                f"{origen}, {destino}, {clave}"
            )


def evaluar_grafo(grafo, documentos):

    validar_grafo(grafo)

    if not documentos:
        raise ValueError("No existen mercados registrados.")

    componente_principal = max(
        nx.strongly_connected_components(grafo),
        key=len
    )

    mercados = [
        documento.metadata.copy()
        for documento in documentos
    ]

    identificadores = [
        mercado["id"]
        for mercado in mercados
    ]

    if len(set(identificadores)) != len(identificadores):
        raise ValueError("Existen IDs de mercados duplicados.")

    latitudes = []
    longitudes = []

    for mercado in mercados:

        latitud = float(mercado["latitud"])
        longitud = float(mercado["longitud"])

        if not (
            math.isfinite(latitud)
            and math.isfinite(longitud)
            and -90 <= latitud <= 90
            and -180 <= longitud <= 180
        ):
            raise ValueError(
                f"Coordenadas invalidas: {mercado['id']}"
            )

        latitudes.append(latitud)
        longitudes.append(longitud)

    nodos, distancias = ox.distance.nearest_nodes(
        grafo,
        X=longitudes,
        Y=latitudes,
        return_dist=True
    )

    resultados = {}

    for mercado, nodo, distancia in zip(
        mercados,
        nodos,
        distancias
    ):

        nodo = int(nodo)

        resultados[mercado["id"]] = {
            "nombre": mercado["nombre"],
            "nodo": nodo,
            "distancia": float(distancia),
            "componente_principal": (
                nodo in componente_principal
            )
        }

    if ID_PLANTA_REFERENCIA not in resultados:

        raise ValueError(
            "No se encontro el mercado de referencia."
        )

    nodo_planta = resultados[
        ID_PLANTA_REFERENCIA
    ]["nodo"]

    # Nodos alcanzables desde la planta
    alcanzables_desde_planta = nx.descendants(
        grafo,
        nodo_planta
    )

    alcanzables_desde_planta.add(nodo_planta)

    # Nodos desde los cuales se puede regresar
    alcanzables_hacia_planta = nx.ancestors(
        grafo,
        nodo_planta
    )

    alcanzables_hacia_planta.add(nodo_planta)

    # Nodos con posibilidad de ida y retorno
    accesibles = (
        alcanzables_desde_planta
        & alcanzables_hacia_planta
    )

    for mercado in resultados.values():

        mercado["ida_y_retorno"] = (
            mercado["nodo"] in accesibles
        )

    return resultados


def obtener_resumen(resultados):

    distancias = [
        mercado["distancia"]
        for mercado in resultados.values()
    ]

    nodos_unicos = {
        mercado["nodo"]
        for mercado in resultados.values()
    }

    return {
        "mercados": len(resultados),

        "nodos_unicos": len(nodos_unicos),

        "componente_principal": sum(
            mercado["componente_principal"]
            for mercado in resultados.values()
        ),

        "ida_y_retorno": sum(
            mercado["ida_y_retorno"]
            for mercado in resultados.values()
        ),

        "distancia_minima": round(
            min(distancias), 2
        ),

        "distancia_maxima": round(
            max(distancias), 2
        ),

        "distancia_promedio": round(
            mean(distancias), 2
        ),

        "distancia_mayor_100m": sum(
            distancia > UMBRAL_DISTANCIA
            for distancia in distancias
        ),

        "sin_observaciones": sum(
            mercado["distancia"] <= UMBRAL_DISTANCIA
            and mercado["ida_y_retorno"]
            for mercado in resultados.values()
        )
    }


def mostrar_comparacion(original, ampliado):

    resumen_original = obtener_resumen(original)

    resumen_ampliado = obtener_resumen(ampliado)

    print("\n===== COMPARACION GENERAL =====")

    print(
        f"{'Indicador':<30}"
        f"{'Original':>15}"
        f"{'Ampliado':>15}"
    )

    print("-" * 60)

    for clave in resumen_original:

        print(
            f"{clave:<30}"
            f"{resumen_original[clave]:>15}"
            f"{resumen_ampliado[clave]:>15}"
        )

    promedio_original = mean(
        m["distancia"] for m in original.values()
    )

    promedio_ampliado = mean(
        m["distancia"] for m in ampliado.values()
    )

    if promedio_original > 0:

        reduccion = (
            (promedio_original - promedio_ampliado)
            / promedio_original
            * 100
        )

        print(
            "\nReduccion de distancia promedio:",
            round(reduccion, 2),
            "%"
        )

    print("\n===== COMPARACION POR MERCADO =====")

    for identificador, mercado in ampliado.items():

        anterior = original[identificador]

        print(
            identificador,
            mercado["nombre"],
            "| Antes:",
            round(anterior["distancia"], 2),
            "m | Ahora:",
            round(mercado["distancia"], 2),
            "m | Ida y retorno:",
            mercado["ida_y_retorno"]
        )


def mostrar_observaciones(resultados):

    print("\n===== MERCADOS A REVISAR =====")

    observaciones = []

    for identificador, mercado in resultados.items():

        if (
            mercado["distancia"] > UMBRAL_DISTANCIA
            or not mercado["ida_y_retorno"]
        ):

            observaciones.append(identificador)

            print(
                identificador,
                mercado["nombre"],
                "| Distancia:",
                round(mercado["distancia"], 2),
                "m | Ida y retorno:",
                mercado["ida_y_retorno"]
            )

    if not observaciones:
        print("No se detectaron observaciones.")

    print(
        "Total de observaciones:",
        len(observaciones)
    )

    print("\n===== NODOS COMPARTIDOS =====")

    grupos = defaultdict(list)

    for identificador, mercado in resultados.items():

        grupos[mercado["nodo"]].append(
            (identificador, mercado["nombre"])
        )

    compartidos = {
        nodo: mercados
        for nodo, mercados in grupos.items()
        if len(mercados) > 1
    }

    if not compartidos:
        print("No existen nodos compartidos.")

    else:

        for nodo, mercados in compartidos.items():

            print("Nodo OSM:", nodo)

            for identificador, nombre in mercados:

                print("  ", identificador, nombre)

    print("\n===== REFERENCIA DE LA PLANTA =====")

    planta = resultados[ID_PLANTA_REFERENCIA]

    for clave, valor in planta.items():
        print(f"{clave}: {valor}")


def main():

    print("===== COMPARADOR DE GRAFOS LOGIANDES =====")

    if not ARCHIVO_AMPLIADO.exists():

        raise FileNotFoundError(
            f"No se encontro: {ARCHIVO_AMPLIADO}"
        )

   
    documentos = estructurar_mercados()

    print("\nEvaluando grafo original...")

    grafo_original = ox.load_graphml(
        filepath=BASE_DIR
        / "datos_mapa"
        / "grafo_logiandes_drive.graphml"
    )

    original = evaluar_grafo(
        grafo_original,
        documentos
    )

    print("\nEvaluando grafo ampliado...")

    grafo_ampliado = ox.load_graphml(
        filepath=ARCHIVO_AMPLIADO
    )
  
    ampliado = evaluar_grafo(
        grafo_ampliado,
        documentos
    )

    mostrar_comparacion(
        original,
        ampliado
    )

    mostrar_observaciones(ampliado)

    print("\n===== COMPARACION COMPLETADA =====")


if __name__ == "__main__":
    main()
  