
import ast
import json
import math
import re
import unicodedata

from pathlib import Path
from datetime import datetime, timedelta, time
from collections import Counter
from herramientas.clasificador_vias import (
    clasificar_arista as clasificar_arista_hibrida
) 
from herramientas.clasificador_zonas import (
    obtener_velocidad_zona
)

from herramientas.calculador_rutas_restringidas import (
    calcular_ruta_restringida
)


BASE_DIR = Path(__file__).resolve().parent.parent

ARCHIVO_ZONAS = (
    BASE_DIR / "configuracion" / "zonas_logisticas.json"
)

ARCHIVO_RESTRICCIONES = (
    BASE_DIR / "configuracion" / "restricciones_logisticas.json"
)


# ==========================================
# CARGAR CONFIGURACIONES
# ==========================================

def cargar_configuracion():

    with open(
        ARCHIVO_ZONAS,
        "r",
        encoding="utf-8-sig"
    ) as archivo:

        zonas = json.load(archivo)

    with open(
        ARCHIVO_RESTRICCIONES,
        "r",
        encoding="utf-8-sig"
    ) as archivo:

        restricciones = json.load(archivo)

    return zonas, restricciones


# ==========================================
# NORMALIZAR TEXTO
# ==========================================

def normalizar_texto(valor):

    texto = str(valor).strip().lower()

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


# ==========================================
# NORMALIZAR VALORES SIMPLES Y LISTAS
# ==========================================

def obtener_valores(valor):

    if valor is None:

        return []

    if isinstance(valor, (list, tuple, set)):

        return list(valor)

    if isinstance(valor, str):

        texto = valor.strip()

        if texto.startswith("["):

            try:

                convertido = ast.literal_eval(texto)

                if isinstance(convertido, (list, tuple)):

                    return list(convertido)

            except (ValueError, SyntaxError):

                pass

    return [valor]


# ==========================================
# IDENTIFICAR HORA PICO
# ==========================================

def es_hora_pico(momento, restricciones):

    # Hipotesis provisional:
    # reutilizar las franjas de pico y placa
    # como referencia de congestion.

    horarios = restricciones["pico_y_placa"]["horarios"]

    hora_actual = momento.time()

    for inicio, fin in horarios:

        hora_inicio = time.fromisoformat(inicio)

        hora_fin = time.fromisoformat(fin)

        if hora_inicio <= hora_actual < hora_fin:

            return True

    return False


# ==========================================
# CLASIFICAR ARISTA
# ==========================================

def clasificar_arista(arista, configuracion):

    nombres = {
        normalizar_texto(nombre)
        for nombre in obtener_valores(
            arista.get("nombre")
        )
    }

    vias_rapidas = {
        normalizar_texto(nombre)
        for nombre in configuracion[
            "vias_rapidas"
        ]["nombres_referencia"]
    }

    # Equivalencias explicitas encontradas
    # durante el diagnostico del grafo.

    vias_rapidas.update({
        "avenida pedro vicente maldonado"
    })

    avenidas_zona_b = {
        normalizar_texto(nombre)
        for nombre in configuracion["avenidas_zona_b"]
    }

    # Una arista simplificada puede contener
    # varios nombres de calles.

    if nombres & avenidas_zona_b:

        return {
            "clasificacion": "B",
            "criterio": "Coincidencia con avenida zona B",
            "zona_geografica_verificada": False
        }

    if nombres and nombres.issubset(vias_rapidas):

        return {
            "clasificacion": "VIA_RAPIDA",
            "criterio": "Coincidencia con nombre de referencia",
            "zona_geografica_verificada": False
        }

    return {
        "clasificacion": "SIN_CLASIFICAR",
        "criterio": "Velocidad conservadora provisional",
        "zona_geografica_verificada": False
    }


# ==========================================
# INTERPRETAR VELOCIDAD MAXIMA
# ==========================================

def interpretar_maxspeed(valor):

    velocidades = []

    for elemento in obtener_valores(valor):

        texto = str(elemento).strip().lower()

        for parte in texto.split(";"):

            coincidencia = re.fullmatch(
                r"(\d+(?:\.\d+)?)\s*(km/h|kmh|kph|mph)?",
                parte.strip()
            )

            if not coincidencia:

                continue

            velocidad = float(
                coincidencia.group(1)
            )

            unidad = coincidencia.group(2)

            if unidad == "mph":

                velocidad *= 1.609344

            if math.isfinite(velocidad) and velocidad > 0:

                velocidades.append(velocidad)

    if velocidades:

        return min(velocidades)

    return None


