
from pathlib import Path
from time import perf_counter

import osmnx as ox
import networkx as nx

from herramientas.gestor_grafo import cargar_grafo

from herramientas.estructurador_mercados import (
    estructurar_mercados
)


BASE_DIR = Path(__file__).resolve().parent.parent

CARPETA_MAPA = BASE_DIR / "datos_mapa"

ARCHIVO_NUEVO = (
    CARPETA_MAPA
    / "grafo_logiandes_ampliado.graphml"
)

# Margen geografico configurable
MARGEN = 0.03


  
def calcular_bbox(margen=MARGEN):

    grafo_original = ox.load_graphml(
        filepath=BASE_DIR
        / "datos_mapa"
        / "grafo_logiandes_drive.graphml"
    )

    documentos = estructurar_mercados()

    if not documentos:

        raise ValueError(
            "No se encontraron mercados."
        )


    latitudes = [
        float(datos["y"])
        for _, datos in grafo_original.nodes(data=True)
    ]

    longitudes = [
        float(datos["x"])
        for _, datos in grafo_original.nodes(data=True)
    ]

    for documento in documentos:

        latitudes.append(
            float(documento.metadata["latitud"])
        )

        longitudes.append(
            float(documento.metadata["longitud"])
        )

    norte = max(latitudes) + margen
    sur = min(latitudes) - margen

    este = max(longitudes) + margen
    oeste = min(longitudes) - margen

    # Formato utilizado por OSMnx 2.x
    bbox = (
        oeste,
        sur,
        este,
        norte
    )

    return bbox


def descargar_grafo():

    CARPETA_MAPA.mkdir(
        parents=True,
        exist_ok=True
    )

    # Evitar descargar nuevamente un archivo existente
    if ARCHIVO_NUEVO.exists():

        print(
            "\nEl grafo ampliado ya existe."
        )

        print(
            "Cargando archivo local..."
        )

        return ox.load_graphml(
            filepath=ARCHIVO_NUEVO
        )

    bbox = calcular_bbox()

    print("\n===== LIMITES DE DESCARGA =====")

    print("Oeste:", bbox[0])
    print("Sur:", bbox[1])
    print("Este:", bbox[2])
    print("Norte:", bbox[3])

    # Configuracion de OSMnx
    ox.settings.use_cache = True

    ox.settings.cache_folder = str(
        BASE_DIR / "cache_osmnx"
    )

    ox.settings.log_console = True

    ox.settings.requests_timeout = 300

    print("\nDescargando red vial ampliada...")

    print(
        "Este proceso puede tardar varios minutos."
    )

    grafo = ox.graph_from_bbox(
        bbox=bbox,
        network_type="drive",
        simplify=True,
        retain_all=True,
        truncate_by_edge=True
    )

    # Validaciones iniciales
    if grafo.number_of_nodes() == 0:

        raise ValueError(
            "El grafo descargado no contiene nodos."
        )

    if grafo.number_of_edges() == 0:

        raise ValueError(
            "El grafo descargado no contiene aristas."
        )

    if not grafo.is_directed():

        raise ValueError(
            "El grafo descargado no es dirigido."
        )

    print("\nGuardando grafo ampliado...")

    # Guardar primero en un archivo temporal
    archivo_temporal = (
        CARPETA_MAPA
        / "grafo_logiandes_ampliado.tmp.graphml"
    )

    ox.save_graphml(
        grafo,
        filepath=archivo_temporal
    )

    # Verificar que el archivo pueda cargarse
    grafo_guardado = ox.load_graphml(
        filepath=archivo_temporal
    )

    if (
        grafo_guardado.number_of_nodes()
        != grafo.number_of_nodes()
        or grafo_guardado.number_of_edges()
        != grafo.number_of_edges()
    ):

        raise ValueError(
            "Error al verificar el archivo guardado."
        )

    archivo_temporal.replace(
        ARCHIVO_NUEVO
    )

    print("\nGrafo guardado correctamente.")

    return grafo_guardado


def mostrar_informacion(grafo):

    total_nodos = grafo.number_of_nodes()

    componente_principal = max(
        nx.strongly_connected_components(grafo),
        key=len
    )

    porcentaje = (
        len(componente_principal)
        / total_nodos
        * 100
    )

    print("\n===== INFORMACION DEL NUEVO GRAFO =====")

    print("Archivo:", ARCHIVO_NUEVO.name)

    print("Nodos:", total_nodos)

    print(
        "Aristas:",
        grafo.number_of_edges()
    )

    print(
        "CRS:",
        grafo.graph.get("crs")
    )

    print(
        "Dirigido:",
        grafo.is_directed()
    )

    print(
        "Multigrafo:",
        grafo.is_multigraph()
    )

    print(
        "Componentes debiles:",
        nx.number_weakly_connected_components(grafo)
    )

    print(
        "Componentes fuertes:",
        nx.number_strongly_connected_components(grafo)
    )

    print(
        "Nodos del componente principal:",
        len(componente_principal)
    )

    print(
        "Porcentaje del componente principal:",
        round(porcentaje, 2),
        "%"
    )

    tamano_mb = (
        ARCHIVO_NUEVO.stat().st_size
        / (1024 ** 2)
    )

    print(
        "Tamano del archivo:",
        round(tamano_mb, 2),
        "MiB"
    )


def main():

    print(
        "===== DESCARGADOR DE GRAFO LOGIANDES ====="
    )

    inicio = perf_counter()

    grafo = descargar_grafo()

    mostrar_informacion(grafo)

    tiempo_total = perf_counter() - inicio

    print(
        "\nTiempo total:",
        round(tiempo_total / 60, 2),
        "minutos"
    )

    print(
        "\n===== PROCESO COMPLETADO ====="
    )


if __name__ == "__main__":
    main()
  