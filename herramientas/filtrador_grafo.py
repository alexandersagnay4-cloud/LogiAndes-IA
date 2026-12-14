import json
import unicodedata

from pathlib import Path
from datetime import datetime
from collections import Counter

import networkx as nx

from herramientas.gestor_grafo import cargar_grafo
from herramientas.localizador_mercados import localizar_mercados
from herramientas.restricciones_viales import obtener_camion


BASE_DIR = Path(__file__).resolve().parent.parent

ARCHIVO_RESTRICCIONES = (
    BASE_DIR
    / "configuracion"
    / "restricciones_logisticas.json"
)


# ==========================================
# CARGAR CONFIGURACION
# ==========================================

def cargar_configuracion():

    with open(
        ARCHIVO_RESTRICCIONES,
        "r",
        encoding="utf-8-sig"
    ) as archivo:

        return json.load(archivo)


# ==========================================
# NORMALIZAR TEXTO
# ==========================================

def normalizar_texto(valor):

    texto = str(valor).lower().strip()

    texto = unicodedata.normalize(
        "NFKD",
        texto
    )

    return "".join(
        caracter
        for caracter in texto
        if not unicodedata.combining(caracter)
    )


# ==========================================
# NORMALIZAR ATRIBUTOS DEL GRAFO
# ==========================================

def normalizar_valores(valor):

    if valor is None:
        return set()

    if isinstance(valor, (list, tuple, set)):

        return {
            normalizar_texto(elemento)
            for elemento in valor
        }

    return {normalizar_texto(valor)}


# ==========================================
# EVALUAR UNA ARISTA
# ==========================================

def evaluar_arista(
    datos,
    camion,
    momento,
    reglas
):

    motivos = []
    advertencias = []

    tipos_via = normalizar_valores(
        datos.get("highway")
    )

    accesos = normalizar_valores(
        datos.get("access")
    )

    nombre = normalizar_texto(
        datos.get("name", "")
    )

    tuneles = normalizar_valores(
        datos.get("tunnel")
    )

    tipos_excluidos = set(
        reglas["tipos_excluidos_preventivamente"]
    )

    accesos_prohibidos = set(
        reglas["accesos_prohibidos"]
    )

    accesos_condicionados = set(
        reglas["accesos_condicionados"]
    )

    # Restricciones por tipo de via

    if tipos_via & tipos_excluidos:

        motivos.append(
            "Tipo de via excluido preventivamente."
        )

    # Restricciones explicitas de acceso

    if accesos & accesos_prohibidos:

        motivos.append(
            "Acceso prohibido."
        )

    # Accesos condicionados:
    # se excluyen hasta verificar autorizacion

    if accesos & accesos_condicionados:

        motivos.append(
            "Acceso condicionado no verificado."
        )

    if not accesos:

        advertencias.append(
            "Sin informacion explicita de acceso."
        )

    # Restriccion de tuneles

    regla_tunel = reglas["tunel_restringido"]

    nombre_restringido = normalizar_texto(
        regla_tunel["nombre"]
    )

    hora_restriccion = datetime.strptime(
        regla_tunel["hora_inicio_restriccion"],
        "%H:%M"
    ).time()

    es_tunel = bool(
        tuneles - {"no", "false", "0", ""}
    )

    if (
        camion["tipo"] == "mediano"
        and es_tunel
        and nombre_restringido in nombre
        and momento.time() >= hora_restriccion
    ):

        motivos.append(
            "Tunel restringido para camion mediano."
        )

    return {
        "permitido": not motivos,
        "motivos": motivos,
        "advertencias": advertencias
    }


# ==========================================
# FILTRAR GRAFO
# ==========================================

