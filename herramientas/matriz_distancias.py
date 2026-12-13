
import csv
import json
import math
import time
from pathlib import Path

import networkx as nx

from herramientas.gestor_grafo import (
    cargar_grafo
)

from herramientas.localizador_mercados import (
    localizar_mercados
)


BASE_DIR = Path(__file__).resolve().parent.parent

CARPETA_MAPA = BASE_DIR / "datos_mapa"

ARCHIVO_JSON = (
    CARPETA_MAPA / "matriz_distancias.json"
)

ARCHIVO_CSV = (
    CARPETA_MAPA / "matriz_distancias.csv"
)


def calcular_matriz_distancias():

    grafo = cargar_grafo()

    mercados = localizar_mercados()

    if not mercados:
        raise ValueError(
            "No se encontraron mercados."
        )

    # Ordenar mercados por identificador
    mercados = sorted(
        mercados,
        key=lambda mercado: mercado["id"]
    )

    identificadores = [
        mercado["id"]
        for mercado in mercados
    ]

    # Validar identificadores unicos
    if len(identificadores) != len(set(identificadores)):
        raise ValueError(
            "Existen identificadores duplicados."
        )

    # Validar los mercados antes del calculo
    for mercado in mercados:

        if mercado["nodo_osm"] not in grafo:
            raise ValueError(
                f"Nodo inexistente: {mercado['id']}"
            )

        if not mercado["componente_principal"]:
            raise ValueError(
                f"Mercado fuera del componente principal: "
                f"{mercado['id']}"
            )

        if mercado["distancia_nodo_m"] > 100:
            raise ValueError(
                f"Mercado demasiado alejado de su nodo: "
                f"{mercado['id']}"
            )

    matriz = {}

    total = len(mercados)

    inicio = time.perf_counter()

    print("\n===== CALCULO DE DISTANCIAS =====")

    # Ejecutar Dijkstra una vez por origen
    for indice, origen in enumerate(mercados, start=1):

        id_origen = origen["id"]

        nodo_origen = origen["nodo_osm"]

        distancias = nx.single_source_dijkstra_path_length(
            grafo,
            source=nodo_origen,
            weight="length"
        )

        fila = {}

        # Recuperar las distancias hacia cada mercado
        for destino in mercados:

            id_destino = destino["id"]

            nodo_destino = destino["nodo_osm"]

            distancia = distancias.get(
                nodo_destino
            )

            if distancia is None:

                fila[id_destino] = None

            else:

                fila[id_destino] = float(
                    distancia
                )

        matriz[id_origen] = fila

        print(
            f"[{indice}/{total}] "
            f"{id_origen} - {origen['nombre']}"
        )

    tiempo_calculo = (
        time.perf_counter() - inicio
    )

    return {
        "algoritmo": "Dijkstra",
        "criterio": "Menor distancia vial",
        "unidad": "metros",
        "grafo_dirigido": grafo.is_directed(),
        "nodos_grafo": grafo.number_of_nodes(),
        "aristas_grafo": grafo.number_of_edges(),
        "cantidad_mercados": total,
        "tiempo_calculo_s": tiempo_calculo,
        "identificadores": identificadores,
        "mercados": mercados,
        "distancias": matriz
    }


def validar_matriz_distancias(resultado):

    identificadores = resultado["identificadores"]

    matriz = resultado["distancias"]

    total = len(identificadores)

    errores = []

    rutas_validas = 0

    rutas_inexistentes = 0

    pares_asimetricos = 0

    pares_simetricos = 0

    distancias_positivas = []

    if set(matriz) != set(identificadores):

        errores.append(
            "Los origenes no coinciden con los mercados."
        )

    for origen in identificadores:

        fila = matriz.get(origen, {})

        if set(fila) != set(identificadores):

            errores.append(
                f"Fila incompleta o incorrecta: {origen}"
            )

        for destino in identificadores:

            distancia = fila.get(destino)

            if distancia is None:

                rutas_inexistentes += 1

                errores.append(
                    f"Ruta inexistente: {origen} -> {destino}"
                )

                continue

            if not math.isfinite(distancia) or distancia < 0:

                errores.append(
                    f"Distancia invalida: {origen} -> {destino}"
                )

                continue

            rutas_validas += 1

            # La diagonal debe ser cero
            if origen == destino and distancia != 0:

                errores.append(
                    f"Diagonal incorrecta: {origen}"
                )

            if distancia > 0:

                distancias_positivas.append(
                    distancia
                )

    # Comparar ida y retorno sin repetir parejas
    for i, origen in enumerate(identificadores):

        for destino in identificadores[i + 1:]:

            ida = matriz.get(
                origen, {}
            ).get(destino)

            retorno = matriz.get(
                destino, {}
            ).get(origen)

            if ida is None or retorno is None:
                continue

            if math.isclose(
                ida,
                retorno,
                rel_tol=0,
                abs_tol=0.01
            ):

                pares_simetricos += 1

            else:

                pares_asimetricos += 1

    return {
        "dimension": f"{total} x {total}",
        "valores_esperados": total * total,
        "rutas_validas": rutas_validas,
        "rutas_inexistentes": rutas_inexistentes,
        "pares_simetricos": pares_simetricos,
        "pares_asimetricos": pares_asimetricos,
        "distancia_minima_positiva_m": min(
            distancias_positivas,
            default=0
        ),
        "distancia_maxima_m": max(
            distancias_positivas,
            default=0
        ),
        "distancia_promedio_m": (
            sum(distancias_positivas)
            / len(distancias_positivas)
            if distancias_positivas
            else 0
        ),
        "cantidad_errores": len(errores),
        "errores": errores,
        "matriz_valida": len(errores) == 0
    }


