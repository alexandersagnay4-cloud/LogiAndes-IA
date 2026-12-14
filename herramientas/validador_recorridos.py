
import json

from datetime import datetime, timedelta, time
from collections import Counter

import networkx as nx

from herramientas.gestor_grafo import cargar_grafo

from herramientas.clasificador_zonas import (
    clasificar_mercado
)

from herramientas.restricciones_viales import (
    obtener_camion,
    evaluar_ingreso,
    evaluar_descarga
)

from herramientas.filtrador_grafo import (
    cargar_configuracion,
    evaluar_arista
)

from herramientas.estimador_tiempos import (
    estimar_tiempo_mercados,
    obtener_valores
)


# ==========================================
# VALIDAR CAPACIDAD DEL CAMION
# ==========================================

def validar_capacidad(camion_id, cajas):

    if type(cajas) is not int or cajas <= 0:

        raise ValueError(
            "La cantidad de cajas debe ser positiva."
        )

    camion = obtener_camion(camion_id)

    capacidad = camion["capacidad_cajas"]

    motivos = []

    if cajas > capacidad:

        motivos.append(
            "La cantidad solicitada supera "
            "la capacidad del camion."
        )

    return {
        "permitido": not motivos,
        "camion": camion_id,
        "tipo_camion": camion["tipo"],
        "capacidad_cajas": capacidad,
        "cajas_solicitadas": cajas,
        "peso_carga_kg": cajas * 12,
        "porcentaje_ocupacion": (
            cajas / capacidad * 100
        ),
        "motivos": motivos
    }


# ==========================================
# OBTENER MOMENTOS CRITICOS
# ==========================================

def obtener_momentos_criticos(
    inicio,
    fin,
    configuracion
):

    if fin < inicio:

        raise ValueError(
            "Intervalo de circulacion no valido."
        )

    momentos = {inicio}

    horarios = []

    for intervalo in configuracion[
        "pico_y_placa"
    ]["horarios"]:

        horarios.extend(intervalo)

    for intervalo in configuracion[
        "zona_a"
    ]["horarios_generales"]:

        horarios.extend(intervalo)

    for intervalo in configuracion[
        "zona_a"
    ]["excepcion_livianos"]["horarios"]:

        horarios.extend(intervalo)

    horarios.append(
        configuracion["restricciones_viales"][
            "tunel_restringido"
        ]["hora_inicio_restriccion"]
    )

    horarios.append("00:00")

    fecha = inicio.date()

    while fecha <= fin.date():

        for hora in horarios:

            momento = datetime.combine(
                fecha,
                time.fromisoformat(hora)
            )

            if inicio <= momento < fin:

                momentos.add(momento)

        fecha += timedelta(days=1)

    return sorted(momentos)


# ==========================================
# VALIDAR RESTRICCIONES DE UNA ARISTA
# ==========================================

def validar_arista_recorrido(
    detalle,
    camion_id,
    cajas,
    grafo,
    configuracion,
    es_feriado=False
):

    origen = detalle["origen"]

    destino = detalle["destino"]

    clave = detalle["clave"]

    inicio = datetime.fromisoformat(
        detalle["inicio"]
    )

    fin = datetime.fromisoformat(
        detalle["fin"]
    )

    datos = grafo.get_edge_data(
        origen,
        destino,
        clave
    )

    if datos is None:

        raise ValueError(
            f"Arista inexistente: "
            f"{origen}, {destino}, {clave}"
        )

    # Copia local: no modificar el grafo original.

    datos = dict(datos)

    # Admitir atributos simples y listas.

    for atributo in ("highway", "access", "tunnel"):

        datos[atributo] = obtener_valores(
            datos.get(atributo)
        )

    camion = obtener_camion(camion_id)

    reglas = configuracion["restricciones_viales"]

    momentos = obtener_momentos_criticos(
        inicio,
        fin,
        configuracion
    )

    infracciones = []

    advertencias = set()

    clasificacion = detalle["clasificacion"]

    for momento in momentos:

        resultado = evaluar_arista(
            datos,
            camion,
            momento,
            reglas
        )

        advertencias.update(
            resultado["advertencias"]
        )

        for motivo in resultado["motivos"]:

            infracciones.append({
                "tipo": "RESTRICCION_VIAL",
                "momento": momento.isoformat(),
                "motivo": motivo
            })

        # Solo evaluar zonas identificadas.
        # No asumir que una via desconocida es C.

        if clasificacion in ("A", "B", "C"):

            ingreso = evaluar_ingreso(
                camion_id,
                clasificacion,
                momento,
                cajas,
                es_feriado=es_feriado
            )

            for motivo in ingreso["motivos"]:

                infracciones.append({
                    "tipo": "RESTRICCION_ZONAL",
                    "momento": momento.isoformat(),
                    "motivo": motivo
                })

    if clasificacion not in ("A", "B", "C"):

        advertencias.add(
            "Zona geografica de la arista "
            "no determinada."
        )

    return {
        "permitido": not infracciones,
        "origen": origen,
        "destino": destino,
        "clave": clave,
        "nombre": datos.get("name"),
        "clasificacion": clasificacion,
        "inicio": inicio.isoformat(),
        "fin": fin.isoformat(),
        "momentos_evaluados": [
            momento.isoformat()
            for momento in momentos
        ],
        "infracciones": infracciones,
        "advertencias": sorted(advertencias)
    }


