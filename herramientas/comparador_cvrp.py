import json
from datetime import datetime
from itertools import permutations
from time import perf_counter
from pathlib import Path
from herramientas.planificador_logistico import (
    preparar_pedidos, construir_viaje, planificar_despachos, obtener_camion, FLOTA
)


def resumen(viajes):
    return {
        "viajes": len(viajes),
        "cajas": sum(v["cajas_transportadas"] for v in viajes),
        "costo_usd": round(sum(v["evaluacion"]["costos"]["costo_total_usd"] for v in viajes), 2),
        "distancia_km": round(sum(v["evaluacion"]["distancia_total_km"] for v in viajes), 3),
       "jornada_minutos": sum(
    v["evaluacion"]["jornada"]["duracion_viaje_minutos"]
    for v in viajes
),  
        "secuencias": [[e["pedido"]["mercado"] for e in v["entregas"]] for v in viajes]
    }


def comparar(pedidos, salida, camion="LA-02", es_feriado=False):
    if camion not in FLOTA:
        raise ValueError("Camion invalido")
    ps = preparar_pedidos(pedidos, salida)
    n = len(ps)
    if not 1 <= n <= 4:
        raise ValueError("Comparador limitado a 1-4 pedidos normalizados")
    if len({p["id"] for p in ps}) != n:
        raise ValueError("IDs duplicados")
    capacidad = obtener_camion(camion)["capacidad_cajas"]
    inicio = perf_counter()
    h = planificar_despachos(pedidos, salida, es_feriado, camion)
    heuristica = resumen(h["viajes"])
    heuristica["segundos"] = round(perf_counter()-inicio, 3)
    inicio = perf_counter()
    candidatos = []
    for perm in permutations(range(n)):
        for mascara in range(1 << (n-1)):
            grupos = [[perm[0]]]
            for i in range(1,n):
                if mascara & (1 << (i-1)):
                    grupos.append([])
                grupos[-1].append(perm[i])
            if all(sum(ps[i]["cajas"] for i in g) <= capacidad and len({ps[i]["mercado"] for i in g}) == len(g) for g in grupos):
                candidatos.append(grupos)
    candidatos.sort(key=len)
    mejor = None
    registros = []
    for numero, grupos in enumerate(candidatos,1):
        momento, jornada = salida, 0.0
        viajes = []
        for grupo in grupos:
            v = construir_viaje([ps[i] for i in grupo], camion, momento, jornada, es_feriado, orden_estricto=True)
            if v is None:
                break
            viajes.append(v)
            momento = datetime.fromisoformat(v["evaluacion"]["hora_retorno"])
            jornada = v["evaluacion"]["jornada"]["jornada_total_minutos"]
        valido = len(viajes)==len(grupos)
        r = {"secuencia": [[ps[i]["mercado"] for i in g] for g in grupos], "factible": valido}
        if valido:
            r.update(resumen(viajes))
            clave = (r["costo_usd"], r["viajes"], r["distancia_km"])
            if mejor is None or clave < mejor[0]:
                mejor = (clave, dict(r))
        registros.append(r)
        print(f"{numero}/{len(candidatos)}: {r['secuencia']} -> {'FACTIBLE' if valido else 'RECHAZADO'}", flush=True)
    return {"heuristica": heuristica, "fuerza_bruta": mejor[1] if mejor else None,
            "candidatos_capacidad": len(candidatos), "factibles": sum(r["factible"] for r in registros),
            "segundos_fuerza_bruta": round(perf_counter()-inicio,3), "evaluaciones": registros,
            "alcance": "Un camion, entregas completas, salida inmediata tras retorno, rutas alternativas limitadas; sin garantia de optimo global"}


def main():
    pedidos = [
        {"mercado":"MER-046", "cajas":80, "urgente":True, "hora_limite":"2026-12-15 08:00"},
        {"mercado":"MER-012", "cajas":120},
        {"mercado":"MER-047", "cajas":60},
        {"mercado":"MER-024", "cajas":90},
    ]
    resultado = comparar(pedidos, datetime(2026,12,15,5,15))
    ruta = Path(__file__).resolve().parent.parent / "resultados" / "comparacion_cvrp.json"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k:v for k,v in resultado.items() if k != "evaluaciones"}, indent=2, ensure_ascii=False))
    print("Evidencia:", ruta)


if __name__ == "__main__":
    main()