def guardar_matriz_distancias(resultado):

    CARPETA_MAPA.mkdir(
        parents=True,
        exist_ok=True
    )

    # Guardar formato JSON para el sistema
    with open(
        ARCHIVO_JSON,
        "w",
        encoding="utf-8"
    ) as archivo:

        json.dump(
            resultado,
            archivo,
            ensure_ascii=False,
            indent=4,
            allow_nan=False
        )

    identificadores = resultado["identificadores"]

    matriz = resultado["distancias"]

    # Guardar formato CSV para revision externa
    with open(
        ARCHIVO_CSV,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as archivo:

        escritor = csv.writer(
            archivo,
            delimiter=";"
        )

        escritor.writerow(
            ["Origen/Destino"] + identificadores
        )

        for origen in identificadores:

            fila = [origen]

            for destino in identificadores:

                distancia = matriz[origen][destino]

                if distancia is None:

                    fila.append("SIN_RUTA")

                else:

                    fila.append(
                        f"{distancia:.2f}".replace(".", ",")
                    )

            escritor.writerow(fila)

    print("\n===== ARCHIVOS GENERADOS =====")

    print(f"JSON: {ARCHIVO_JSON}")

    print(f"CSV: {ARCHIVO_CSV}")


def cargar_matriz_distancias():

    if not ARCHIVO_JSON.exists():

        raise FileNotFoundError(
            "No existe la matriz de distancias. "
            "Debe generarla primero."
        )

    with open(
        ARCHIVO_JSON,
        "r",
        encoding="utf-8"
    ) as archivo:

        return json.load(archivo)


def obtener_distancia(id_origen, id_destino):

    id_origen = id_origen.strip().upper()

    id_destino = id_destino.strip().upper()

    resultado = cargar_matriz_distancias()

    matriz = resultado["distancias"]

    if id_origen not in matriz:

        raise ValueError(
            f"Origen inexistente: {id_origen}"
        )

    if id_destino not in matriz[id_origen]:

        raise ValueError(
            f"Destino inexistente: {id_destino}"
        )

    distancia = matriz[id_origen][id_destino]

    if distancia is None:

        raise ValueError(
            "No existe una ruta entre los mercados."
        )

    return distancia


def main():

    print("===== MATRIZ DE DISTANCIAS LOGIANDES =====")

    print("Algoritmo: Dijkstra")

    print("Unidad de almacenamiento: metros")

    resultado = calcular_matriz_distancias()

    validacion = validar_matriz_distancias(
        resultado
    )

    resultado["validacion"] = validacion

    print("\n===== RESUMEN DE LA MATRIZ =====")

    print(
        f"Mercados: "
        f"{resultado['cantidad_mercados']}"
    )

    print(
        f"Tiempo de calculo: "
        f"{resultado['tiempo_calculo_s']:.2f} segundos"
    )

    for clave, valor in validacion.items():

        if clave == "errores":
            continue

        if isinstance(valor, float):

            print(f"{clave}: {valor:.2f}")

        else:

            print(f"{clave}: {valor}")

    if not validacion["matriz_valida"]:

        print("\n===== ERRORES DETECTADOS =====")

        for error in validacion["errores"]:

            print(error)

        print(
            "\nNo se guardara una matriz invalida."
        )

        return

    guardar_matriz_distancias(
        resultado
    )

    print("\n===== MATRIZ COMPLETADA =====")


if __name__ == "__main__":
    main()
          