
import ast
import json
import unicodedata

from pathlib import Path
from collections import Counter
from functools import lru_cache

import geopandas as gpd
import osmnx as ox

from herramientas.gestor_grafo import (
    cargar_grafo
)

from herramientas.generador_zonas_geograficas import (
    cargar_zonas_geograficas
)


BASE_DIR = Path(__file__).resolve().parent.parent

ARCHIVO_CONFIGURACION = (
    BASE_DIR
    / "configuracion"
    / "zonas_logisticas.json"
)

CRS_METRICO = "EPSG:32717"

TOLERANCIA = 0.000001


# ==========================================
# CARGAR CONFIGURACION
# ==========================================

@lru_cache(maxsize=1)
def cargar_configuracion():

    with open(
        ARCHIVO_CONFIGURACION,
        "r",
        encoding="utf-8-sig"
    ) as archivo:

        return json.load(archivo)


# ==========================================
# NORMALIZAR NOMBRES
# ==========================================

def normalizar_texto(valor):

    texto = str(valor).lower().strip()

    texto = unicodedata.normalize(
        "NFKD",
        texto
    )

    texto = "".join(
        caracter
        for caracter in texto
        if not unicodedata.combining(caracter)
    )

    return " ".join(texto.split())


def obtener_nombres(valor):

    if valor is None:

        return []

    if isinstance(valor, (list, tuple, set)):

        valores = list(valor)

    elif isinstance(valor, str):

        valores = [valor]

        if valor.strip().startswith("["):

            try:

                interpretado = ast.literal_eval(
                    valor
                )

                if isinstance(
                    interpretado,
                    (list, tuple)
                ):

                    valores = list(interpretado)

            except (ValueError, SyntaxError):

                pass

    else:

        return []

    return sorted({
        normalizar_texto(elemento)
        for elemento in valores
        if isinstance(elemento, str)
        and elemento.strip()
    })


# ==========================================
# CLASIFICACION POR NOMBRE
# ==========================================

def clasificar_por_nombre(nombre):

    configuracion = cargar_configuracion()

    nombres = obtener_nombres(nombre)

    avenidas_b = {
        normalizar_texto(elemento)
        for elemento in configuracion[
            "avenidas_zona_b"
        ]
    }

    vias_rapidas = {
        normalizar_texto(elemento)
        for elemento in configuracion[
            "vias_rapidas"
        ]["nombres_referencia"]
    }

    # Variante observada en el grafo OSM.

    vias_rapidas.add(
        "avenida pedro vicente maldonado"
    )

    coincidencias_b = sorted(
        set(nombres) & avenidas_b
    )

    coincidencias_rapidas = sorted(
        set(nombres) & vias_rapidas
    )

    if coincidencias_rapidas:

        if set(nombres).issubset(vias_rapidas):

            categoria = "VIA_RAPIDA"

        else:

            categoria = "VIA_RAPIDA_PARCIAL"

    else:

        categoria = "SIN_IDENTIFICACION_RAPIDA"

    return {
        "nombres_normalizados": nombres,
        "zona_por_nombre": (
            "B" if coincidencias_b else None
        ),
        "coincidencias_zona_b": coincidencias_b,
        "coincidencias_vias_rapidas": (
            coincidencias_rapidas
        ),
        "categoria_velocidad": categoria,
        "nombre_mixto": (
            bool(coincidencias_b)
            and not set(nombres).issubset(
                avenidas_b
            )
        )
    }


# ==========================================
# PREPARAR GEOMETRIAS
# ==========================================

@lru_cache(maxsize=1)
def preparar_geometrias():

    grafo = cargar_grafo()

    aristas = ox.graph_to_gdfs(
        grafo,
        nodes=False,
        edges=True,
        fill_edge_geometry=True
    )

    aristas = aristas[
        ["geometry"]
    ].to_crs(CRS_METRICO)

    zonas = cargar_zonas_geograficas(
        crs_metrico=True
    )

    if aristas.crs != zonas.crs:

        raise ValueError(
            "Los CRS no coinciden."
        )

    if aristas.geometry.isna().any():

        raise ValueError(
            "Existen aristas sin geometria."
        )

    return aristas, zonas


# ==========================================
# ANALISIS ESPACIAL
# ==========================================

