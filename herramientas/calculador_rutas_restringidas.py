
import json
import math

from datetime import datetime

import networkx as nx

from herramientas.gestor_grafo import cargar_grafo

from herramientas.localizador_mercados import (
    obtener_mercado_por_id
)

from herramientas.calculador_rutas import (
    calcular_ruta_mercados
)

from herramientas.filtrador_grafo import (
    filtrar_grafo
)


# ==========================================
# VALIDAR MERCADO
# ==========================================

def validar_mercado(identificador):

    identificador = str(
        identificador
    ).strip().upper()

    mercado = obtener_mercado_por_id(
        identificador
    )

    if not mercado:

        raise ValueError(
            f"Mercado no encontrado: {identificador}"
        )

    return mercado


# ==========================================
# CALCULAR RUTA SOBRE UN GRAFO
# ==========================================

def calcular_ruta_grafo(
    grafo,
    nodo_origen,
    nodo_destino
):

    if nodo_origen not in grafo:

        raise ValueError(
            "El nodo de origen no existe."
        )

    if nodo_destino not in grafo:

        raise ValueError(
            "El nodo de destino no existe."
        )

    try:

        distancia, ruta = nx.single_source_dijkstra(
            grafo,
            source=nodo_origen,
            target=nodo_destino,
            weight="length"
        )

    except nx.NetworkXNoPath:

        raise ValueError(
            "No existe una ruta entre los mercados "
            "con las restricciones aplicadas."
        )

    aristas_recorridas = []

    # Identificar las aristas exactas del recorrido

    for u, v in zip(ruta[:-1], ruta[1:]):

        opciones = grafo.get_edge_data(u, v)

        clave, datos = min(
            opciones.items(),
            key=lambda elemento: float(
                elemento[1]["length"]
            )
        )

        aristas_recorridas.append({
            "origen": int(u),
            "destino": int(v),
            "clave": int(clave),
            "longitud_m": float(datos["length"]),
            "nombre": datos.get("name", "Sin nombre"),
            "highway": datos.get("highway"),
            "access": datos.get("access"),
            "maxspeed": datos.get("maxspeed"),
            "tunnel": datos.get("tunnel")
        })

    distancia_aristas = sum(
        arista["longitud_m"]
        for arista in aristas_recorridas
    )

    if not math.isclose(
        distancia,
        distancia_aristas,
        rel_tol=1e-9,
        abs_tol=1e-6
    ):

        raise ValueError(
            "La distancia de las aristas no coincide "
            "con el resultado de Dijkstra."
        )

    return {
        "nodo_origen": int(nodo_origen),
        "nodo_destino": int(nodo_destino),
        "ruta_nodos": [int(n) for n in ruta],
        "ruta_aristas": aristas_recorridas,
        "cantidad_nodos": len(ruta),
        "cantidad_aristas": len(aristas_recorridas),
        "distancia_m": float(distancia),
        "distancia_km": float(distancia) / 1000,
        "algoritmo": "Dijkstra"
    }


# ==========================================
# CALCULAR RUTA ENTRE MERCADOS
# ==========================================