# ==========================================
# OBTENER VELOCIDAD DE CIRCULACION
# ==========================================

def preparar_arista_hibrida(arista):

    resultado = dict(arista)

    clasificacion = clasificar_arista_hibrida(
        arista["origen"],
        arista["destino"],
        arista["clave"]
    )

    resultado["informacion_geografica"] = clasificacion

    return resultado


def obtener_velocidad_hibrida(
    informacion,
    configuracion,
    hora_pico
):

    zona_operativa = informacion["zona_operativa"]

    fuente = informacion["fuente_operativa"]

    zonas_preventivas = set(
        informacion["zonas_evaluacion_preventiva"]
    )

    categoria = informacion["categoria_velocidad"]

    velocidad_conservadora = min(
        float(datos["velocidad_kmh"])
        for datos in configuracion["zonas"].values()
    )

    velocidades = []

    # Velocidad de la zona operativa.

    if zona_operativa in ("A", "B", "C"):

        velocidades.append(
            obtener_velocidad_zona(
                zona_operativa,
                hora_pico
            )
        )

    # Una via rapida no elimina las restricciones
    # asociadas a una zona logistica.

    if categoria == "VIA_RAPIDA":

        velocidad_rapida = float(
            configuracion["vias_rapidas"][
                "velocidad_kmh"
            ]
        )

        if not zonas_preventivas.intersection(
            {"A", "B"}
        ):

            velocidades = [velocidad_rapida]

        else:

            velocidades.append(velocidad_rapida)

    # Aplicar velocidades conservadoras en las
    # zonas restrictivas detectadas.

    for zona in zonas_preventivas:

        if zona in ("A", "B"):

            velocidades.append(
                obtener_velocidad_zona(
                    zona,
                    hora_pico
                )
            )

    # Si no existe una zona operativa ni una
    # via rapida identificada, conservar 12 km/h.

    if (
        zona_operativa is None
        and categoria != "VIA_RAPIDA"
    ):

        velocidades.append(
            velocidad_conservadora
        )

    # Una coincidencia parcial de nombres
    # no confirma toda la longitud de la arista.

    if fuente == "NOMBRE_NORMATIVO_PREVENTIVO":

        velocidades.append(
            velocidad_conservadora
        )

    if not velocidades:

        velocidades.append(
            velocidad_conservadora
        )

    return min(velocidades)
  






def obtener_velocidad_arista(
    arista,
    momento,
    configuracion,
    restricciones
):

    clasificacion = clasificar_arista(
        arista,
        configuracion
    )

    categoria = clasificacion["clasificacion"]

    hora_pico = es_hora_pico(
        momento,
        restricciones
    )

    informacion = arista.get(
        "informacion_geografica"
    )

    # NUEVO MODELO HIBRIDO

    if informacion is not None:

        velocidad_planificada = (
            obtener_velocidad_hibrida(
                informacion,
                configuracion,
                hora_pico
            )
        )

        modelo_velocidad = "HIBRIDO"

    # MODELO ANTERIOR

    elif categoria == "VIA_RAPIDA":

        velocidad_planificada = float(
            configuracion["vias_rapidas"][
                "velocidad_kmh"
            ]
        )

        modelo_velocidad = "ORIGINAL"

    elif categoria == "B":

        velocidad_planificada = (
            obtener_velocidad_zona(
                "B",
                hora_pico
            )
        )

        modelo_velocidad = "ORIGINAL"

    else:

        velocidad_planificada = min(
            float(datos["velocidad_kmh"])
            for datos in configuracion[
                "zonas"
            ].values()
        )

        modelo_velocidad = "ORIGINAL"

    # Limite de velocidad registrado en OSM.

    velocidad_maxima = interpretar_maxspeed(
        arista.get("maxspeed")
    )

    velocidad_aplicada = velocidad_planificada

    if velocidad_maxima is not None:

        velocidad_aplicada = min(
            velocidad_planificada,
            velocidad_maxima
        )

    if (
        not math.isfinite(velocidad_aplicada)
        or velocidad_aplicada <= 0
    ):

        raise ValueError(
            "Velocidad de circulacion no valida."
        )

    return {
        **clasificacion,
        "hora_pico": hora_pico,
        "modelo_velocidad": modelo_velocidad,
        "velocidad_planificada_kmh": (
            velocidad_planificada
        ),
        "velocidad_maxima_osm_kmh": (
            velocidad_maxima
        ),
        "velocidad_aplicada_kmh": (
            velocidad_aplicada
        ),
        "informacion_geografica": informacion
    }
  