# ==========================================
# VALIDAR TODAS LAS ARISTAS
# ==========================================

def validar_aristas_recorrido(
    estimacion,
    camion_id,
    cajas,
    es_feriado=False
):

    grafo = cargar_grafo()

    configuracion = cargar_configuracion()

    resultados = []

    infracciones = []

    contador_advertencias = Counter()

    for detalle in estimacion["detalle_aristas"]:

        resultado = validar_arista_recorrido(
            detalle,
            camion_id,
            cajas,
            grafo,
            configuracion,
            es_feriado
        )

        resultados.append(resultado)

        contador_advertencias.update(
            resultado["advertencias"]
        )

        for infraccion in resultado["infracciones"]:

            infracciones.append({
                "origen": resultado["origen"],
                "destino": resultado["destino"],
                "clave": resultado["clave"],
                "nombre": resultado["nombre"],
                **infraccion
            })

    aristas_infractoras = sum(
        not resultado["permitido"]
        for resultado in resultados
    )

    return {
        "permitido": not infracciones,
        "total_aristas": len(resultados),
        "aristas_sin_infracciones_detectadas": (
            len(resultados) - aristas_infractoras
        ),
        "aristas_con_infracciones": aristas_infractoras,
        "total_infracciones": len(infracciones),
        "infracciones": infracciones,
        "advertencias": dict(contador_advertencias),
        "detalle_validacion": resultados,
        "zonas_geograficas_verificadas": False,
        "pendientes_verificadas": False
    }


# ==========================================
# VALIDAR RECORRIDO Y ENTREGA
# ==========================================

