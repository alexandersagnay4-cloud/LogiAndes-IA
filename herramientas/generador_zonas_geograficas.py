
import json
import math

from pathlib import Path

import geopandas as gpd

from herramientas.diagnostico_zonas_geograficas import (
    construir_geodataframe_mercados
)

from herramientas.evaluador_radios_zonas import (
    construir_areas,
    detectar_solapamientos,
    agrupar_areas_por_zona
)


BASE_DIR = Path(__file__).resolve().parent.parent

ARCHIVO_ZONAS = (
    BASE_DIR
    / "datos_mapa"
    / "zonas_geograficas.geojson"
)

CRS_METRICO = "EPSG:32717"

CRS_GEOGRAFICO = "EPSG:4326"

RADIO_INFLUENCIA_M = 350


# ==========================================
# VALIDAR AREAS GEOGRAFICAS
# ==========================================

def validar_zonas(zonas, mercados):

    errores = []

    conflictos = []

    zonas_esperadas = {"A", "B", "C"}

    zonas_encontradas = set(zonas["zona"])

    if zonas_encontradas != zonas_esperadas:

        errores.append(
            "No se encontraron las tres zonas."
        )

    if len(zonas) != 3:

        errores.append(
            "Debe existir una geometria por zona."
        )

    if zonas.crs != mercados.crs:

        raise ValueError(
            "Los sistemas de coordenadas "
            "no coinciden."
        )

    if zonas.geometry.isna().any():

        errores.append(
            "Existen geometrías nulas."
        )

    if not zonas.geometry.is_valid.all():

        errores.append(
            "Existen geometrías invalidas."
        )

    if zonas.geometry.is_empty.any():

        errores.append(
            "Existen geometrías vacias."
        )

    if errores:

        return {
            "valido": False,
            "errores": errores,
            "conflictos": conflictos
        }

    # Comprobar intersecciones entre zonas.

    registros = zonas.to_dict("records")

    for i in range(len(registros)):

        for j in range(i + 1, len(registros)):

            primera = registros[i]

            segunda = registros[j]

            interseccion = primera[
                "geometry"
            ].intersection(
                segunda["geometry"]
            )

            if interseccion.area > 0:

                conflictos.append({
                    "zona_1": primera["zona"],
                    "zona_2": segunda["zona"],
                    "area_compartida_m2": (
                        float(interseccion.area)
                    )
                })

    # Comprobar que cada mercado pertenece
    # exclusivamente a su zona experimental.

    mercados_correctos = 0

    for _, mercado in mercados.iterrows():

        coincidencias = []

        for _, zona in zonas.iterrows():

            if zona.geometry.covers(
                mercado.geometry
            ):

                coincidencias.append(
                    zona["zona"]
                )

        if coincidencias == [mercado["zona"]]:

            mercados_correctos += 1

        else:

            errores.append(
                f"Conflicto en mercado "
                f"{mercado['id']}: "
                f"{coincidencias}"
            )

    return {
        "valido": (
            not errores
            and not conflictos
        ),
        "total_zonas": len(zonas),
        "total_mercados": len(mercados),
        "mercados_correctos": mercados_correctos,
        "total_conflictos": len(conflictos),
        "conflictos": conflictos,
        "errores": errores
    }


# ==========================================
# GENERAR ZONAS EXPERIMENTALES
# ==========================================

def generar_zonas_geograficas(
    radio_m=RADIO_INFLUENCIA_M
):

    if not math.isfinite(radio_m) or radio_m <= 0:

        raise ValueError(
            "El radio debe ser positivo y finito."
        )

    mercados = (
        construir_geodataframe_mercados()
        .to_crs(CRS_METRICO)
    )

    areas = construir_areas(
        mercados,
        radio_m
    )

    conflictos = detectar_solapamientos(
        areas
    )

    if conflictos:

        raise ValueError(
            "El radio seleccionado genera "
            "conflictos entre zonas."
        )

    zonas = agrupar_areas_por_zona(
        areas
    )

    nombres = {
        "A": "Centro Historico",
        "B": "Hipercentro y centro-norte",
        "C": "Resto del distrito"
    }

    zonas["nombre"] = zonas["zona"].map(
        nombres
    )

    zonas["radio_m"] = float(radio_m)

    zonas["cantidad_mercados"] = (
        zonas["zona"].map(
            mercados["zona"].value_counts()
        ).astype(int)
    )

    zonas["superficie_km2"] = (
        zonas.geometry.area / 1000000
    )

    zonas["metodo"] = (
        "Buffer de mercados agrupado por zona"
    )

    zonas["fuente"] = (
        "01_Reglamento_Circulacion_Carga.txt"
    )

    zonas["normativa_ficticia"] = True

    zonas["modelo_experimental"] = True

    zonas["limites_oficiales"] = False

    zonas["clasificacion_definitiva"] = False

    validacion = validar_zonas(
        zonas,
        mercados
    )

    if not validacion["valido"]:

        raise ValueError(
            json.dumps(
                validacion,
                ensure_ascii=False
            )
        )

    return zonas, validacion


