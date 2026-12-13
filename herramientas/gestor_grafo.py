
from pathlib import Path
from functools import lru_cache

import math
import osmnx as ox
import networkx as nx


# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent


# Ubicacion del grafo vial de Quito
ARCHIVO_GRAFO = (
    BASE_DIR
    / "datos_mapa"
    / "grafo_logiandes_ampliado.graphml"
)
  

@lru_cache(maxsize=1)
def cargar_grafo():

    # Verificar la existencia del archivo
    if not ARCHIVO_GRAFO.exists():

        raise FileNotFoundError(
            f"No se encontro el grafo: {ARCHIVO_GRAFO}"
        )

    # Cargar el grafo vial
    grafo = ox.load_graphml(
        filepath=ARCHIVO_GRAFO
    )

    # Validar que el grafo tenga informacion
    if grafo.number_of_nodes() == 0:

        raise ValueError(
            "El grafo no contiene nodos."
        )

    if grafo.number_of_edges() == 0:

        raise ValueError(
            "El grafo no contiene aristas."
        )

    # Validar el tipo de grafo
    if not grafo.is_directed():

        raise ValueError(
            "El grafo vial debe ser dirigido."
        )

    if not grafo.is_multigraph():

        raise ValueError(
            "Se esperaba un grafo con aristas multiples."
        )

    # Validar el sistema de coordenadas
    if not grafo.graph.get("crs"):

        raise ValueError(
            "El grafo no tiene un CRS definido."
        )

    # Validar las coordenadas de los nodos
    for nodo, datos in grafo.nodes(data=True):

        if "x" not in datos or "y" not in datos:

            raise ValueError(
                f"Nodo sin coordenadas: {nodo}"
            )

        if not (
            math.isfinite(float(datos["x"]))
            and math.isfinite(float(datos["y"]))
        ):

            raise ValueError(
                f"Coordenadas invalidas: {nodo}"
            )

    # Validar las longitudes de las aristas
    for origen, destino, clave, datos in grafo.edges(
        keys=True,
        data=True
    ):

        longitud = datos.get("length")

        if longitud is None:

            raise ValueError(
                f"Arista sin longitud: "
                f"{origen}, {destino}, {clave}"
            )

        longitud = float(longitud)

        if not math.isfinite(longitud) or longitud < 0:

            raise ValueError(
                f"Longitud invalida: "
                f"{origen}, {destino}, {clave}"
            )

    return grafo


def obtener_informacion_grafo():

    grafo = cargar_grafo()

    componentes_debiles = (
        nx.number_weakly_connected_components(grafo)
    )

    componentes_fuertes = (
        nx.number_strongly_connected_components(grafo)
    )

    componente_principal = max(
        nx.strongly_connected_components(grafo),
        key=len
    )

    total_nodos = grafo.number_of_nodes()

    porcentaje_conectividad = (
        len(componente_principal)
        / total_nodos
        * 100
    )

    informacion = {
        "archivo": ARCHIVO_GRAFO.name,
        "nodos": total_nodos,
        "aristas": grafo.number_of_edges(),
        "crs": str(grafo.graph.get("crs")),
        "dirigido": grafo.is_directed(),
        "multigrafo": grafo.is_multigraph(),
        "componentes_debiles": componentes_debiles,
        "componentes_fuertes": componentes_fuertes,
        "nodos_componente_principal": len(
            componente_principal
        ),
        "porcentaje_componente_principal": round(
            porcentaje_conectividad, 2
        )
    }

    return informacion


def main():

    print("===== GESTOR DEL GRAFO LOGIANDES =====")

    print("\nCargando y validando grafo vial...")

    grafo = cargar_grafo()

    print("\nGrafo cargado correctamente.")

    informacion = obtener_informacion_grafo()

    print("\n===== INFORMACION DEL GRAFO =====")

    for clave, valor in informacion.items():

        print(f"{clave}: {valor}")

    # Comprobar reutilizacion del grafo
    segundo_grafo = cargar_grafo()

    print("\n===== PRUEBA DE CACHE =====")

    print(
        "Misma instancia:",
        grafo is segundo_grafo
    )

    print("\n===== ATRIBUTOS DE NODOS =====")

    atributos_nodos = sorted({
        clave
        for _, datos in grafo.nodes(data=True)
        for clave in datos
    })

    print(atributos_nodos)

    print("\n===== ATRIBUTOS DE ARISTAS =====")

    atributos_aristas = sorted({
        clave
        for _, _, datos in grafo.edges(data=True)
        for clave in datos
    })

    print(atributos_aristas)

    print("\n===== VALIDACION COMPLETADA =====")


if __name__ == "__main__":
    main()
  