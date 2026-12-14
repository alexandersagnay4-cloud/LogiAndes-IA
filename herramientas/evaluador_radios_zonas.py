
import json

from itertools import combinations

import geopandas as gpd
import osmnx as ox

from herramientas.gestor_grafo import (
    cargar_grafo
)

from herramientas.diagnostico_zonas_geograficas import (
    construir_geodataframe_mercados
)


CRS_METRICO = "EPSG:32717"

RADIOS_PRUEBA = [
    100,
    200,
    300,
    350,
    400,
    500
]


# ==========================================
# PREPARAR INFORMACION GEOGRAFICA
# ==========================================

def preparar_datos():

    mercados = (
        construir_geodataframe_mercados()
        .to_crs(CRS_METRICO)
    )

    grafo = cargar_grafo()

    aristas = ox.graph_to_gdfs(
        grafo,
        nodes=False,
        edges=True,
        fill_edge_geometry=True
    )

    aristas = aristas.to_crs(
        CRS_METRICO
    )

    aristas = aristas[
        ["geometry"]
    ].reset_index()

    if mercados.geometry.isna().any():

        raise ValueError(
            "Existen mercados sin geometria."
        )

    if aristas.geometry.isna().any():

        raise ValueError(
            "Existen aristas sin geometria."
        )

    if not mercados.geometry.is_valid.all():

        raise ValueError(
            "Existen mercados con geometria invalida."
        )

    if not aristas.geometry.is_valid.all():

        raise ValueError(
            "Existen aristas con geometria invalida."
        )

    return mercados, aristas


# ==========================================
# CONSTRUIR AREAS DE INFLUENCIA
# ==========================================

def construir_areas(mercados, radio_m):

    if radio_m <= 0:

        raise ValueError(
            "El radio debe ser positivo."
        )

    areas = mercados[
        ["id", "nombre", "zona", "geometry"]
    ].copy()

    areas["geometry"] = (
        areas.geometry.buffer(radio_m)
    )

    return areas


# ==========================================
# DETECTAR SOLAPAMIENTOS
# ==========================================

def detectar_solapamientos(areas):

    registros = areas.to_dict(
        "records"
    )

    conflictos = []

    for primero, segundo in combinations(
        registros, 2
    ):

        if primero["zona"] == segundo["zona"]:

            continue

        interseccion = primero[
            "geometry"
        ].intersection(
            segundo["geometry"]
        )

        if interseccion.area > 0:

            conflictos.append({
                "mercado_1": primero["nombre"],
                "zona_1": primero["zona"],
                "mercado_2": segundo["nombre"],
                "zona_2": segundo["zona"],
                "area_compartida_m2": round(
                    interseccion.area,
                    2
                )
            })

    return conflictos


# ==========================================
# AGRUPAR AREAS POR ZONA
# ==========================================

def agrupar_areas_por_zona(areas):

    registros = []

    for zona in ("A", "B", "C"):

        grupo = areas[
            areas["zona"] == zona
        ]

        if grupo.empty:

            continue

        geometria = (
            grupo.geometry.union_all()
        )

        registros.append({
            "zona": zona,
            "geometry": geometria
        })

    return gpd.GeoDataFrame(
        registros,
        geometry="geometry",
        crs=areas.crs
    )


# ==========================================
# EVALUAR COBERTURA DE ARISTAS
# ==========================================

def evaluar_cobertura(aristas, zonas):

    coincidencias = gpd.sjoin(
        aristas,
        zonas,
        how="inner",
        predicate="intersects"
    )

    agrupadas = coincidencias.groupby(
        ["u", "v", "key"]
    )["zona"].agg(
        lambda valores: sorted(set(valores))
    )

    total = len(aristas)

    cobertura = {
        "A": 0,
        "B": 0,
        "C": 0,
        "MULTIZONA": 0,
        "SIN_COBERTURA": 0
    }

    for zonas_arista in agrupadas:

        if len(zonas_arista) == 1:

            cobertura[
                zonas_arista[0]
            ] += 1

        else:

            cobertura["MULTIZONA"] += 1

    cobertura["SIN_COBERTURA"] = (
        total - len(agrupadas)
    )

    total_cubiertas = (
        total - cobertura["SIN_COBERTURA"]
    )

    if sum(cobertura.values()) != total:

        raise ValueError(
            "Los conteos de cobertura "
            "no coinciden con el total."
        )

    return {
        "total_aristas": total,
        "aristas_con_cobertura": total_cubiertas,
        "aristas_sin_cobertura": (
            cobertura["SIN_COBERTURA"]
        ),
        "porcentaje_cobertura": round(
            total_cubiertas / total * 100,
            4
        ),
        "distribucion": cobertura
    }


