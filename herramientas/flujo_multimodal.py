
import json
import re

from datetime import datetime

from agentes.agente_multimodal import (
    interpretar_imagen,
    guardar_extraccion,
    validar_pedido_extraido
)

from herramientas.estructurador_mercados import (
    estructurar_mercados
)

from herramientas.recuperador_mercados import (
    normalizar_texto
)

from herramientas.herramientas_agente import (
    PedidoLogistico
)

from orquestador import ejecutar_planificacion


# Resolver mercados mediante el catalogo real

def resolver_mercado(nombre):

    if not isinstance(nombre, str) or not nombre.strip():
        raise ValueError("El mercado es obligatorio.")

    consulta = normalizar_texto(nombre)

    documentos = estructurar_mercados()

    coincidencias = {}

    for documento in documentos:

        metadata = documento.metadata

        identificador = metadata["id"]
        nombre_oficial = metadata["nombre"]

        nombre_normalizado = normalizar_texto(
            nombre_oficial
        )

        nombre_corto = re.sub(
            r"^mercado\s+",
            "",
            nombre_normalizado
        )

        consulta_corta = re.sub(
            r"^mercado\s+",
            "",
            consulta
        )

        if (
            consulta == identificador.lower()
            or consulta == nombre_normalizado
            or consulta_corta == nombre_corto
        ):

            coincidencias[identificador] = {
                "id": identificador,
                "nombre": nombre_oficial,
                "direccion": metadata.get("direccion")
            }

    if not coincidencias:

        raise ValueError(
            f"Mercado no encontrado: {nombre}. "
            "Ingrese el identificador exacto."
        )

    if len(coincidencias) > 1:

        raise ValueError(
            "Mercado ambiguo. Opciones: "
            + ", ".join(coincidencias)
        )

    return next(iter(coincidencias.values()))


# Normalizar fecha limite

def normalizar_hora_limite(valor):

    if valor is None:
        return None

    if not isinstance(valor, str):
        raise ValueError("Fecha limite invalida.")

    valor = " ".join(valor.split())

    if not valor:
        return None

    formatos = (
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M",
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M"
    )

    for formato in formatos:

        try:

            fecha = datetime.strptime(
                valor,
                formato
            )

            return fecha.strftime(
                "%Y-%m-%d %H:%M"
            )

        except ValueError:
            continue

    raise ValueError(
        f"Fecha limite no reconocida: {valor}. "
        "Utilice AAAA-MM-DD HH:MM."
    )


# Preparar pedido para el CVRP

def preparar_pedido_multimodal(
    pedido,
    fecha_salida,
    indice=1
):

    errores = validar_pedido_extraido(pedido)

    if errores:

        raise ValueError(
            "; ".join(errores)
        )

    mercado = resolver_mercado(
        pedido["mercado"]
    )

    hora_limite = normalizar_hora_limite(
        pedido.get("hora_limite")
    )

    if hora_limite is not None:

        limite = datetime.strptime(
            hora_limite,
            "%Y-%m-%d %H:%M"
        )

        if limite <= fecha_salida:

            raise ValueError(
                "La hora limite debe ser posterior "
                "a la salida del camion."
            )

    datos = PedidoLogistico(
        mercado=mercado["id"],
        cajas=pedido["cajas"],
        producto=pedido["producto"].strip(),
        comerciante=pedido["comerciante"].strip(),
        urgente=pedido["urgente"],
        hora_limite=hora_limite
    ).model_dump()

    datos["id"] = f"PED-{indice:03d}"

    return datos


# Mostrar informacion extraida

def mostrar_pedido(pedido):

    print("Mercado:", pedido.get("mercado"))
    print("Cajas:", pedido.get("cajas"))
    print("Producto:", pedido.get("producto"))
    print("Comerciante:", pedido.get("comerciante"))

    urgente = pedido.get("urgente")

    if urgente is None:
        prioridad = "Sin confirmar"
    else:
        prioridad = "Si" if urgente else "No"

    print("Urgente:", prioridad)

    print(
        "Hora limite:",
        pedido.get("hora_limite")
        or "No especificada"
    )


# Permitir correcciones manuales

def editar_pedido(pedido):

    datos = dict(pedido)

    print("\nPresione ENTER para conservar el valor.")
    print("Escriba CANCELAR para cancelar el proceso.")

    def leer_campo(mensaje):

        valor = input(mensaje).strip()

        if valor.upper() == "CANCELAR":
            raise InterruptedError(
                "Proceso cancelado por el usuario."
            )

        return valor

    for campo in (
        "mercado",
        "producto",
        "comerciante"
    ):

        actual = datos.get(campo)

        valor = leer_campo(
            f"{campo.capitalize()} [{actual}]: "
        )

        if valor:
            datos[campo] = valor

    while True:

        valor = leer_campo(
            f"Cajas [{datos.get('cajas')}]: "
        )

        if not valor:
            break

        try:

            cajas = int(valor)

            if not 1 <= cajas <= 200:
                raise ValueError

            datos["cajas"] = cajas

            break

        except ValueError:

            print(
                "Ingrese un entero entre 1 y 200."
            )

    while True:

        valor = leer_campo(
            "Urgente (s/n, ENTER para conservar): "
        ).lower()

        if not valor:
            break

        if valor in ("s", "n"):

            datos["urgente"] = valor == "s"

            break

        print("Responda s o n.")

    while True:

        valor = leer_campo(
            "Hora limite "
            f"[{datos.get('hora_limite')}]: "
        )

        if not valor:
            break

        if valor.upper() == "NINGUNA":

            datos["hora_limite"] = None

            break

        try:

            datos["hora_limite"] = (
                normalizar_hora_limite(valor)
            )

            break

        except ValueError as error:

            print(error)

    return datos