def analizar_geometria(geometria, zonas):

    if (
        geometria is None
        or geometria.is_empty
        or not geometria.is_valid
        or geometria.length <= 0
    ):

        return {
            "estado_espacial": "GEOMETRIA_INVALIDA",
            "zonas_intersectadas": [],
            "porcentajes_por_zona": {},
            "porcentaje_sin_cobertura": None
        }

    longitud_total = geometria.length

    porcentajes = {}

    zonas_intersectadas = []

    for _, zona in zonas.iterrows():

        poligono = zona.geometry

        if not geometria.intersects(poligono):

            continue

        interseccion = geometria.intersection(
            poligono
        )

        longitud_interseccion = (
            interseccion.length
        )

        # Una coincidencia puntual no equivale
        # a una longitud recorrida dentro de zona.

        if longitud_interseccion <= 0:

            continue

        identificador = zona["zona"]

        porcentaje = (
            longitud_interseccion
            / longitud_total
            * 100
        )

        porcentajes[identificador] = min(
            100.0,
            porcentaje
        )

        zonas_intersectadas.append(
            identificador
        )

    cobertura = min(
        100.0,
        sum(porcentajes.values())
    )

    sin_cobertura = max(
        0.0,
        100.0 - cobertura
    )

    if not zonas_intersectadas:

        estado = "SIN_COBERTURA"

    elif len(zonas_intersectadas) > 1:

        estado = "MULTIZONA"

    elif sin_cobertura > TOLERANCIA:

        estado = "COBERTURA_PARCIAL"

    else:

        estado = "COBERTURA_COMPLETA"

    return {
        "estado_espacial": estado,
        "zonas_intersectadas": sorted(
            zonas_intersectadas
        ),
        "porcentajes_por_zona": {
            zona: round(porcentaje, 6)
            for zona, porcentaje
            in porcentajes.items()
        },
        "porcentaje_sin_cobertura": round(
            sin_cobertura,
            6
        )
    }


def resolver_zona_operativa(normativa, espacial):

    zona_nombre = normativa["zona_por_nombre"]

    zonas_espaciales = espacial["zonas_intersectadas"]

    estado_espacial = espacial["estado_espacial"]

    zona_operativa = None

    fuente_operativa = "SIN_INFORMACION"

    zonas_normativas = []

    zonas_experimentales = sorted(
        set(zonas_espaciales)
    )

    advertencias = []

    # Prioridad 1: evidencia normativa explicita.

    if zona_nombre:

        zonas_normativas.append(zona_nombre)

        zona_operativa = zona_nombre

        fuente_operativa = "NOMBRE_NORMATIVO"

        if normativa["nombre_mixto"]:

            fuente_operativa = (
                "NOMBRE_NORMATIVO_PREVENTIVO"
            )

            advertencias.append(
                "Zona operativa asignada preventivamente "
                "por coincidencia parcial de nombres."
            )

        if any(
            zona != zona_nombre
            for zona in zonas_espaciales
        ):

            advertencias.append(
                "Se conserva la prioridad normativa "
                "frente al conflicto experimental."
            )

    # Prioridad 2: cobertura espacial completa.

    elif estado_espacial == "COBERTURA_COMPLETA":

        zona_operativa = zonas_espaciales[0]

        fuente_operativa = "AREA_EXPERIMENTAL"

        advertencias.append(
            "Zona operativa experimental, "
            "no confirmada normativamente."
        )

    # Las coberturas parciales no se convierten
    # automaticamente en zonas completas.

    elif estado_espacial in (
        "COBERTURA_PARCIAL",
        "MULTIZONA"
    ):

        advertencias.append(
            "La cobertura espacial requiere "
            "evaluacion preventiva."
        )

    else:

        advertencias.append(
            "No existe evidencia suficiente "
            "para asignar una zona operativa."
        )

    zonas_evaluacion = sorted(
        set(zonas_normativas)
        | set(zonas_experimentales)
    )

    return {
        "zona_operativa": zona_operativa,
        "fuente_operativa": fuente_operativa,
        "zonas_normativas": zonas_normativas,
        "zonas_experimentales": zonas_experimentales,
        "zonas_evaluacion_preventiva": zonas_evaluacion,
        "advertencias_operativas": advertencias,
        "zona_confirmada_por_nombre": (
            bool(zona_nombre)
            and not normativa["nombre_mixto"]
        ),
        "zona_geografica_verificada": False
    }
 
# ==========================================
# COMBINAR CRITERIOS
# ==========================================