# ==========================================
# EVALUAR UN RADIO
# ==========================================

def evaluar_radio(
    mercados,
    aristas,
    radio_m
):

    areas = construir_areas(
        mercados,
        radio_m
    )

    conflictos = detectar_solapamientos(
        areas
    )

    zonas = agrupar_areas_por_zona(
        areas
    )

    cobertura = evaluar_cobertura(
        aristas,
        zonas
    )

    superficies = {}

    for _, zona in zonas.iterrows():

        superficies[zona["zona"]] = round(
            zona.geometry.area / 1000000,
            6
        )

    return {
        "radio_m": radio_m,
        "total_mercados": len(mercados),
        "total_conflictos": len(conflictos),
        "conflictos": conflictos,
        "superficie_por_zona_km2": superficies,
        "cobertura": cobertura,
        "modelo_experimental": True,
        "limites_oficiales": False,
        "clasificacion_definitiva": False
    }


# ==========================================
# MOSTRAR RESULTADOS
# ==========================================

def mostrar_resultado(resultado):

    print(
        "\n===== RADIO:",
        resultado["radio_m"],
        "METROS ====="
    )

    print(
        "Mercados:",
        resultado["total_mercados"]
    )

    print(
        "Conflictos entre areas:",
        resultado["total_conflictos"]
    )

    cobertura = resultado["cobertura"]

    print(
        "Total aristas:",
        cobertura["total_aristas"]
    )

    print(
        "Aristas con cobertura:",
        cobertura["aristas_con_cobertura"]
    )

    print(
        "Aristas sin cobertura:",
        cobertura["aristas_sin_cobertura"]
    )

    print(
        "Porcentaje de cobertura:",
        cobertura["porcentaje_cobertura"],
        "%"
    )

    print("\nDistribucion:")

    print(json.dumps(
        cobertura["distribucion"],
        indent=4,
        ensure_ascii=False
    ))

    print("\nSuperficie por zona (km2):")

    print(json.dumps(
        resultado["superficie_por_zona_km2"],
        indent=4,
        ensure_ascii=False
    ))

    if resultado["conflictos"]:

        print("\nConflictos detectados:")

        print(json.dumps(
            resultado["conflictos"],
            indent=4,
            ensure_ascii=False
        ))


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print(
        "===== EVALUADOR DE RADIOS "
        "GEOGRAFICOS LOGIANDES ====="
    )

    print(
        "\nPreparando mercados "
        "y geometria del grafo..."
    )

    mercados, aristas = preparar_datos()

    print("Mercados:", len(mercados))

    print("Aristas:", len(aristas))

    print("CRS metrico:", aristas.crs)

    resultados = []

    for radio in RADIOS_PRUEBA:

        resultado = evaluar_radio(
            mercados,
            aristas,
            radio
        )

        resultados.append(resultado)

        mostrar_resultado(resultado)

    print("\n===== RESUMEN COMPARATIVO =====")

    print(
        f"{'Radio':>8}"
        f"{'Conflictos':>12}"
        f"{'Cubiertas':>12}"
        f"{'Multizona':>12}"
        f"{'Cobertura':>12}"
    )

    for resultado in resultados:

        cobertura = resultado["cobertura"]

        print(
            f"{resultado['radio_m']:>8}"
            f"{resultado['total_conflictos']:>12}"
            f"{cobertura['aristas_con_cobertura']:>12}"
            f"{cobertura['distribucion']['MULTIZONA']:>12}"
            f"{cobertura['porcentaje_cobertura']:>11.4f}%"
        )

    print("\n===== LIMITACIONES =====")

    print("Modelo experimental: True")

    print("Normativa ficticia: True")

    print("Limites oficiales: False")

    print("Clasificacion definitiva: False")

    print(
        "Las aristas cubiertas representan "
        "intersecciones espaciales, no una "
        "clasificacion normativa confirmada."
    )

    print(
        "\n===== EVALUACION COMPLETADA ====="
    )


if __name__ == "__main__":

    main()
     