
import math
import networkx as nx

from herramientas.gestor_grafo import (
    cargar_grafo
)

from herramientas.localizador_mercados import (
    obtener_mercado_por_id
)


def calcular_ruta_nodos(nodo_origen, nodo_destino):
    """
    Calcula la ruta de menor distancia entre dos
    nodos de la red vial mediante Dijkstra.
    """

    grafo = cargar_grafo()

    if nodo_origen not in grafo:
        raise ValueError(
            f"Nodo de origen inexistente: {nodo_origen}"
        )

    if nodo_destino not in grafo:
        raise ValueError(
            f"Nodo de destino inexistente: {nodo_destino}"
        )

    try:

        distancia_m, ruta = nx.single_source_dijkstra(
            grafo,
            source=nodo_origen,
            target=nodo_destino,
            weight="length"
        )

    except nx.NetworkXNoPath:

        raise ValueError(
            "No existe una ruta vial entre los nodos."
        )

    if not math.isfinite(distancia_m) or distancia_m < 0:
        raise ValueError(
            "La distancia calculada no es valida."
        )

    return {
        "nodo_origen": nodo_origen,
        "nodo_destino": nodo_destino,
        "ruta_nodos": ruta,
        "cantidad_nodos": len(ruta),
        "distancia_m": float(distancia_m),
        "distancia_km": float(distancia_m) / 1000,
        "algoritmo": "Dijkstra"
    }


def calcular_ruta_mercados(id_origen, id_destino):
    """
    Calcula una ruta vial entre dos mercados
    utilizando sus identificadores.
    """

    id_origen = id_origen.strip().upper()
    id_destino = id_destino.strip().upper()

    mercado_origen = obtener_mercado_por_id(
        id_origen
    )

    mercado_destino = obtener_mercado_por_id(
        id_destino
    )

    if not mercado_origen:
        raise ValueError(
            f"Mercado de origen no encontrado: {id_origen}"
        )

    if not mercado_destino:
        raise ValueError(
            f"Mercado de destino no encontrado: {id_destino}"
        )

    if not mercado_origen["componente_principal"]:
        raise ValueError(
            "El mercado de origen no pertenece "
            "al componente principal."
        )

    if not mercado_destino["componente_principal"]:
        raise ValueError(
            "El mercado de destino no pertenece "
            "al componente principal."
        )

    resultado = calcular_ruta_nodos(
        mercado_origen["nodo_osm"],
        mercado_destino["nodo_osm"]
    )

    resultado.update({
        "id_origen": id_origen,
        "nombre_origen": mercado_origen["nombre"],
        "id_destino": id_destino,
        "nombre_destino": mercado_destino["nombre"],
        "distancia_acceso_origen_m":
            mercado_origen["distancia_nodo_m"],
        "distancia_acceso_destino_m":
            mercado_destino["distancia_nodo_m"]
    })

    return resultado


def calcular_ida_retorno(id_origen, id_destino):
    """
    Calcula independientemente la ida y el retorno,
    respetando los sentidos de circulacion.
    """

    ida = calcular_ruta_mercados(
        id_origen,
        id_destino
    )

    retorno = calcular_ruta_mercados(
        id_destino,
        id_origen
    )

    distancia_total_m = (
        ida["distancia_m"]
        + retorno["distancia_m"]
    )

    return {
        "ida": ida,
        "retorno": retorno,
        "distancia_total_m": distancia_total_m,
        "distancia_total_km": distancia_total_m / 1000
    }


def mostrar_ruta(resultado):
    """
    Presenta los resultados de una ruta.
    """

    print("\n===== RESULTADO DE LA RUTA =====")

    print(
        f"Origen: {resultado['nombre_origen']} "
        f"({resultado['id_origen']})"
    )

    print(
        f"Destino: {resultado['nombre_destino']} "
        f"({resultado['id_destino']})"
    )

    print(
        f"Nodo origen: {resultado['nodo_origen']}"
    )

    print(
        f"Nodo destino: {resultado['nodo_destino']}"
    )

    print(
        f"Algoritmo: {resultado['algoritmo']}"
    )

    print(
        f"Nodos recorridos: "
        f"{resultado['cantidad_nodos']}"
    )

    print(
        f"Distancia vial: "
        f"{resultado['distancia_m']:.2f} metros"
    )

    print(
        f"Distancia vial: "
        f"{resultado['distancia_km']:.3f} km"
    )

    print(
        f"Separacion origen-nodo: "
        f"{resultado['distancia_acceso_origen_m']:.2f} m"
    )

    print(
        f"Separacion destino-nodo: "
        f"{resultado['distancia_acceso_destino_m']:.2f} m"
    )


def main():

    print("===== CALCULADOR DE RUTAS LOGIANDES =====")
    print("Algoritmo: Dijkstra")
    print("Criterio: menor distancia vial")

    while True:

        print("\n===== MENU PRINCIPAL =====")
        print("1. Calcular ruta entre mercados")
        print("2. Calcular ida y retorno")
        print("3. Salir")

        opcion = input(
            "\nSeleccione una opcion: "
        ).strip()

        if opcion == "3":
            print("Calculador finalizado.")
            break

        if opcion not in ("1", "2"):
            print("Opcion no valida.")
            continue

        id_origen = input(
            "Ingrese ID del mercado de origen: "
        ).strip()

        id_destino = input(
            "Ingrese ID del mercado de destino: "
        ).strip()

        if not id_origen or not id_destino:
            print("Debe ingresar ambos identificadores.")
            continue

        try:

            if opcion == "1":

                resultado = calcular_ruta_mercados(
                    id_origen,
                    id_destino
                )

                mostrar_ruta(resultado)

            elif opcion == "2":

                resultado = calcular_ida_retorno(
                    id_origen,
                    id_destino
                )

                print("\n===== RECORRIDO DE IDA =====")

                mostrar_ruta(resultado["ida"])

                print("\n===== RECORRIDO DE RETORNO =====")

                mostrar_ruta(resultado["retorno"])

                print("\n===== DISTANCIA TOTAL =====")

                print(
                    f"Ida y retorno: "
                    f"{resultado['distancia_total_km']:.3f} km"
                )

        except (ValueError, LookupError) as error:

            print(f"\nError: {error}")


if __name__ == "__main__":
    main()
      