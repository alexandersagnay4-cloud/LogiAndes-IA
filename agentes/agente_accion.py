
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from hashlib import sha256
import json

from langchain_core.tools import tool


BASE_DIR = Path(__file__).resolve().parent.parent

ARCHIVO_PLAN = (
    BASE_DIR / "resultados" / "plan_despachos.json"
)

ARCHIVO_REGISTRO = (
    BASE_DIR / "registro_despachos.txt"
)


def cargar_ultimo_plan():

    if not ARCHIVO_PLAN.exists():
        raise FileNotFoundError(
            "No existe un plan logistico generado."
        )

    with open(
        ARCHIVO_PLAN,
        encoding="utf-8"
    ) as archivo:

        plan = json.load(archivo)

    if not isinstance(plan, dict):
        raise ValueError("Formato de plan incorrecto.")

    if not plan.get("viajes"):
        raise ValueError(
            "El plan no contiene viajes para registrar."
        )

    return plan


def generar_huella_plan(plan):

    contenido = json.dumps(
        plan,
        sort_keys=True,
        ensure_ascii=False
    )

    return sha256(
        contenido.encode("utf-8")
    ).hexdigest()


def cargar_registros():

    if not ARCHIVO_REGISTRO.exists():
        return []

    registros = []

    with open(
        ARCHIVO_REGISTRO,
        encoding="utf-8"
    ) as archivo:

        for linea in archivo:

            if linea.strip():
                registros.append(
                    json.loads(linea)
                )

    return registros


@tool
def registrar_despacho(confirmacion: bool) -> str:
    """
    Registra el ultimo plan logistico generado.

    Requiere confirmacion explicita del usuario.
    No registra entregas fisicas realizadas.
    """

    if confirmacion is not True:

        return (
            "Registro cancelado. "
            "Se requiere confirmacion explicita."
        )

    try:

        plan = cargar_ultimo_plan()

        huella = generar_huella_plan(plan)

        registros = cargar_registros()

        for registro in registros:

            if registro.get("huella_plan") == huella:

                return (
                    "El plan ya se encuentra registrado.\n"
                    f"Identificador: "
                    f"{registro['id_despacho']}"
                )

        identificador = (
            "DES-" + uuid4().hex[:12].upper()
        )

        registro = {
            "id_despacho": identificador,
            "huella_plan": huella,
            "fecha_registro": datetime.now().isoformat(),
            "fecha_despacho": plan["fecha"],
            "estado": plan["estado"],
            "cantidad_viajes": plan["cantidad_viajes"],
            "cajas_solicitadas": plan["cajas_solicitadas"],
            "cajas_asignadas": plan[
                "cajas_entregadas_planificadas"
            ],
            "cajas_pendientes": plan["cajas_pendientes"],
            "distancia_total_km": plan["distancia_total_km"],
            "costo_total_usd": plan["costo_total_usd"],
            "factibilidad_provisional": True,
            "entrega_fisica_confirmada": False,
            "plan": plan
        }

        with open(
            ARCHIVO_REGISTRO,
            "a",
            encoding="utf-8"
        ) as archivo:

            archivo.write(
                json.dumps(
                    registro,
                    ensure_ascii=False
                ) + "\n"
            )

        return (
            "Despacho registrado correctamente.\n"
            f"Identificador: {identificador}\n"
            f"Fecha: {registro['fecha_despacho']}\n"
            f"Viajes: {registro['cantidad_viajes']}\n"
            f"Cajas asignadas: "
            f"{registro['cajas_asignadas']}\n"
            f"Cajas pendientes: "
            f"{registro['cajas_pendientes']}\n"
            f"Distancia: "
            f"{registro['distancia_total_km']} km\n"
            f"Costo total: "
            f"USD {registro['costo_total_usd']}\n"
            "Factibilidad provisional.\n"
            f"Archivo: {ARCHIVO_REGISTRO}"
        )

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError
    ) as error:

        return (
            f"No se pudo registrar el despacho: {error}"
        )


@tool
def consultar_registros() -> str:
    """
    Consulta los despachos logisticos registrados
    anteriormente sin modificar el archivo.
    """

    try:

        registros = cargar_registros()

        if not registros:

            return (
                "No existen despachos registrados."
            )

        resumen = []

        for registro in registros:

            resumen.append({
                "id_despacho": registro["id_despacho"],
                "fecha_despacho": registro["fecha_despacho"],
                "estado": registro["estado"],
                "viajes": registro["cantidad_viajes"],
                "cajas": registro["cajas_asignadas"],
                "costo_usd": registro["costo_total_usd"]
            })

        return json.dumps(
            {
                "total_registros": len(resumen),
                "despachos": resumen
            },
            indent=4,
            ensure_ascii=False
        )

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError
    ) as error:

        return (
            f"Error al consultar registros: {error}"
        )
         