def filtrar_grafo(camion_id, momento):

    if not isinstance(momento, datetime):

        raise TypeError(
            "El momento debe ser de tipo datetime."
        )

    configuracion = cargar_configuracion()

    reglas = configuracion[
        "restricciones_viales"
    ]

    camion = obtener_camion(camion_id)

    grafo_original = cargar_grafo()

    # Crear una copia independiente

    grafo_filtrado = grafo_original.copy()

    aristas_excluidas = []

    contador_motivos = Counter()

    contador_advertencias = Counter()

    for u, v, clave, datos in grafo_original.edges(
        keys=True,
        data=True
    ):

        resultado = evaluar_arista(
            datos,
            camion,
            momento,
            reglas
        )

        contador_advertencias.update(
            resultado["advertencias"]
        )

        if not resultado["permitido"]:

            aristas_excluidas.append(
                (u, v, clave)
            )

            contador_motivos.update(
                resultado["motivos"]
            )

    grafo_filtrado.remove_edges_from(
        aristas_excluidas
    )

    total_original = (
        grafo_original.number_of_edges()
    )

    total_filtrado = (
        grafo_filtrado.number_of_edges()
    )

    informe = {
        "camion": camion_id,
        "tipo_camion": camion["tipo"],
        "momento": momento.isoformat(),
        "nodos_originales":
            grafo_original.number_of_nodes(),
        "nodos_filtrados":
            grafo_filtrado.number_of_nodes(),
        "aristas_originales": total_original,
        "aristas_habilitadas": total_filtrado,
        "aristas_excluidas":
            len(aristas_excluidas),
        "porcentaje_conservado": round(
            total_filtrado / total_original * 100,
            4
        ),
        "motivos_exclusion":
            dict(contador_motivos),
        "advertencias":
            dict(contador_advertencias),
        "pendientes_verificadas": False,
        "zonas_viales_verificadas": False,
        "evaluacion_temporal_completa": False
    }

    return grafo_filtrado, informe


# ==========================================
# VALIDAR CONECTIVIDAD DE MERCADOS
# ==========================================

def validar_conectividad(grafo):

    mercados = localizar_mercados()

    planta = next(
        (
            mercado
            for mercado in mercados
            if mercado["id"] == "MER-041"
        ),
        None
    )

    if planta is None:

        raise ValueError(
            "No se encontro el mercado Quito Sur."
        )

    nodo_planta = planta["nodo_osm"]

    if nodo_planta not in grafo:

        raise ValueError(
            "El nodo de la planta no existe."
        )

    # Mercados alcanzables desde la planta

    alcanzables_ida = nx.descendants(
        grafo,
        nodo_planta
    )

    alcanzables_ida.add(nodo_planta)

    # Mercados desde los que se puede regresar

    alcanzables_retorno = nx.ancestors(
        grafo,
        nodo_planta
    )

    alcanzables_retorno.add(nodo_planta)

    conectados = []
    desconectados = []

    for mercado in mercados:

        nodo = mercado["nodo_osm"]

        ida = nodo in alcanzables_ida

        retorno = nodo in alcanzables_retorno

        resultado = {
            "id": mercado["id"],
            "nombre": mercado["nombre"],
            "ida": ida,
            "retorno": retorno
        }

        if ida and retorno:

            conectados.append(resultado)

        else:

            desconectados.append(resultado)

    return {
        "total_mercados": len(mercados),
        "mercados_conectados": len(conectados),
        "mercados_desconectados":
            len(desconectados),
        "detalle_desconectados": desconectados
    }


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print(
        "===== FILTRADOR VIAL LOGIANDES ====="
    )

    configuracion = cargar_configuracion()

    print("\n===== FLOTA DISPONIBLE =====")

    for identificador, camion in (
        configuracion["flota"].items()
    ):

        print(
            f"{identificador} | "
            f"{camion['tipo']} | "
            f"{camion['capacidad_cajas']} cajas"
        )

    camion_id = input(
        "\nID del camion: "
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

    grafo, informe = filtrar_grafo(
        camion_id,
        momento
    )

    print("\n===== RESULTADO DEL FILTRADO =====")

    print(
        json.dumps(
            informe,
            indent=4,
            ensure_ascii=False
        )
    )

    conectividad = validar_conectividad(
        grafo
    )

    print("\n===== CONECTIVIDAD DE MERCADOS =====")

    print(
        json.dumps(
            conectividad,
            indent=4,
            ensure_ascii=False
        )
    )

    print(
        "\n===== FILTRADO COMPLETADO ====="
    )


if __name__ == "__main__":

    try:

        main()

    except (
        ValueError,
        TypeError,
        KeyError,
        FileNotFoundError,
        nx.NetworkXException
    ) as error:

        print(f"\nError: {error}")          