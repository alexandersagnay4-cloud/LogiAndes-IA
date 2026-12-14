from datetime import datetime
from pathlib import Path
import json

from agentes.agente_lugares import consultar_lugares

from herramientas.planificador_logistico import (
    planificar_despachos
)

from herramientas.visualizador_rutas import (
    generar_mapa_plan
)

from configuracion.gemini_config import (
    generar_respuesta
)


BASE_DIR = Path(__file__).resolve().parent
RESULTADOS = BASE_DIR / "resultados"


def consultar_mercados(consulta):

    if not consulta.strip():
        raise ValueError("Ingrese una consulta.")

    return consultar_lugares(consulta)


def ejecutar_planificacion(pedidos, salida, camion_id=None):

    plan = planificar_despachos(
        pedidos,
        salida,
        camion_id=camion_id
    )

    RESULTADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    archivo_json = RESULTADOS / "plan_despachos.json"

    with open(
        archivo_json,
        "w",
        encoding="utf-8"
    ) as archivo:

        json.dump(
            plan,
            archivo,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    archivo_mapa = generar_mapa_plan(plan)

    return {
        "plan": plan,
        "archivo_json": str(archivo_json),
        "archivo_mapa": str(archivo_mapa)
    }


def resumir_plan(plan):

    viajes = []

    for viaje in plan["viajes"]:

        evaluacion = viaje["evaluacion"]

        entregas = []

        for entrega in viaje["entregas"]:

            recorrido = entrega["recorrido"]

            entregas.append({
                "mercado": entrega["destino"],
                "cajas": entrega["pedido"]["cajas"],
                "hora_limite": entrega["pedido"].get("hora_limite"),
                "llegada": recorrido[
                    "hora_llegada_estimada"
                ],
                "fin_descarga": recorrido[
                    "hora_fin_descarga_estimada"
                ]
            })

        viajes.append({
            "viaje": viaje["id_viaje"],
            "camion": viaje["camion"],
            "placa": viaje["placa"],
            "cajas": viaje["cajas_transportadas"],
            "ocupacion": viaje["ocupacion_porcentaje"],
            "distancia_km": evaluacion[
                "distancia_total_km"
            ],
            "duracion_minutos": evaluacion[
                "duracion_total_minutos"
            ],
            "costo_usd": evaluacion[
                "costos"
            ]["costo_total_usd"],
            "cadena_frio": evaluacion["cadena_frio"],
            "jornada": evaluacion["jornada"],
            "entregas": entregas,
            "retorno": evaluacion["hora_retorno"]
        })

    return {
        "estado": plan["estado"],
        "fecha": plan["fecha"],
        "camion_solicitado": plan.get("camion_solicitado"),
        "cantidad_viajes": plan["cantidad_viajes"],
        "cajas_solicitadas": plan["cajas_solicitadas"],
        "cajas_asignadas": plan[
            "cajas_entregadas_planificadas"
        ],
        "cajas_pendientes": plan["cajas_pendientes"],
        "distancia_total_km": plan["distancia_total_km"],
        "costo_total_usd": plan["costo_total_usd"],
        "viajes": viajes,
        "pedidos_pendientes": plan["pedidos_pendientes"],
        "normativa_ficticia": True,
        "solucion_optima_garantizada": False,
        "cumplimiento_integral_verificado": False
    }


def explicar_plan_con_ia(plan):

    resumen = resumir_plan(plan)

    contexto = json.dumps(
        resumen,
        indent=2,
        ensure_ascii=False
    )

    prompt = f"""
    Eres el asistente logistico de LogiAndes-IA.

    Analiza exclusivamente el siguiente plan calculado
    por el motor logistico del sistema.

    PLAN:
    {contexto}

    Presenta:

    1. Resumen general del despacho.
    2. Vehiculos asignados.
    3. Orden de entrega por vehiculo.
    4. Cantidad de cajas transportadas.
    5. Distancias, tiempos y costos.
    6. Cadena de frio y jornada laboral.
    7. Pedidos pendientes.
    8. Advertencias y recomendaciones.

    REGLAS:

    - No inventes datos.
    - No modifiques los resultados calculados.
    - No inventes nombres de conductores.
    - No afirmes que la solucion es optima.
    - La normativa utilizada es ficticia.
    - La factibilidad es provisional.
    - Los horarios comerciales no estan verificados.
    - Las pendientes y el trafico real no estan verificados.
    - Responde en espanol de manera clara y profesional.
    """

    return generar_respuesta(prompt)