# ==========================================
# CALCULAR TIEMPO DE UNA ARISTA
# ==========================================

def calcular_tiempo_arista(
    longitud_m,
    velocidad_kmh
):

    longitud_m = float(longitud_m)

    velocidad_kmh = float(velocidad_kmh)

    if not math.isfinite(longitud_m) or longitud_m < 0:

        raise ValueError("Longitud no valida.")

    if not math.isfinite(velocidad_kmh) or velocidad_kmh <= 0:

        raise ValueError("Velocidad no valida.")

    return longitud_m * 3.6 / velocidad_kmh


# ==========================================
# SIGUIENTE CAMBIO DE HORARIO
# ==========================================

def siguiente_cambio_horario(
    momento,
    restricciones
):

    candidatos = []

    horarios = restricciones["pico_y_placa"]["horarios"]

    for desplazamiento in (0, 1):

        fecha = (
            momento + timedelta(days=desplazamiento)
        ).date()

        for intervalo in horarios:

            for hora in intervalo:

                cambio = datetime.combine(
                    fecha,
                    time.fromisoformat(hora)
                )

                if cambio > momento:

                    candidatos.append(cambio)

    return min(candidatos) if candidatos else None


# ==========================================
# ESTIMAR UNA ARISTA CON CAMBIOS DE HORARIO
# ==========================================

def estimar_arista(
    arista,
    momento,
    configuracion,
    restricciones
):

    longitud = float(arista["longitud_m"])

    if not math.isfinite(longitud) or longitud < 0:

        raise ValueError("Longitud de arista no valida.")

    distancia_restante = longitud

    momento_actual = momento

    segmentos = []

    while distancia_restante > 1e-9:

        datos = obtener_velocidad_arista(
            arista,
            momento_actual,
            configuracion,
            restricciones
        )

        velocidad = datos["velocidad_aplicada_kmh"]

        segundos = calcular_tiempo_arista(
            distancia_restante,
            velocidad
        )

        cambio = siguiente_cambio_horario(
            momento_actual,
            restricciones
        )

        distancia_segmento = distancia_restante

        if cambio is not None:

            segundos_disponibles = (
                cambio - momento_actual
            ).total_seconds()

            if segundos > segundos_disponibles:

                segundos = segundos_disponibles

                distancia_segmento = (
                    velocidad / 3.6
                ) * segundos

        fin_segmento = momento_actual + timedelta(
            seconds=segundos
        )

        segmentos.append({
            **datos,
            "inicio": momento_actual.isoformat(),
            "fin": fin_segmento.isoformat(),
            "distancia_m": distancia_segmento,
            "duracion_segundos": segundos
        })

        distancia_restante = max(
            0.0,
            distancia_restante - distancia_segmento
        )

        momento_actual = fin_segmento

    duracion = sum(
        segmento["duracion_segundos"]
        for segmento in segmentos
    )

    
    return {
        "origen": arista["origen"],
        "destino": arista["destino"],
        "clave": arista["clave"],
        "nombre": arista.get("nombre"),
        "longitud_m": longitud,
        "clasificacion": clasificar_arista(
            arista,
            configuracion
        )["clasificacion"],
        "inicio": momento.isoformat(),
        "fin": momento_actual.isoformat(),
        "duracion_segundos": duracion,
        "duracion_minutos": duracion / 60,
        "segmentos": segmentos,
        "informacion_geografica": arista.get(
            "informacion_geografica"
        ),
        "modelo_velocidad": (
            "HIBRIDO"
            if arista.get("informacion_geografica") is not None
            else "ORIGINAL"
        )
    }
      
         
# ==========================================
# ESTIMAR TIEMPO DE UNA RUTA COMPLETA
# ==========================================