def combinar_clasificaciones(
    normativa,
    espacial
):

    zona_nombre = normativa[
        "zona_por_nombre"
    ]

    zonas_espaciales = espacial[
        "zonas_intersectadas"
    ]

    estado_espacial = espacial[
        "estado_espacial"
    ]

    advertencias = []

    zona_logistica = "SIN_CLASIFICAR"

    fuente = "SIN_INFORMACION_SUFICIENTE"

    if zona_nombre:

        if any(
            zona != zona_nombre
            for zona in zonas_espaciales
        ):

            zona_logistica = "CONFLICTO"

            fuente = "NOMBRE_Y_AREA_EXPERIMENTAL"

            advertencias.append(
                "El nombre normativo no coincide "
                "con todas las areas experimentales."
            )

        elif normativa["nombre_mixto"]:

            zona_logistica = "COBERTURA_PARCIAL"

            fuente = "NOMBRE_NORMATIVO_MIXTO"

            advertencias.append(
                "La arista contiene varios nombres "
                "y solo algunos corresponden "
                "a la zona B."
            )

        else:

            zona_logistica = zona_nombre

            fuente = "NOMBRE_NORMATIVO"

    elif estado_espacial == "COBERTURA_COMPLETA":

        zona_logistica = zonas_espaciales[0]

        fuente = "AREA_EXPERIMENTAL"

    elif estado_espacial == "COBERTURA_PARCIAL":

        zona_logistica = "COBERTURA_PARCIAL"

        fuente = "AREA_EXPERIMENTAL"

    elif estado_espacial == "MULTIZONA":

        zona_logistica = "MULTIZONA"

        fuente = "AREA_EXPERIMENTAL"

    if estado_espacial == "GEOMETRIA_INVALIDA":

        advertencias.append(
            "No se pudo evaluar la geometria."
        )

    if zona_logistica == "SIN_CLASIFICAR":

        advertencias.append(
            "Zona logistica no determinada."
        )

    
    resultado = {
        "zona_logistica": zona_logistica,
        "fuente_clasificacion": fuente,
        "categoria_velocidad": normativa[
            "categoria_velocidad"
        ],
        "zona_por_nombre": zona_nombre,
        "estado_espacial": estado_espacial,
        "zonas_intersectadas": zonas_espaciales,
        "porcentajes_por_zona": espacial[
            "porcentajes_por_zona"
        ],
        "porcentaje_sin_cobertura": espacial[
            "porcentaje_sin_cobertura"
        ],
        "advertencias": advertencias,
        "modelo_experimental": True,
        "normativa_ficticia": True,
        "limites_oficiales": False,
        "clasificacion_definitiva": False
    }

    resolucion = resolver_zona_operativa(
        normativa,
        espacial
    )

    resultado.update(resolucion)

    return resultado
  

# ==========================================
# CLASIFICAR UNA ARISTA
# ==========================================

def clasificar_arista(u, v, clave):

    grafo = cargar_grafo()

    datos = grafo.get_edge_data(
        u,
        v,
        clave
    )

    if datos is None:

        raise ValueError(
            f"Arista no encontrada: "
            f"({u}, {v}, {clave})"
        )

    aristas, zonas = preparar_geometrias()

    geometria = aristas.loc[
        (u, v, clave),
        "geometry"
    ]

    normativa = clasificar_por_nombre(
        datos.get("name")
    )

    espacial = analizar_geometria(
        geometria,
        zonas
    )

    resultado = combinar_clasificaciones(
        normativa,
        espacial
    )

    resultado.update({
        "origen": int(u),
        "destino": int(v),
        "clave": int(clave),
        "nombre": datos.get("name"),
        "longitud_m": float(datos["length"]),
        "geometria_reconstruida": (
            datos.get("geometry") is None
        )
    })

    return resultado


# ==========================================
# CLASIFICAR UNA RUTA
# ==========================================