def validar_recorrido(
    id_origen,
    id_destino,
    camion_id,
    momento_salida,
    cajas,
    es_feriado=False
):

    if not isinstance(momento_salida, datetime):

        raise TypeError(
            "La hora de salida debe ser datetime."
        )

    if momento_salida.tzinfo is not None:

        raise ValueError(
            "Utilice fecha y hora local."
        )

    id_origen = str(id_origen).strip().upper()

    id_destino = str(id_destino).strip().upper()

    camion_id = str(camion_id).strip().upper()

    zona_origen = clasificar_mercado(id_origen)

    zona_destino = clasificar_mercado(id_destino)

    capacidad = validar_capacidad(
        camion_id,
        cajas
    )

    resultado = {
        "id_origen": id_origen,
        "id_destino": id_destino,
        "camion": camion_id,
        "cajas": cajas,
        "zona_origen": zona_origen,
        "zona_destino": zona_destino,
        "hora_salida": momento_salida.isoformat(),
        "es_feriado": es_feriado,
        "capacidad": capacidad,
        "ruta_disponible": None,
        "estimacion": None,
        "validacion_aristas": None,
        "ingreso_origen": None,
        "ingreso_destino": None,
        "descarga": None,
        "motivos": [],
        "normativa_ficticia": True,
        "cumplimiento_integral_verificado": False,
        "zonas_geograficas_verificadas": False,
        "pendientes_verificadas": False,
        "incluye_retorno_planta": False,
        "incluye_espera": False,
        "cadena_frio_integral_verificada": False,
        "jornada_acumulada_verificada": False
    }

    # Detener el proceso si la carga es incompatible.

    if not capacidad["permitido"]:

        resultado["estado"] = "NO_FACTIBLE"

        resultado["motivos"].extend(
            capacidad["motivos"]
        )

        return resultado

    # Evitar registrar una entrega ficticia
    # entre el mismo mercado.

    if id_origen == id_destino:

        raise ValueError(
            "El origen y destino de una entrega "
            "deben ser diferentes."
        )

    # Evaluar el mercado de origen.

    ingreso_origen = evaluar_ingreso(
        camion_id,
        zona_origen,
        momento_salida,
        cajas,
        es_feriado=es_feriado
    )

    resultado["ingreso_origen"] = ingreso_origen

    # Calcular ruta y estimar tiempos.

    try:

        estimacion = estimar_tiempo_mercados(
            id_origen,
            id_destino,
            camion_id,
            momento_salida
        )

    except nx.NetworkXNoPath:

        resultado["ruta_disponible"] = False

        resultado["estado"] = "NO_FACTIBLE"

        resultado["motivos"].append(
            "No existe una ruta disponible."
        )

        return resultado

    except ValueError as error:

        if str(error).startswith(
            "No existe una ruta entre los mercados"
        ):

            resultado["ruta_disponible"] = False

            resultado["estado"] = "NO_FACTIBLE"

            resultado["motivos"].append(str(error))

            return resultado

        raise

    resultado["ruta_disponible"] = True

    resultado["estimacion"] = estimacion

    llegada = datetime.fromisoformat(
        estimacion["hora_llegada_estimada"]
    )

    # Validacion dinamica durante la circulacion.

    validacion_aristas = validar_aristas_recorrido(
        estimacion,
        camion_id,
        cajas,
        es_feriado
    )

    resultado["validacion_aristas"] = (
        validacion_aristas
    )

    # Evaluar el ingreso al mercado de destino.

    ingreso_destino = evaluar_ingreso(
        camion_id,
        zona_destino,
        llegada,
        cajas,
        es_feriado=es_feriado
    )

    resultado["ingreso_destino"] = ingreso_destino

    # Evaluar descarga inmediata.

    descarga = evaluar_descarga(
        camion_id,
        id_destino,
        llegada,
        cajas
    )

    resultado["descarga"] = descarga

    fin_descarga = datetime.fromisoformat(
        descarga["fin"]
    )

    duracion_total = (
        fin_descarga - momento_salida
    ).total_seconds() / 60

    resultado["hora_llegada_estimada"] = (
        llegada.isoformat()
    )

    resultado["hora_fin_descarga_estimada"] = (
        fin_descarga.isoformat()
    )

    resultado["distancia_km"] = (
        estimacion["distancia_km"]
    )

    resultado["tiempo_circulacion_minutos"] = (
        estimacion["duracion_minutos"]
    )

    resultado["tiempo_descarga_minutos"] = (
        descarga["duracion_minutos"]
    )

    resultado["tiempo_total_hasta_entrega_minutos"] = (
        duracion_total
    )

    # Consolidar motivos de incumplimiento.

    for motivo in ingreso_origen["motivos"]:

        resultado["motivos"].append(
            f"Origen: {motivo}"
        )

    if not validacion_aristas["permitido"]:

        resultado["motivos"].append(
            "Se detectaron restricciones "
            "durante la circulacion."
        )

    for motivo in ingreso_destino["motivos"]:

        resultado["motivos"].append(
            f"Destino: {motivo}"
        )

    for motivo in descarga["motivos"]:

        resultado["motivos"].append(
            f"Descarga: {motivo}"
        )

    if resultado["motivos"]:

        resultado["estado"] = "NO_FACTIBLE"

    else:

        resultado["estado"] = (
            "FACTIBLE_PROVISIONAL"
        )

    return resultado


# ==========================================
# MOSTRAR RESULTADOS
# ==========================================

