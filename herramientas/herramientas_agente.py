from datetime import datetime
import json
import re

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from agentes.agente_normativa import consultar_normativa
from agentes.agente_lugares import consultar_lugares

from agentes.agente_accion import (
    cargar_ultimo_plan,
    consultar_registros
)

from orquestador import (
    ejecutar_planificacion,
    resumir_plan
)


# Estructura de los pedidos

class PedidoLogistico(BaseModel):

    mercado: str = Field(
        description="Identificador exacto del mercado MER-XXX"
    )

    cajas: int = Field(
        gt=0,
        le=200,
        strict=True,
        description="Cantidad de cajas solicitadas"
    )

    producto: str = Field(
        min_length=1,
        description="Producto solicitado por el comerciante"
    )

    comerciante: str = Field(
        min_length=1,
        description="Nombre del comerciante"
    )

    urgente: bool = Field(
        description="Indica si el pedido es urgente"
    )


    hora_limite: str | None = Field(default=None, description="Limite exclusivo de fin de descarga, AAAA-MM-DD HH:MM local; None si no se especifica")


# HERRAMIENTA 1: Normativa

@tool
def herramienta_normativa(consulta: str) -> str:
    """
    Consulta la normativa ficticia de LogiAndes.
    Permite conocer restricciones de circulacion,
    horarios, multas, flota y politicas logisticas.
    """

    if not consulta.strip():
        return "Ingrese una consulta sobre normativa."

    return consultar_normativa(consulta)


# HERRAMIENTA 2: Mercados

@tool
def herramienta_mercados(consulta: str) -> str:
    """
    Consulta los mercados registrados en la base
    de conocimiento de LogiAndes.
    Recupera identificadores, ubicaciones, horarios
    comerciales y caracteristicas de los mercados.
    """

    if not consulta.strip():
        return "Ingrese una consulta sobre mercados."

    return consultar_lugares(consulta)


# HERRAMIENTA 3: Planificacion

@tool
def herramienta_planificar(
    pedidos: list[PedidoLogistico],
    fecha_salida: str,
    camion_id: str | None = None
) -> str:
    """
    Genera un plan logistico provisional mediante CVRP.

    Requiere pedidos completos e identificadores
    exactos de mercados.

    La fecha de salida debe tener el formato
    AAAA-MM-DD HH:MM.

    Si el usuario exige un camion, pase su ID en camion_id.
    None permite seleccion automatica. No sustituya un camion solicitado.
    Calcula vehiculos, rutas, distancias, tiempos,
    costos y pedidos pendientes.

    No registra ni confirma entregas fisicas.
    """

    try:

        if not pedidos:
            return "Debe ingresar al menos un pedido."

        salida = datetime.strptime(
            fecha_salida.strip(),
            "%Y-%m-%d %H:%M"
        )

        pedidos_normalizados = []

        for i, pedido in enumerate(pedidos, 1):

            datos = pedido.model_dump()

            mercado = datos["mercado"].strip().upper()

            if not re.fullmatch(r"MER-\d{3}", mercado):

                return (
                    f"Identificador de mercado invalido: "
                    f"{mercado}"
                )

            if not datos["producto"].strip():
                return "El producto es obligatorio."

            if not datos["comerciante"].strip():
                return "El comerciante es obligatorio."

            datos["mercado"] = mercado
            datos["producto"] = datos["producto"].strip()
            datos["comerciante"] = datos["comerciante"].strip()
            datos["id"] = f"PED-{i:03d}"

            pedidos_normalizados.append(datos)

        resultado = ejecutar_planificacion(
            pedidos_normalizados,
            salida,
            camion_id=camion_id
        )

        resumen = resumir_plan(
            resultado["plan"]
        )

        respuesta = {
            "plan": resumen,
            "archivo_json": resultado["archivo_json"],
            "archivo_mapa": resultado["archivo_mapa"]
        }

        return json.dumps(
            respuesta,
            indent=2,
            ensure_ascii=False,
            default=str
        )

    except Exception as error:

        return f"Error de planificacion: {error}"


# HERRAMIENTA 4: Ultimo plan

@tool
def herramienta_ultimo_plan() -> str:
    """
    Recupera el ultimo plan logistico generado.
    Permite consultar costos, rutas, cajas,
    vehiculos y pedidos pendientes.
    No genera una nueva planificacion.
    """

    try:

        plan = cargar_ultimo_plan()

        resumen = resumir_plan(plan)

        return json.dumps(
            resumen,
            indent=2,
            ensure_ascii=False,
            default=str
        )

    except Exception as error:

        return f"No se pudo recuperar el plan: {error}"


# Herramientas disponibles para el orquestador

HERRAMIENTAS_LOGIANDES = [
    herramienta_normativa,
    herramienta_mercados,
    herramienta_planificar,
    herramienta_ultimo_plan,
    consultar_registros
]