def calcular_ruta_restringida(
    id_origen,
    id_destino,
    camion_id,
    momento,
    grafo_filtrado=None,
    informe_filtrado=None
):

    if not isinstance(momento, datetime):

        raise TypeError(
            "El momento debe ser datetime."
        )

    camion_id = str(camion_id).strip().upper()

    origen = validar_mercado(id_origen)

    destino = validar_mercado(id_destino)

    # Crear el grafo filtrado cuando sea necesario

    if grafo_filtrado is None:

        grafo_filtrado, informe_filtrado = filtrar_grafo(
            camion_id,
            momento
        )

    if informe_filtrado is None:

        raise ValueError(
            "Se requiere el informe del grafo filtrado."
        )

    if (
        informe_filtrado["camion"] != camion_id
        or informe_filtrado["momento"] != momento.isoformat()
    ):

        raise ValueError(
            "El grafo filtrado no corresponde "
            "al camion o momento solicitado."
        )

    resultado = calcular_ruta_grafo(
        grafo_filtrado,
        origen["nodo_osm"],
        destino["nodo_osm"]
    )

    # Comprobar que todas las aristas utilizadas
    # existen en el grafo filtrado

    aristas_validas = all(
        grafo_filtrado.has_edge(
            arista["origen"],
            arista["destino"],
            arista["clave"]
        )
        for arista in resultado["ruta_aristas"]
    )

    if not aristas_validas:

        raise ValueError(
            "La ruta contiene aristas no habilitadas."
        )

    sin_acceso_explicito = sum(
        1
        for arista in resultado["ruta_aristas"]
        if not arista["access"]
    )

    resultado.update({
        "id_origen": origen["id"],
        "nombre_origen": origen["nombre"],
        "id_destino": destino["id"],
        "nombre_destino": destino["nombre"],
        "distancia_acceso_origen_m":
            origen["distancia_nodo_m"],
        "distancia_acceso_destino_m":
            destino["distancia_nodo_m"],
        "camion": camion_id,
        "momento_referencia": momento.isoformat(),
        "aristas_validas_en_grafo_filtrado":
            aristas_validas,
        "aristas_sin_acceso_explicito":
            sin_acceso_explicito,
        "informe_filtrado": informe_filtrado,
        "pendientes_verificadas": False,
        "zonas_viales_verificadas": False,
        "evaluacion_temporal_completa": False,
        "cumplimiento_integral_verificado": False
    })

    return resultado


# ==========================================
# COMPARAR RUTA ORIGINAL Y RESTRINGIDA
# ==========================================

def comparar_rutas(
    id_origen,
    id_destino,
    camion_id,
    momento
):

    original = calcular_ruta_mercados(
        id_origen,
        id_destino
    )

    restringida = calcular_ruta_restringida(
        id_origen,
        id_destino,
        camion_id,
        momento
    )

    distancia_original = original["distancia_m"]

    distancia_restringida = restringida["distancia_m"]

    diferencia = (
        distancia_restringida - distancia_original
    )

    # Eliminar diferencias numericas insignificantes

    if abs(diferencia) < 1e-6:

        diferencia = 0.0

    if diferencia < 0:

        raise ValueError(
            "La ruta filtrada no deberia ser mas corta "
            "que la ruta original."
        )

    porcentaje = (
        diferencia / distancia_original * 100
        if distancia_original > 0
        else 0.0
    )

    return {
        "original": original,
        "restringida": restringida,
        "diferencia_m": diferencia,
        "diferencia_km": diferencia / 1000,
        "incremento_porcentual": porcentaje,
        "mismos_nodos": (
            original["ruta_nodos"]
            == restringida["ruta_nodos"]
        )
    }


# ==========================================
# CALCULAR IDA Y RETORNO
# ==========================================

def calcular_ida_retorno_restringido(
    id_origen,
    id_destino,
    camion_id,
    momento
):

    camion_id = str(camion_id).strip().upper()

    # Reutilizar un mismo grafo para ambos recorridos

    grafo, informe = filtrar_grafo(
        camion_id,
        momento
    )

    ida = calcular_ruta_restringida(
        id_origen,
        id_destino,
        camion_id,
        momento,
        grafo,
        informe
    )

    retorno = calcular_ruta_restringida(
        id_destino,
        id_origen,
        camion_id,
        momento,
        grafo,
        informe
    )

    total = (
        ida["distancia_m"]
        + retorno["distancia_m"]
    )

    return {
        "ida": ida,
        "retorno": retorno,
        "distancia_total_m": total,
        "distancia_total_km": total / 1000,
        "misma_hora_referencia": True,
        "evaluacion_temporal_completa": False
    }


# ==========================================
# MOSTRAR RESULTADO
# ==========================================

