
from pathlib import Path
import osmnx as ox
import networkx as nx

# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Ubicacion del grafo geografico
ARCHIVO_MAPA = (
    BASE_DIR / "datos_mapa" /
    "grafo_logiandes_drive.graphml"
)


def cargar_grafo():

    if not ARCHIVO_MAPA.exists():
        raise FileNotFoundError(
            "No se encontro el archivo del mapa."
        )

    grafo = ox.load_graphml(filepath=ARCHIVO_MAPA)

    return grafo


def validar_grafo():

    print("===== VALIDACION DEL MAPA =====")

    grafo = cargar_grafo()

    print("Mapa cargado correctamente.")
    print("Archivo:", ARCHIVO_MAPA.name)
    print("Tipo de grafo:", type(grafo).__name__)
    print("Cantidad de nodos:", grafo.number_of_nodes())
    print("Cantidad de aristas:", grafo.number_of_edges())
    print("Sistema de coordenadas:", grafo.graph.get("crs"))
    print("Grafo dirigido:", grafo.is_directed())

    print("\n===== CONECTIVIDAD =====")

    if grafo.is_directed():
        conectado = nx.is_weakly_connected(grafo)
    else:
        conectado = nx.is_connected(grafo)

    print("Grafo conectado:", conectado)

    print("\n===== MUESTRA DE NODOS =====")

    for nodo, datos in list(grafo.nodes(data=True))[:3]:

        print("Nodo:", nodo)
        print("Latitud:", datos.get("y"))
        print("Longitud:", datos.get("x"))
        print("----------------------------")

    print("\n===== VALIDACION COMPLETADA =====")


if __name__ == "__main__":
    validar_grafo()
  