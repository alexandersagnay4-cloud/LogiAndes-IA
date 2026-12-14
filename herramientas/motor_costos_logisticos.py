
from math import isfinite
from datetime import datetime

# Politica logistica ficticia de LogiAndes
COSTO_KILOMETRO = 0.85
COSTO_HORA = 6.50
COSTO_FIJO_VIAJE = 12.00

MAX_CADENA_FRIO_MINUTOS = 240
MAX_JORNADA_MINUTOS = 480
PESO_CAJA_KG = 12


def validar_numero(valor, nombre):

    if isinstance(valor, bool):
        raise ValueError(f"{nombre} no valido.")

    valor = float(valor)

    if not isfinite(valor) or valor < 0:
        raise ValueError(
            f"{nombre} debe ser un numero no negativo."
        )

    return valor


def calcular_costos(
    distancia_km,
    duracion_minutos,
    cantidad_viajes=1
):

    distancia_km = validar_numero(
        distancia_km, "Distancia"
    )

    duracion_minutos = validar_numero(
        duracion_minutos, "Duracion"
    )

    if (
        type(cantidad_viajes) is not int
        or cantidad_viajes <= 0
    ):
        raise ValueError(
            "La cantidad de viajes debe ser un entero positivo."
        )

    duracion_horas = duracion_minutos / 60

    costo_distancia = distancia_km * COSTO_KILOMETRO

    costo_tiempo = duracion_horas * COSTO_HORA

    costo_fijo = cantidad_viajes * COSTO_FIJO_VIAJE

    costo_total = (
        costo_distancia
        + costo_tiempo
        + costo_fijo
    )

    return {
        "distancia_km": distancia_km,
        "duracion_minutos": duracion_minutos,
        "duracion_horas": duracion_horas,
        "cantidad_viajes": cantidad_viajes,
        "costo_distancia_usd": round(costo_distancia, 2),
        "costo_tiempo_usd": round(costo_tiempo, 2),
        "costo_fijo_usd": round(costo_fijo, 2),
        "costo_total_usd": round(costo_total, 2),
        "moneda": "USD"
    }


def validar_cadena_frio(
    momento_salida,
    momento_ultima_entrega
):

    if not isinstance(momento_salida, datetime):
        raise TypeError("Salida debe ser datetime.")

    if not isinstance(momento_ultima_entrega, datetime):
        raise TypeError("Entrega debe ser datetime.")

    duracion = (
        momento_ultima_entrega - momento_salida
    ).total_seconds() / 60

    if duracion < 0:
        raise ValueError(
            "La entrega no puede ser anterior a la salida."
        )

    permitido = duracion <= MAX_CADENA_FRIO_MINUTOS

    return {
        "permitido": permitido,
        "duracion_minutos": duracion,
        "limite_minutos": MAX_CADENA_FRIO_MINUTOS,
        "margen_minutos": (
            MAX_CADENA_FRIO_MINUTOS - duracion
        ),
        "temperatura_real_verificada": False,
        "motivos": [] if permitido else [
            "Se supera el limite temporal de cadena de frio."
        ]
    }


def validar_jornada(
    duracion_viaje_minutos,
    jornada_acumulada_minutos=0
):

    duracion_viaje_minutos = validar_numero(
        duracion_viaje_minutos, "Duracion del viaje"
    )

    jornada_acumulada_minutos = validar_numero(
        jornada_acumulada_minutos, "Jornada acumulada"
    )

    total = (
        duracion_viaje_minutos
        + jornada_acumulada_minutos
    )

    permitido = total <= MAX_JORNADA_MINUTOS

    return {
        "permitido": permitido,
        "jornada_previa_minutos": jornada_acumulada_minutos,
        "duracion_viaje_minutos": duracion_viaje_minutos,
        "jornada_total_minutos": total,
        "limite_minutos": MAX_JORNADA_MINUTOS,
        "margen_minutos": MAX_JORNADA_MINUTOS - total,
        "motivos": [] if permitido else [
            "Se supera la jornada laboral de ocho horas."
        ]
    }


def evaluar_viaje_logistico(
    distancia_total_km,
    momento_salida,
    momento_ultima_entrega,
    momento_retorno,
    cajas,
    jornada_acumulada_minutos=0
):

    if type(cajas) is not int or cajas <= 0:
        raise ValueError(
            "La cantidad de cajas debe ser un entero positivo."
        )

    if not all(
        isinstance(momento, datetime)
        for momento in (
            momento_salida,
            momento_ultima_entrega,
            momento_retorno
        )
    ):
        raise TypeError("Las fechas deben ser datetime.")

    if not (
        momento_salida
        <= momento_ultima_entrega
        <= momento_retorno
    ):
        raise ValueError(
            "La secuencia temporal del viaje no es valida."
        )

    duracion_total = (
        momento_retorno - momento_salida
    ).total_seconds() / 60

    costos = calcular_costos(
        distancia_total_km,
        duracion_total
    )

    cadena_frio = validar_cadena_frio(
        momento_salida,
        momento_ultima_entrega
    )

    jornada = validar_jornada(
        duracion_total,
        jornada_acumulada_minutos
    )

    motivos = (
        cadena_frio["motivos"]
        + jornada["motivos"]
    )

    return {
        "estado": (
            "CONDICIONES_TEMPORALES_VALIDAS"
            if not motivos
            else "NO_FACTIBLE"
        ),
        "permitido": not motivos,
        "cajas": cajas,
        "peso_total_kg": cajas * PESO_CAJA_KG,
        "hora_salida": momento_salida.isoformat(),
        "hora_ultima_entrega": (
            momento_ultima_entrega.isoformat()
        ),
        "hora_retorno": momento_retorno.isoformat(),
        "distancia_total_km": distancia_total_km,
        "duracion_total_minutos": duracion_total,
        "costos": costos,
        "cadena_frio": cadena_frio,
        "jornada": jornada,
        "motivos": motivos,
        "normativa_ficticia": True,
        "capacidad_vehicular_verificada": False,
        "recorrido_vial_verificado": False,
        "cumplimiento_integral_verificado": False
    }


if __name__ == "__main__":

    import json

    resultado = evaluar_viaje_logistico(
        distancia_total_km=float(
            input("Distancia total en km: ")
        ),
        momento_salida=datetime.fromisoformat(
            input("Salida (AAAA-MM-DD HH:MM): ")
        ),
        momento_ultima_entrega=datetime.fromisoformat(
            input("Ultima entrega (AAAA-MM-DD HH:MM): ")
        ),
        momento_retorno=datetime.fromisoformat(
            input("Retorno (AAAA-MM-DD HH:MM): ")
        ),
        cajas=int(
            input("Cantidad de cajas: ")
        ),
        jornada_acumulada_minutos=float(
            input("Jornada previa en minutos: ")
        )
    )

    print(json.dumps(
        resultado,
        indent=4,
        ensure_ascii=False
    ))
 