def mostrar_validacion(resultado):

    print("\n===== VALIDACION DE RECORRIDO =====")

    print("Origen:", resultado["id_origen"])

    print("Destino:", resultado["id_destino"])

    print("Camion:", resultado["camion"])

    print("Cajas:", resultado["cajas"])

    print("Zona origen:", resultado["zona_origen"])

    print("Zona destino:", resultado["zona_destino"])

    print("Estado:", resultado["estado"])

    capacidad = resultado["capacidad"]

    print("\n===== CAPACIDAD =====")

    print("Permitido:", capacidad["permitido"])

    print(
        "Capacidad maxima:",
        capacidad["capacidad_cajas"]
    )

    print(
        "Peso de carga:",
        capacidad["peso_carga_kg"],
        "kg"
    )

    print(
        f"Ocupacion: "
        f"{capacidad['porcentaje_ocupacion']:.2f}%"
    )

    print("\nRuta disponible:", resultado["ruta_disponible"])

    if resultado["estimacion"] is not None:

        print("\n===== TIEMPOS Y DISTANCIA =====")

        print(
            "Salida:",
            resultado["hora_salida"]
        )

        print(
            "Llegada estimada:",
            resultado["hora_llegada_estimada"]
        )

        print(
            "Fin descarga estimado:",
            resultado["hora_fin_descarga_estimada"]
        )

        print(
            f"Distancia: "
            f"{resultado['distancia_km']:.3f} km"
        )

        print(
            f"Circulacion: "
            f"{resultado['tiempo_circulacion_minutos']:.2f} min"
        )

        print(
            f"Descarga: "
            f"{resultado['tiempo_descarga_minutos']:.2f} min"
        )

        print(
            f"Total hasta entrega: "
            f"{resultado['tiempo_total_hasta_entrega_minutos']:.2f} min"
        )

        aristas = resultado["validacion_aristas"]

        print("\n===== VALIDACION DINAMICA =====")

        print(
            "Aristas evaluadas:",
            aristas["total_aristas"]
        )

        print(
            "Aristas sin infracciones detectadas:",
            aristas["aristas_sin_infracciones_detectadas"]
        )

        print(
            "Aristas con infracciones:",
            aristas["aristas_con_infracciones"]
        )

        print(
            "Total de infracciones:",
            aristas["total_infracciones"]
        )

        if aristas["infracciones"]:

            print("\nPrimeras infracciones detectadas:")

            print(json.dumps(
                aristas["infracciones"][:5],
                indent=4,
                ensure_ascii=False
            ))

        print("\nAdvertencias:")

        print(json.dumps(
            aristas["advertencias"],
            indent=4,
            ensure_ascii=False
        ))

        print("\n===== INGRESO Y DESCARGA =====")

        print(
            "Origen permitido:",
            resultado["ingreso_origen"]["permitido"]
        )

        print(
            "Destino permitido:",
            resultado["ingreso_destino"]["permitido"]
        )

        print(
            "Descarga permitida:",
            resultado["descarga"]["permitido"]
        )

    print("\n===== MOTIVOS =====")

    if resultado["motivos"]:

        for motivo in resultado["motivos"]:

            print("-", motivo)

    else:

        print(
            "No se detectaron infracciones "
            "en las reglas evaluadas."
        )

    print("\n===== LIMITACIONES =====")

    print("Normativa ficticia: True")

    print("Cumplimiento integral verificado: False")

    print("Zonas geograficas verificadas: False")

    print("Pendientes verificadas: False")

    print("Incluye retorno a planta: False")

    print("Incluye tiempo de espera: False")

    print("Cadena de frio integral verificada: False")

    print("Jornada acumulada verificada: False")


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print("===== VALIDADOR DE RECORRIDOS LOGIANDES =====")

    while True:

        print("\n1. Validar recorrido y entrega")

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

            cajas = int(input(
                "Cantidad de cajas: "
            ))

            feriado = input(
                "Es feriado? (S/N): "
            ).strip().upper()

            if feriado not in ("S", "N"):

                raise ValueError(
                    "Debe responder S o N."
                )

            salida = datetime.strptime(
                f"{fecha} {hora}",
                "%Y-%m-%d %H:%M"
            )

            resultado = validar_recorrido(
                origen,
                destino,
                camion,
                salida,
                cajas,
                es_feriado=(feriado == "S")
            )

            mostrar_validacion(resultado)

        except (
            ValueError,
            TypeError,
            KeyError,
            FileNotFoundError,
            nx.NetworkXException
        ) as error:

            print(f"\nError: {error}")


if __name__ == "__main__":

    main()
     