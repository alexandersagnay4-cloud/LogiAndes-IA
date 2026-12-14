
from itertools import combinations

import geopandas as gpd

from shapely.geometry import Point

from herramientas.localizador_mercados import (
    localizar_mercados
)

from herramientas.clasificador_zonas import (
    clasificar_mercado
)


def construir_geodataframe_mercados():

    registros = []

    for mercado in localizar_mercados():

        registros.append({
            "id": mercado["id"],
            "nombre": mercado["nombre"],
            "zona": clasificar_mercado(
                mercado["id"]
            ),
            "latitud": mercado["latitud"],
            "longitud": mercado["longitud"],
            "geometry": Point(
                mercado["longitud"],
                mercado["latitud"]
            )
        })

    if not registros:

        raise ValueError(
            "No se encontraron mercados."
        )

    return gpd.GeoDataFrame(
        registros,
        geometry="geometry",
        crs="EPSG:4326"
    )


def calcular_distancias_entre_zonas(
    mercados
):

    # Proyeccion UTM zona 17 sur.
    # Permite trabajar con distancias en metros.

    mercados_metricos = mercados.to_crs(
        "EPSG:32717"
    )

    registros = mercados_metricos.to_dict(
        "records"
    )

    resultados = []

    for primero, segundo in combinations(
        registros, 2
    ):

        if primero["zona"] == segundo["zona"]:

            continue

        distancia = primero[
            "geometry"
        ].distance(
            segundo["geometry"]
        )

        resultados.append({
            "id_1": primero["id"],
            "mercado_1": primero["nombre"],
            "zona_1": primero["zona"],
            "id_2": segundo["id"],
            "mercado_2": segundo["nombre"],
            "zona_2": segundo["zona"],
            "distancia_m": float(distancia)
        })

    return sorted(
        resultados,
        key=lambda registro: registro[
            "distancia_m"
        ]
    )


def diagnosticar_envolventes(mercados):

    metricos = mercados.to_crs(
        "EPSG:32717"
    )

    zona_a = metricos[
        metricos["zona"] == "A"
    ]

    zona_b = metricos[
        metricos["zona"] == "B"
    ]

    if len(zona_a) < 3 or len(zona_b) < 3:

        raise ValueError(
            "Se requieren al menos tres puntos "
            "por zona para este diagnostico."
        )

    envolvente_a = (
        zona_a.geometry.union_all().convex_hull
    )

    envolvente_b = (
        zona_b.geometry.union_all().convex_hull
    )

    interseccion = envolvente_a.intersection(
        envolvente_b
    )

    conflictos = []

    for _, mercado in metricos.iterrows():

        dentro_a = envolvente_a.covers(
            mercado.geometry
        )

        dentro_b = envolvente_b.covers(
            mercado.geometry
        )

        if dentro_a and mercado["zona"] != "A":

            conflictos.append({
                "id": mercado["id"],
                "nombre": mercado["nombre"],
                "zona_normativa": mercado["zona"],
                "envolvente": "A"
            })

        if dentro_b and mercado["zona"] != "B":

            conflictos.append({
                "id": mercado["id"],
                "nombre": mercado["nombre"],
                "zona_normativa": mercado["zona"],
                "envolvente": "B"
            })

    return {
        "area_a_km2": (
            envolvente_a.area / 1000000
        ),
        "area_b_km2": (
            envolvente_b.area / 1000000
        ),
        "existe_interseccion": (
            not interseccion.is_empty
        ),
        "area_interseccion_km2": (
            interseccion.area / 1000000
        ),
        "conflictos": conflictos,
        "poligonos_definitivos": False
    }


def main():

    print(
        "===== DIAGNOSTICO GEOGRAFICO "
        "DE ZONAS LOGIANDES ====="
    )

    mercados = construir_geodataframe_mercados()

    print("\n===== INFORMACION GENERAL =====")

    print("Total mercados:", len(mercados))

    print("CRS original:", mercados.crs)

    print("CRS metrico: EPSG:32717")

    print(
        "Geometrias nulas:",
        mercados.geometry.isna().sum()
    )

    print("\nMercados por zona:")

    print(
        mercados["zona"].value_counts().to_string()
    )

    distancias = calcular_distancias_entre_zonas(
        mercados
    )

    print(
        "\n===== MERCADOS DE DISTINTAS "
        "ZONAS MAS CERCANOS ====="
    )

    for registro in distancias[:15]:

        print(
            f"{registro['mercado_1']} "
            f"({registro['zona_1']}) -> "
            f"{registro['mercado_2']} "
            f"({registro['zona_2']}) | "
            f"{registro['distancia_m']:.2f} m"
        )

    resultado = diagnosticar_envolventes(
        mercados
    )

    print(
        "\n===== DIAGNOSTICO DE "
        "ENVOLVENTES CONVEXAS ====="
    )

    print(
        f"Area envolvente A: "
        f"{resultado['area_a_km2']:.4f} km2"
    )

    print(
        f"Area envolvente B: "
        f"{resultado['area_b_km2']:.4f} km2"
    )

    print(
        "Existe interseccion:",
        resultado["existe_interseccion"]
    )

    print(
        f"Area de interseccion: "
        f"{resultado['area_interseccion_km2']:.4f} km2"
    )

    print(
        "Total conflictos:",
        len(resultado["conflictos"])
    )

    for conflicto in resultado["conflictos"]:

        print(
            f"- {conflicto['id']} | "
            f"{conflicto['nombre']} | "
            f"Zona normativa: "
            f"{conflicto['zona_normativa']} | "
            f"Dentro de envolvente: "
            f"{conflicto['envolvente']}"
        )

    print("\n===== LIMITACIONES =====")

    print("Normativa ficticia: True")

    print("Poligonos oficiales: False")

    print("Poligonos definitivos: False")

    print("Distancias calculadas en linea recta.")

    print(
        "\n===== DIAGNOSTICO COMPLETADO ====="
    )


if __name__ == "__main__":

    main()
       