def clasificar_ruta(resultado_ruta):

    resultados = []

    for arista in resultado_ruta[
        "ruta_aristas"
    ]:

        resultado = clasificar_arista(
            arista["origen"],
            arista["destino"],
            arista["clave"]
        )

        resultados.append(resultado)

    distribucion_zonas = Counter(
        elemento["zona_logistica"]
        for elemento in resultados
    )

    distribucion_fuentes = Counter(
        elemento["fuente_clasificacion"]
        for elemento in resultados
    )

    distribucion_velocidad = Counter(
        elemento["categoria_velocidad"]
        for elemento in resultados
    )

    distancia_por_clasificacion = {}

    for elemento in resultados:

        zona = elemento["zona_logistica"]

        distancia_por_clasificacion[zona] = (
            distancia_por_clasificacion.get(
                zona,
                0.0
            )
            + elemento["longitud_m"]
        )

    distribucion_operativa = Counter(
        elemento["zona_operativa"]
        if elemento["zona_operativa"] is not None
        else "SIN_ASIGNAR"
        for elemento in resultados
    )

    distribucion_fuentes_operativas = Counter(
        elemento["fuente_operativa"]
        for elemento in resultados
    )

    distancia_operativa = {}

    for elemento in resultados:

        zona = (
            elemento["zona_operativa"]
            or "SIN_ASIGNAR"
        )

        distancia_operativa[zona] = (
            distancia_operativa.get(zona, 0.0)
            + elemento["longitud_m"]
        )
      
    total = len(resultados)

    determinadas = sum(
        distribucion_zonas[zona]
        for zona in ("A", "B", "C")
    )

    porcentaje = (
        determinadas / total * 100
        if total > 0
        else 0.0
    )

    return {
        "total_aristas": total,
        "aristas_con_zona_asignada": determinadas,
        "porcentaje_zona_asignada": round(
            porcentaje,
            4
        ),
        "distribucion_zonas": dict(
            distribucion_zonas
        ),
        "distribucion_fuentes": dict(
            distribucion_fuentes
        ),
        "distribucion_velocidad": dict(
            distribucion_velocidad
        ),
        "distancia_por_clasificacion_m": (
            distancia_por_clasificacion
        ),

        "distribucion_operativa": dict(
            distribucion_operativa
        ),
        "distribucion_fuentes_operativas": dict(
            distribucion_fuentes_operativas
        ),
        "distancia_operativa_m": distancia_operativa,
        "aristas_con_zona_operativa": sum(
            distribucion_operativa[zona]
            for zona in ("A", "B", "C")
        ),
  
        "detalle_aristas": resultados,
        "modelo_experimental": True,
        "clasificacion_definitiva": False
    }


# ==========================================
# MOSTRAR RESULTADOS
# ==========================================

def mostrar_clasificacion(resultado):

    resumen = {
        clave: valor
        for clave, valor in resultado.items()
        if clave != "detalle_aristas"
    }

    print("\n===== RESUMEN =====")

    print(json.dumps(
        resumen,
        indent=4,
        ensure_ascii=False
    ))

    print("\n===== PRIMERAS 10 ARISTAS =====")

    for arista in resultado[
        "detalle_aristas"
    ][:10]:

        print(json.dumps(
            arista,
            indent=4,
            ensure_ascii=False
        ))


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    from datetime import datetime

    from herramientas.calculador_rutas_restringidas import (
        calcular_ruta_restringida
    )

    while True:

        print(
            "\n===== CLASIFICADOR HIBRIDO "
            "DE VIAS LOGIANDES ====="
        )

        print("1. Clasificar una ruta")
        print("2. Clasificar una arista")
        print("3. Salir")

        opcion = input(
            "Seleccione una opcion: "
        ).strip()

        try:

            if opcion == "1":

                origen = input(
                    "ID mercado origen: "
                ).strip().upper()

                destino = input(
                    "ID mercado destino: "
                ).strip().upper()

                camion = input(
                    "ID camion: "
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

                ruta = calcular_ruta_restringida(
                    origen,
                    destino,
                    camion,
                    momento
                )

                resultado = clasificar_ruta(
                    ruta
                )

                mostrar_clasificacion(
                    resultado
                )

            elif opcion == "2":

                u = int(input(
                    "Nodo origen: "
                ))

                v = int(input(
                    "Nodo destino: "
                ))

                clave = int(input(
                    "Clave de arista: "
                ))

                resultado = clasificar_arista(
                    u,
                    v,
                    clave
                )

                print(json.dumps(
                    resultado,
                    indent=4,
                    ensure_ascii=False
                ))

            elif opcion == "3":

                print("Programa finalizado.")

                break

            else:

                print("Opcion no valida.")

        except (
            ValueError,
            TypeError,
            KeyError,
            FileNotFoundError
        ) as error:

            print(f"\nError: {error}")


if __name__ == "__main__":

    main()
       