# Solicitar fecha de salida

def solicitar_fecha_salida():

    while True:

        texto = input(
            "\nFecha y hora de salida "
            "(AAAA-MM-DD HH:MM): "
        ).strip()

        if texto.upper() == "CANCELAR":
            raise InterruptedError(
                "Proceso cancelado por el usuario."
            )

        try:

            return datetime.strptime(
                texto,
                "%Y-%m-%d %H:%M"
            )

        except ValueError:

            print("Formato de fecha incorrecto.")


# Seleccionar camion


# Seleccionar camion

def solicitar_camion():

    print("\nCAMIONES DISPONIBLES")
    print("LA-01 - Capacidad: 200 cajas")
    print("LA-02 - Capacidad: 200 cajas")
    print("LA-03 - Capacidad: 120 cajas")
    print("ENTER - Seleccion automatica")
    print("CANCELAR - Cancelar proceso")

    while True:

        camion = input(
            "Camion solicitado: "
        ).strip().upper()

        if camion == "CANCELAR":
            raise InterruptedError(
                "Proceso cancelado por el usuario."
            )

        if not camion:
            return None

        # Normalizar identificadores sin guion
        equivalencias = {
            "LA01": "LA-01",
            "LA02": "LA-02",
            "LA03": "LA-03"
        }

        camion = equivalencias.get(
            camion,
            camion
        )

        if camion in ("LA-01", "LA-02", "LA-03"):
            return camion

        print("Identificador de camion invalido.")
        print("Utilice LA-01, LA-02 o LA-03.")
 

# Flujo principal multimodal

def iniciar_flujo_multimodal():

    print("\n===== PLANIFICACION MULTIMODAL =====")

    ruta = input(
        "Ruta de la imagen: "
    ).strip().strip('"')

    if not ruta or ruta.upper() == "CANCELAR":

        print("Proceso cancelado.")

        return None

    print("\nInterpretando imagen con Gemini...")

    extraccion = interpretar_imagen(ruta)

    guardar_extraccion(extraccion)

    print("\nEstado:", extraccion["estado"])
    print("Tokens:", extraccion["tokens"])

    if not extraccion["es_pedido"]:

        print("La imagen no contiene pedidos.")

        return None

    if not extraccion["pedidos"]:

        print("No se detectaron pedidos.")

        return None

    for observacion in extraccion["observaciones"]:

        print("Observacion:", observacion)

    salida = solicitar_fecha_salida()

    pedidos_confirmables = []

    for indice, original in enumerate(
        extraccion["pedidos"], 1
    ):

        pedido = dict(original)

        while True:

            print(f"\n--- PEDIDO {indice} ---")

            mostrar_pedido(pedido)

            try:

                preparado = preparar_pedido_multimodal(
                    pedido,
                    salida,
                    indice
                )

                print(
                    "Mercado identificado:",
                    preparado["mercado"]
                )

                print(
                    "Hora limite normalizada:",
                    preparado["hora_limite"]
                )

                valido = True

            except ValueError as error:

                print("Validacion:", error)

                valido = False

            print("\n1. Aceptar datos")
            print("2. Corregir datos")
            print("3. Cancelar proceso")

            opcion = input(
                "Seleccione una opcion: "
            ).strip()

            if opcion == "1":

                if not valido:

                    print(
                        "Debe corregir los datos "
                        "antes de continuar."
                    )

                    continue

                pedidos_confirmables.append(
                    preparado
                )

                break

            elif opcion == "2":

                pedido = editar_pedido(pedido)

            elif opcion == "3":

                print("Proceso cancelado.")

                return None

            else:

                print("Opcion invalida.")

    camion = solicitar_camion()

    print("\n===== REVISION FINAL =====")

    print(
        json.dumps(
            pedidos_confirmables,
            indent=4,
            ensure_ascii=False
        )
    )

    print("Salida:", salida)

    print(
        "Camion:",
        camion or "Seleccion automatica"
    )

    print(
        "\nSe generara un plan logistico provisional."
    )

    print(
        "No se registrara automaticamente "
        "ningun despacho."
    )

    confirmacion = input(
        "Escriba CONFIRMAR para planificar: "
    ).strip()

    if confirmacion != "CONFIRMAR":

        print(
            "Planificacion cancelada. "
            "No se genero un nuevo despacho."
        )

        return None

    print("\nCalculando plan logistico CVRP...")

    resultado = ejecutar_planificacion(
        pedidos_confirmables,
        salida,
        camion_id=camion
    )

    return resultado


# Prueba independiente

if __name__ == "__main__":

    try:

        resultado = iniciar_flujo_multimodal()

        if resultado is not None:

            print("\nPlan generado correctamente.")

            print("JSON:", resultado["archivo_json"])

            print("Mapa:", resultado["archivo_mapa"])

    except InterruptedError as error:

        print(error)

    except Exception as error:

        print(f"\nError multimodal: {error}")
  