def estimar_tiempo_ruta(
    resultado_ruta,
    momento_salida,
    usar_modelo_hibrido=False
):
    if not isinstance(momento_salida, datetime):

        raise TypeError(
            "La hora de salida debe ser datetime."
        )

    if momento_salida.tzinfo is not None:

        raise ValueError(
            "Utilice una fecha y hora local sin zona horaria."
        )

    referencia = resultado_ruta.get("momento_referencia")

    if (
        referencia is not None
        and referencia != momento_salida.isoformat()
    ):

        raise ValueError(
            "La salida no coincide con la hora "
            "de referencia del grafo filtrado."
        )

    configuracion, restricciones = cargar_configuracion()

    momento_actual = momento_salida

    detalle = []

    contador = Counter()

    distancia_clasificacion = Counter()

    tiempo_clasificacion = Counter()

  
    for arista in resultado_ruta["ruta_aristas"]:

        arista = dict(arista)

        arista.pop("informacion_geografica", None)

        if usar_modelo_hibrido:

            arista = preparar_arista_hibrida(arista)

        estimacion = estimar_arista(
            arista,
            momento_actual,
            configuracion,
            restricciones
        )

        categoria = estimacion["clasificacion"]

        contador[categoria] += 1

        distancia_clasificacion[categoria] += (
            estimacion["longitud_m"]
        )

        tiempo_clasificacion[categoria] += (
            estimacion["duracion_segundos"]
        )

        detalle.append(estimacion)

        momento_actual = datetime.fromisoformat(
            estimacion["fin"]
        )

    distancia_total = sum(
        arista["longitud_m"]
        for arista in detalle
    )

    segundos_totales = sum(
        arista["duracion_segundos"]
        for arista in detalle
    )

    if not math.isclose(
        distancia_total,
        resultado_ruta["distancia_m"],
        rel_tol=1e-9,
        abs_tol=1e-6
    ):

        raise ValueError(
            "La distancia estimada no coincide "
            "con la distancia de la ruta."
        )

    distribucion_operativa = Counter()

    distribucion_fuentes = Counter()

    distancia_operativa = Counter()

    for arista in detalle:

        informacion = arista.get(
            "informacion_geografica"
        )

        if informacion is None:

            continue

        zona = (
            informacion["zona_operativa"]
            or "SIN_ASIGNAR"
        )

        fuente = informacion["fuente_operativa"]

        distribucion_operativa[zona] += 1

        distribucion_fuentes[fuente] += 1

        distancia_operativa[zona] += (
            arista["longitud_m"]
        )

    aristas_clasificadas = sum(
        distribucion_operativa[zona]
        for zona in ("A", "B", "C")
    )

    porcentaje_clasificado = (
        aristas_clasificadas / len(detalle) * 100
        if detalle
        else 0.0
    )
 
    velocidad_promedio = (
        distancia_total * 3.6 / segundos_totales
        if segundos_totales > 0
        else 0.0
    )

    return {
        "id_origen": resultado_ruta.get("id_origen"),
        "nombre_origen": resultado_ruta.get("nombre_origen"),
        "id_destino": resultado_ruta.get("id_destino"),
        "nombre_destino": resultado_ruta.get("nombre_destino"),
        "camion": resultado_ruta.get("camion"),
        "hora_salida": momento_salida.isoformat(),
        "hora_llegada_estimada": momento_actual.isoformat(),
        "distancia_m": distancia_total,
        "distancia_km": distancia_total / 1000,
        "duracion_segundos": segundos_totales,
        "duracion_minutos": segundos_totales / 60,
        "duracion_horas": segundos_totales / 3600,
        "velocidad_promedio_kmh": velocidad_promedio,
        "cantidad_aristas": len(detalle),
        "aristas_por_clasificacion": dict(contador),
        "distancia_por_clasificacion_m": dict(
            distancia_clasificacion
        ),
        "tiempo_por_clasificacion_segundos": dict(
            tiempo_clasificacion
        ),

        "modelo_velocidad": (
            "HIBRIDO"
            if usar_modelo_hibrido
            else "ORIGINAL"
        ),

        "modelo_hibrido_activo": (
            usar_modelo_hibrido
        ),

        "distribucion_zonas_operativas": dict(
            distribucion_operativa
        ),

        "distribucion_fuentes_operativas": dict(
            distribucion_fuentes
        ),

        "distancia_por_zona_operativa_m": dict(
            distancia_operativa
        ),

        "aristas_con_zona_operativa": (
            aristas_clasificadas
        ),

        "porcentaje_zona_operativa": round(
            porcentaje_clasificado,
            4
        ),

        "clasificacion_geografica_definitiva": False,
      
        "detalle_aristas": detalle,
        "normativa_ficticia": True,
        "estimacion_provisional": True,
        "trafico_real_verificado": False,
        "zonas_geograficas_verificadas": False,
        "pendientes_verificadas": False,
        "restricciones_dinamicas_verificadas": False,
        "incluye_tiempo_descarga": False,
        "incluye_tiempo_espera": False
    }