def mostrar_ruta(resultado):

    print("\n===== RUTA RESTRINGIDA =====")

    print(
        f"Origen: {resultado['nombre_origen']} "
        f"({resultado['id_origen']})"
    )

    print(
        f"Destino: {resultado['nombre_destino']} "
        f"({resultado['id_destino']})"
    )

    print(f"Camion: {resultado['camion']}")

    print(
        f"Momento de referencia: "
        f"{resultado['momento_referencia']}"
    )

    print(
        f"Algoritmo: {resultado['algoritmo']}"
    )

    print(
        f"Nodos recorridos: "
        f"{resultado['cantidad_nodos']}"
    )

    print(
        f"Aristas recorridas: "
        f"{resultado['cantidad_aristas']}"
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
        "Aristas validas en grafo filtrado:",
        resultado["aristas_validas_en_grafo_filtrado"]
    )

    print(
        "Aristas sin acceso explicito:",
        resultado["aristas_sin_acceso_explicito"]
    )

    print(
        "Aristas excluidas del grafo:",
        resultado["informe_filtrado"]["aristas_excluidas"]
    )

    print("\n===== LIMITACIONES =====")

    print("Pendientes verificadas: False")

    print("Zonas viales verificadas: False")

    print("Evaluacion temporal completa: False")

    print("Cumplimiento integral verificado: False")


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print(
        "===== CALCULADOR DE RUTAS "
        "RESTRINGIDAS LOGIANDES ====="
    )

    print("Algoritmo: Dijkstra")

    print("Criterio: menor distancia vial habilitada")

    while True:

        print("\n===== MENU PRINCIPAL =====")

        print("1. Calcular ruta restringida")

        print("2. Comparar ruta original y restringida")

        print("3. Calcular ida y retorno restringidos")

        print("4. Salir")

        opcion = input(
            "\nSeleccione una opcion: "
        ).strip()

        if opcion == "4":

            print("Programa finalizado.")

            break

        if opcion not in ("1", "2", "3"):

            print("Opcion no valida.")

            continue

        try:

            id_origen = input(
                "ID del mercado de origen: "
            ).strip().upper()

            id_destino = input(
                "ID del mercado de destino: "
            ).strip().upper()

            camion_id = input(
                "ID del camion: "
            ).strip().upper()

            fecha = input(
                "Fecha (AAAA-MM-DD): "
            ).strip()

            hora = input(
                "Hora (HH:MM): "
            ).strip()

            momento = datetime.strptime(
                f"{fecha} {hora}",
                "%Y-%m-%d %H:%M"
            )

            if opcion == "1":

                resultado = calcular_ruta_restringida(
                    id_origen,
                    id_destino,
                    camion_id,
                    momento
                )

                mostrar_ruta(resultado)

            elif opcion == "2":

                resultado = comparar_rutas(
                    id_origen,
                    id_destino,
                    camion_id,
                    momento
                )

                mostrar_ruta(
                    resultado["restringida"]
                )

                print("\n===== COMPARACION =====")

                print(
                    "Distancia original:",
                    round(
                        resultado["original"]["distancia_km"],
                        3
                    ),
                    "km"
                )

                print(
                    "Distancia restringida:",
                    round(
                        resultado["restringida"]["distancia_km"],
                        3
                    ),
                    "km"
                )

                print(
                    "Diferencia:",
                    round(resultado["diferencia_m"], 2),
                    "metros"
                )

                print(
                    "Incremento porcentual:",
                    round(
                        resultado["incremento_porcentual"],
                        4
                    ),
                    "%"
                )

                print(
                    "Misma secuencia de nodos:",
                    resultado["mismos_nodos"]
                )

            elif opcion == "3":

                resultado = calcular_ida_retorno_restringido(
                    id_origen,
                    id_destino,
                    camion_id,
                    momento
                )

                print("\n===== IDA =====")

                mostrar_ruta(resultado["ida"])

                print("\n===== RETORNO =====")

                mostrar_ruta(resultado["retorno"])

                print("\n===== DISTANCIA TOTAL =====")

                print(
                    f"Ida y retorno: "
                    f"{resultado['distancia_total_km']:.3f} km"
                )

                print(
                    "Nota: ambos recorridos utilizan "
                    "la misma hora de referencia."
                )

        except (
            ValueError,
            TypeError,
            KeyError,
            FileNotFoundError,
            nx.NetworkXException
        ) as error:

            print(f"\nError: {error}")


if __name__ == "__main__":

    main()
   