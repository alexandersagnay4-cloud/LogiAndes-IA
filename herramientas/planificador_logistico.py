import json
from datetime import datetime
from functools import lru_cache

from herramientas.matriz_distancias import obtener_distancia

from herramientas.clasificador_zonas import clasificar_mercado

from herramientas.restricciones_viales import (
    obtener_camion,
    evaluar_ingreso
)

from herramientas.estimador_tiempos import (
    estimar_tiempo_mercados
)

from herramientas.validador_recorridos import (
    buscar_recorrido_alternativo,
    validar_recorrido,
    validar_aristas_recorrido
)

from herramientas.motor_costos_logisticos import (
    evaluar_viaje_logistico
)


PLANTA = "MER-041"

FLOTA = ("LA-01", "LA-02", "LA-03")


@lru_cache(maxsize=4096)
def distancia_entre(origen, destino):
    return obtener_distancia(origen, destino)


def preparar_pedidos(pedidos, momento_salida=None):

    resultado = []

    for indice, pedido in enumerate(pedidos, 1):

        mercado = str(
            pedido["mercado"]
        ).strip().upper()

        cajas = pedido["cajas"]

        if mercado == PLANTA:
            raise ValueError(
                "El destino no puede ser la planta."
            )

        if type(cajas) is not int or cajas <= 0:
            raise ValueError(
                "Cantidad de cajas no valida."
            )

        urgente = pedido.get("urgente", False)

        if type(urgente) is not bool:
            raise ValueError(
                "Urgente debe ser True o False."
            )

        limite = pedido.get("hora_limite")
        if limite is not None:
            if not isinstance(limite, str):
                raise ValueError("Hora limite debe ser texto ISO local.")
            try:
                limite = datetime.fromisoformat(limite)
            except ValueError:
                raise ValueError("Hora limite: use AAAA-MM-DD HH:MM.")
            if limite.tzinfo is not None:
                raise ValueError("Hora limite debe ser local.")
            if momento_salida is not None and limite <= momento_salida:
                raise ValueError("Hora limite debe ser posterior a la salida.")
            limite = limite.isoformat()

        zona = clasificar_mercado(mercado)

        identificador = str(
            pedido.get("id", f"PED-{indice:03d}")
        )

        # Solo dividir pedidos superiores a 200 cajas.
        cantidades = []

        restante = cajas

        while restante > 200:
            cantidades.append(200)
            restante -= 200

        cantidades.append(restante)

        for parte, cantidad in enumerate(cantidades, 1):

            resultado.append({
                "id": f"{identificador}-{parte}",
                "pedido_original": identificador,
                "mercado": mercado,
                "cajas": cantidad,
                "urgente": urgente,
                "hora_limite": limite,
                "zona": zona,
                "producto": pedido.get(
                    "producto", "No especificado"
                ),
                "comerciante": pedido.get(
                    "comerciante", "No especificado"
                )
            })

    return resultado


def ordenar_candidatos(pedidos, origen):

    return sorted(
        pedidos,
        key=lambda pedido: (
            not pedido["urgente"],
            pedido.get("hora_limite") or "9999-12-31T23:59:59",
            pedido["zona"] != "A",
            -pedido["cajas"],
            distancia_entre(
                origen,
                pedido["mercado"]
            )
        )
    )


def calcular_retorno(
    origen,
    camion,
    momento,
    es_feriado=False
):

    try:
        estimacion = buscar_recorrido_alternativo(
            origen, PLANTA, camion, momento, 0, es_feriado
        )
    except ValueError as error:
        if not str(error).startswith("No existe una ruta entre los mercados"):
            raise
        return {"permitido": False, "motivos": [str(error)]}

    validacion = validar_aristas_recorrido(
        estimacion,
        camion,
        0,
        es_feriado
    )

    llegada = datetime.fromisoformat(
        estimacion["hora_llegada_estimada"]
    )

    ingreso_origen = evaluar_ingreso(
        camion,
        clasificar_mercado(origen),
        momento,
        0,
        es_feriado=es_feriado
    )

    ingreso_planta = evaluar_ingreso(
        camion,
        clasificar_mercado(PLANTA),
        llegada,
        0,
        es_feriado=es_feriado
    )

    permitido = (
        validacion["permitido"]
        and ingreso_origen["permitido"]
        and ingreso_planta["permitido"]
        and not validacion[
            "requiere_revision_preventiva"
        ]
    )

    return {
        "permitido": permitido,
        "distancia_km": estimacion["distancia_km"],
        "hora_retorno": llegada.isoformat(),
        "estimacion": estimacion,
        "validacion": validacion
    }