# ==========================================
# GUARDAR ARCHIVO GEOJSON
# ==========================================

def guardar_zonas_geograficas(zonas):

    ARCHIVO_ZONAS.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    zonas_geograficas = zonas.to_crs(
        CRS_GEOGRAFICO
    )

    archivo_temporal = (
        ARCHIVO_ZONAS.with_name(
            "zonas_geograficas.tmp.geojson"
        )
    )

    zonas_geograficas.to_file(
        archivo_temporal,
        driver="GeoJSON",
        index=False
    )

    comprobacion = gpd.read_file(
        archivo_temporal
    )

    if len(comprobacion) != len(zonas):

        raise ValueError(
            "El archivo guardado no contiene "
            "todas las zonas."
        )

    if comprobacion.crs != zonas_geograficas.crs:

        raise ValueError(
            "El CRS guardado no es correcto."
        )

    if not comprobacion.geometry.is_valid.all():

        raise ValueError(
            "El archivo contiene geometrías "
            "invalidas."
        )

    if set(comprobacion["zona"]) != {"A", "B", "C"}:

        raise ValueError(
            "El archivo no contiene las zonas "
            "esperadas."
        )

    archivo_temporal.replace(
        ARCHIVO_ZONAS
    )

    return ARCHIVO_ZONAS


# ==========================================
# CARGAR ZONAS GEOGRAFICAS
# ==========================================

def cargar_zonas_geograficas(
    crs_metrico=False
):

    if not ARCHIVO_ZONAS.exists():

        raise FileNotFoundError(
            "Primero debe generar el archivo "
            "zonas_geograficas.geojson."
        )

    zonas = gpd.read_file(
        ARCHIVO_ZONAS
    )

    if zonas.crs is None:

        raise ValueError(
            "El archivo no tiene CRS."
        )

    if len(zonas) != 3:

        raise ValueError(
            "Cantidad de zonas incorrecta."
        )

    if set(zonas["zona"]) != {"A", "B", "C"}:

        raise ValueError(
            "Zonas geograficas incorrectas."
        )

    if not zonas.geometry.is_valid.all():

        raise ValueError(
            "Existen geometrías invalidas."
        )

    if zonas.geometry.is_empty.any():

        raise ValueError(
            "Existen geometrías vacias."
        )

    if crs_metrico:

        return zonas.to_crs(
            CRS_METRICO
        )

    return zonas.to_crs(
        CRS_GEOGRAFICO
    )


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print(
        "===== GENERADOR DE ZONAS "
        "GEOGRAFICAS LOGIANDES ====="
    )

    print(
        "\nRadio experimental:",
        RADIO_INFLUENCIA_M,
        "metros"
    )

    zonas, validacion = (
        generar_zonas_geograficas()
    )

    print("\n===== ZONAS GENERADAS =====")

    for _, zona in zonas.iterrows():

        print(
            f"\nZona {zona['zona']}: "
            f"{zona['nombre']}"
        )

        print(
            "Mercados:",
            zona["cantidad_mercados"]
        )

        print(
            f"Superficie: "
            f"{zona['superficie_km2']:.6f} km2"
        )

        print(
            "Tipo geometria:",
            zona.geometry.geom_type
        )

    print("\n===== VALIDACION =====")

    print(json.dumps(
        validacion,
        indent=4,
        ensure_ascii=False
    ))

    archivo = guardar_zonas_geograficas(
        zonas
    )

    comprobacion = (
        cargar_zonas_geograficas(
            crs_metrico=True
        )
    )

    mercados = (
        construir_geodataframe_mercados()
        .to_crs(CRS_METRICO)
    )

    validacion_guardada = validar_zonas(
        comprobacion,
        mercados
    )

    if not validacion_guardada["valido"]:

        raise ValueError(
            "La validacion del archivo "
            "guardado no fue satisfactoria."
        )

    print("\n===== ARCHIVO GENERADO =====")

    print("Ubicacion:", archivo)

    print(
        "Tamano:",
        archivo.stat().st_size,
        "bytes"
    )

    print(
        "Validacion posterior al guardado:",
        validacion_guardada["valido"]
    )

    print("\n===== LIMITACIONES =====")

    print("Normativa ficticia: True")

    print("Modelo experimental: True")

    print("Limites oficiales: False")

    print("Clasificacion definitiva: False")

    print(
        "\n===== GENERACION COMPLETADA ====="
    )


if __name__ == "__main__":

    main()
 