# ==========================================
# ESTIMAR RECORRIDO ENTRE MERCADOS
# ==========================================


def estimar_tiempo_mercados(
    id_origen,
    id_destino,
    camion_id,
    momento_salida,
    usar_modelo_hibrido=False
):
    ruta = calcular_ruta_restringida(
        id_origen,
        id_destino,
        camion_id,
        momento_salida
    )

    return estimar_tiempo_ruta(
        ruta,
        momento_salida,
        usar_modelo_hibrido=usar_modelo_hibrido
    )



# ==========================================
# MOSTRAR RESULTADOS
# ==========================================

def mostrar_estimacion(resultado):

    print("\n===== ESTIMACION DE RECORRIDO =====")

    print("Origen:", resultado["nombre_origen"])

    print("Destino:", resultado["nombre_destino"])

    print("Camion:", resultado["camion"])

    print("Hora de salida:", resultado["hora_salida"])

    print(
        "Hora estimada de llegada:",
        resultado["hora_llegada_estimada"]
    )

    print(
        f"Distancia: {resultado['distancia_km']:.3f} km"
    )

    print(
        f"Duracion: {resultado['duracion_minutos']:.2f} minutos"
    )

    print(
        f"Velocidad promedio: "
        f"{resultado['velocidad_promedio_kmh']:.2f} km/h"
    )

    print("Aristas recorridas:", resultado["cantidad_aristas"])

    print("\n===== CLASIFICACION DE ARISTAS =====")

    print(json.dumps(
        resultado["aristas_por_clasificacion"],
        indent=4,
        ensure_ascii=False
    ))

    print("\n===== DISTANCIAS POR CLASIFICACION =====")

    for categoria, distancia in resultado[
        "distancia_por_clasificacion_m"
    ].items():

        print(f"{categoria}: {distancia:.2f} metros")

    print("\n===== TIEMPOS POR CLASIFICACION =====")

    for categoria, segundos in resultado[
        "tiempo_por_clasificacion_segundos"
    ].items():

        print(f"{categoria}: {segundos / 60:.2f} minutos")

    print("\n===== LIMITACIONES =====")

    print("Estimacion provisional: True")

    print("Trafico real verificado: False")

    print("Zonas geograficas verificadas: False")

    print("Pendientes verificadas: False")

    print("Restricciones dinamicas verificadas: False")

    print("Incluye tiempo de descarga: False")

    print("Incluye tiempo de espera: False")


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print("===== ESTIMADOR DE TIEMPOS LOGIANDES =====")

    while True:

        print("\n1. Estimar tiempo entre mercados")

        print("2. Salir")

        opcion = input(
            "\nSeleccione una opcion: "
        ).strip()

        if opcion == "2":

            print("Programa finalizado.")

            break

        if opcion != "1":

            print("Opcion no valida.")

            continue

        try:

            origen = input(
                "ID del mercado de origen: "
            ).strip().upper()

            destino = input(
                "ID del mercado de destino: "
            ).strip().upper()

            camion = input(
                "ID del camion: "
            ).strip().upper()

            fecha = input(
                "Fecha (AAAA-MM-DD): "
            ).strip()

            hora = input(
                "Hora de salida (HH:MM): "
            ).strip()

            salida = datetime.strptime(
                f"{fecha} {hora}",
                "%Y-%m-%d %H:%M"
            )

            resultado = estimar_tiempo_mercados(
                origen,
                destino,
                camion,
                salida
            )

            mostrar_estimacion(resultado)

        except (
            ValueError,
            TypeError,
            KeyError,
            FileNotFoundError
        ) as error:

            print(f"\nError: {error}")


