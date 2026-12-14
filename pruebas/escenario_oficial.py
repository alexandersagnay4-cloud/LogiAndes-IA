import sys
import json
from pathlib import Path
from datetime import datetime
from time import perf_counter

# Permitir importaciones desde la raiz del proyecto.
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from herramientas.planificador_logistico import (
    planificar_despachos
)

from orquestador import resumir_plan


def main():

    pedidos = [
        {
            "id": "PED-001",
            "mercado": "MER-046",
            "cajas": 80,
            "urgente": True,
            "hora_limite": "2026-12-15 08:00"
        },
        {
            "id": "PED-002",
            "mercado": "MER-012",
            "cajas": 120,
            "urgente": False
        },
        {
            "id": "PED-003",
            "mercado": "MER-047",
            "cajas": 60,
            "urgente": False
        },
        {
            "id": "PED-004",
            "mercado": "MER-024",
            "cajas": 90,
            "urgente": False
        }
    ]

    salida = datetime(2026, 12, 15, 5, 15)

    print("=" * 60)
    print("ESCENARIO OFICIAL - LOGIANDES IA")
    print("=" * 60)

    print("Camion autorizado: LA-02")
    print("Capacidad: 200 cajas")
    print("Salida:", salida)
    print("Demanda total: 350 cajas")

    print("\nCalculando plan logistico...\n")

    inicio = perf_counter()

    plan = planificar_despachos(
        pedidos,
        salida,
        camion_id="LA-02"
    )

    tiempo = perf_counter() - inicio

    resumen = resumir_plan(plan)

    print(json.dumps(
        resumen,
        indent=4,
        ensure_ascii=False,
        default=str
    ))

    print("\n" + "=" * 60)
    print("VERIFICACIONES DEL ESCENARIO")
    print("=" * 60)

    viajes = plan["viajes"]

    camion_correcto = (
        bool(viajes)
        and all(
            v["camion"] == "LA-02"
            for v in viajes
        )
    )

    capacidad_correcta = (
        bool(viajes)
        and all(
            v["cajas_transportadas"] <= 200
            for v in viajes
        )
    )

    cajas_correctas = (
        plan["cajas_entregadas_planificadas"]
        + plan["cajas_pendientes"] == 350
    )

    limite_san_roque = datetime(
        2026, 12, 15, 8, 0
    )

    cajas_san_roque_a_tiempo = 0

    for viaje in viajes:

        for entrega in viaje["entregas"]:

            if entrega["destino"] == "MER-046":

                fin_descarga = datetime.fromisoformat(
                    entrega["recorrido"][
                        "hora_fin_descarga_estimada"
                    ]
                )

                if fin_descarga < limite_san_roque:

                    cajas_san_roque_a_tiempo += (
                        entrega["pedido"]["cajas"]
                    )

    print("Flota activa:", plan["flota_activa"])
    print("Viajes realizados:", len(viajes))
    print("Camion exclusivo correcto:", camion_correcto)
    print("Capacidad respetada:", capacidad_correcta)
    print("Balance de cajas correcto:", cajas_correctas)

    print(
        "San Roque antes de las 08:00:",
        cajas_san_roque_a_tiempo == 80
    )

    print(
        "Cajas San Roque a tiempo:",
        cajas_san_roque_a_tiempo
    )

    print(
        "Jornada por camion:",
        plan["jornada_por_camion"]
    )

    print(
        "Tiempo de procesamiento:",
        round(tiempo, 3),
        "segundos"
    )

    carpeta = BASE_DIR / "resultados"
    carpeta.mkdir(exist_ok=True)

    archivo = carpeta / "escenario_oficial.json"

    with archivo.open("w", encoding="utf-8") as f:

        json.dump(
            plan,
            f,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    print("\nEvidencia guardada en:")
    print(archivo)


if __name__ == "__main__":
    main()   