def construir_viaje(
    pedidos,
    camion,
    momento_salida,
    jornada_previa=0,
    es_feriado=False,
    orden_estricto=False
):

    datos_camion = obtener_camion(camion)

    capacidad = datos_camion["capacidad_cajas"]

    candidatos = list(pedidos) if orden_estricto else ordenar_candidatos(pedidos, PLANTA)

    # Seleccionar una carga inicial compatible.
    seleccionados = []
    carga = 0
    mercados = set()

    for pedido in candidatos:

        if pedido["mercado"] in mercados:
            continue

        if carga + pedido["cajas"] <= capacidad:

            seleccionados.append(pedido)

            carga += pedido["cajas"]

            mercados.add(pedido["mercado"])

    if orden_estricto and len(seleccionados) != len(candidatos):
        return None

    if not seleccionados:
        return None

    # Si un conjunto no resulta viable,
    # reducir progresivamente la carga.
    while seleccionados:

        carga_total = sum(
            p["cajas"] for p in seleccionados
        )

        carga_restante = carga_total

        origen = PLANTA

        momento = momento_salida

        distancia_total = 0.0

        entregas = []

        valido = True

        pendientes = seleccionados.copy()

        while pendientes:

            pedido = pendientes[0] if orden_estricto else ordenar_candidatos(pendientes, origen)[0]

            destino = pedido["mercado"]

            recorrido = validar_recorrido(
                origen,
                destino,
                camion,
                momento,
                pedido["cajas"],
                es_feriado=es_feriado,
                usar_modelo_hibrido=True,
                carga_circulacion=carga_restante,
                buscar_alternativas=True
            )

            if recorrido["estado"] != "FACTIBLE_PROVISIONAL":
                valido = False
                break

            # Comprobar circulacion con la carga
            # realmente transportada.
            ingreso_origen = evaluar_ingreso(
                camion,
                clasificar_mercado(origen),
                momento,
                carga_restante,
                es_feriado=es_feriado
            )

            validacion_carga = validar_aristas_recorrido(
                recorrido["estimacion"],
                camion,
                carga_restante,
                es_feriado
            )

            llegada = datetime.fromisoformat(
                recorrido["hora_llegada_estimada"]
            )

            ingreso_destino = evaluar_ingreso(
                camion,
                pedido["zona"],
                llegada,
                carga_restante,
                es_feriado=es_feriado
            )

            if (
                not ingreso_origen["permitido"]
                or not ingreso_destino["permitido"]
                or not validacion_carga["permitido"]
                or validacion_carga[
                    "requiere_revision_preventiva"
                ]
            ):
                valido = False
                break

            momento = datetime.fromisoformat(
                recorrido[
                    "hora_fin_descarga_estimada"
                ]
            )

            if pedido.get("hora_limite") and momento >= datetime.fromisoformat(pedido["hora_limite"]):
                valido = False
                break

            distancia_total += recorrido[
                "distancia_km"
            ]

            carga_restante -= pedido["cajas"]

            entregas.append({
                "pedido": pedido,
                "origen": origen,
                "destino": destino,
                "carga_restante": carga_restante,
                "recorrido": recorrido
            })

            origen = destino

            pendientes.remove(pedido)

        if valido and entregas:

            ultima_entrega = momento

            retorno = calcular_retorno(
                origen,
                camion,
                momento,
                es_feriado
            )

            if retorno["permitido"]:

                distancia_final = (
                    distancia_total
                    + retorno["distancia_km"]
                )

                momento_retorno = (
                    datetime.fromisoformat(
                        retorno["hora_retorno"]
                    )
                )

                evaluacion = evaluar_viaje_logistico(
                    distancia_final,
                    momento_salida,
                    ultima_entrega,
                    momento_retorno,
                    carga_total,
                    jornada_previa
                )

                if evaluacion["permitido"]:

                    return {
                        "camion": camion,
                        "placa": datos_camion["placa"],
                        "capacidad_cajas": capacidad,
                        "cajas_transportadas": carga_total,
                        "ocupacion_porcentaje": round(
                            carga_total / capacidad * 100,
                            2
                        ),
                        "pedidos_atendidos": [
                            p["id"]
                            for p in seleccionados
                        ],
                        "entregas": entregas,
                        "retorno": retorno,
                        "evaluacion": evaluacion,
                        "estado": "FACTIBLE_PROVISIONAL"
                    }

        # Retirar el pedido de menor prioridad
        # e intentar nuevamente.
        if orden_estricto:
            return None
        seleccionados.pop()

    return None


def planificar_despachos(
    pedidos,
    momento_salida,
    es_feriado=False,
    camion_id=None
):

    if not isinstance(momento_salida, datetime):
        raise TypeError(
            "La salida debe ser datetime."
        )

    if momento_salida.tzinfo is not None:
        raise ValueError(
            "Utilice fecha y hora local."
        )

    if camion_id is None:
        flota_activa = FLOTA
    else:
        if not isinstance(camion_id, str):
            raise ValueError("Camion invalido.")
        camion_id = camion_id.strip().upper()
        if camion_id not in FLOTA:
            raise ValueError("Camion invalido: use LA-01, LA-02 o LA-03.")
        flota_activa = (camion_id,)

    pendientes = preparar_pedidos(pedidos, momento_salida)

    ids = [p["id"] for p in pendientes]

    if len(ids) != len(set(ids)):
        raise ValueError(
            "Existen identificadores de pedidos duplicados."
        )

    cajas_solicitadas = sum(
        p["cajas"] for p in pendientes
    )

    viajes = []

    estado_flota = {
        camion: {
            "disponible": momento_salida,
            "jornada": 0.0
        }
        for camion in flota_activa
    }

    while pendientes:

        progreso = False

        orden_flota = sorted(
            flota_activa,
            key=lambda camion: (
                estado_flota[camion]["disponible"],
                -obtener_camion(camion)["capacidad_cajas"]
            )
        )

        for camion in orden_flota:

            if not pendientes:
                break

            estado = estado_flota[camion]

            viaje = construir_viaje(
                pendientes,
                camion,
                estado["disponible"],
                estado["jornada"],
                es_feriado
            )

            if viaje is None:
                continue

            viaje["id_viaje"] = (
                f"VIA-{len(viajes) + 1:03d}"
            )

            viajes.append(viaje)

            atendidos = set(
                viaje["pedidos_atendidos"]
            )

            pendientes = [
                p for p in pendientes
                if p["id"] not in atendidos
            ]

            evaluacion = viaje["evaluacion"]

            estado["disponible"] = (
                datetime.fromisoformat(
                    evaluacion["hora_retorno"]
                )
            )

            estado["jornada"] = evaluacion[
                "jornada"
            ]["jornada_total_minutos"]

            progreso = True

        if not progreso:
            break

    cajas_entregadas = sum(
        v["cajas_transportadas"]
        for v in viajes
    )

    costo_total = sum(
        v["evaluacion"]["costos"]["costo_total_usd"]
        for v in viajes
    )

    distancia_total = sum(
        v["evaluacion"]["distancia_total_km"]
        for v in viajes
    )

    if not pendientes:
        estado_plan = "PLAN_COMPLETO_PROVISIONAL"
    elif viajes:
        estado_plan = "PLAN_PARCIAL"
    else:
        estado_plan = "SIN_VIAJES_FACTIBLES"

    return {
        "estado": estado_plan,
        "fecha": momento_salida.date().isoformat(),
        "algoritmo": "HEURISTICA_CVRP_CON_PRIORIDADES",
        "planta": PLANTA,
        "camion_solicitado": camion_id,
        "flota_activa": list(flota_activa),
        "cantidad_viajes": len(viajes),
        "cajas_solicitadas": cajas_solicitadas,
        "cajas_entregadas_planificadas": cajas_entregadas,
        "cajas_pendientes": (
            cajas_solicitadas - cajas_entregadas
        ),
        "distancia_total_km": round(
            distancia_total, 3
        ),
        "costo_total_usd": round(costo_total, 2),
        "viajes": viajes,
        "pedidos_pendientes": pendientes,
        "jornada_por_camion": {
            camion: datos["jornada"]
            for camion, datos in estado_flota.items()
        },
        "solucion_optima_garantizada": False,
        "normativa_ficticia": True,
        "cumplimiento_integral_verificado": False
    }


if __name__ == "__main__":

    pedidos = []

    cantidad = int(
        input("Cantidad de pedidos: ")
    )

    for i in range(cantidad):

        print(f"\nPedido {i + 1}")

        pedidos.append({
            "mercado": input("ID del mercado: "),
            "cajas": int(input("Cantidad de cajas: ")),
            "producto": input("Producto: "),
            "comerciante": input("Comerciante: "),
            "urgente": (
                input("Urgente (s/n): ").lower() == "s"
            )
        })

    salida = datetime.fromisoformat(
        input("Salida (AAAA-MM-DD HH:MM): ")
    )

    resultado = planificar_despachos(
        pedidos,
        salida
    )

    print("\n===== RESUMEN DEL PLAN =====")

    for clave, valor in resultado.items():

        if clave not in ("viajes", "pedidos_pendientes"):
            print(f"{clave}: {valor}")

    with open(
        "plan_despachos.json",
        "w",
        encoding="utf-8"
    ) as archivo:

        json.dump(
            resultado,
            archivo,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    print("\nPlan guardado en plan_despachos.json")
