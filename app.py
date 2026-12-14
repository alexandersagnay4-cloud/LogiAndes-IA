import json
import re

from herramientas.flujo_multimodal import (
    iniciar_flujo_multimodal
)  
from agentes.agente_normativa import consultar_normativa
from agentes.agente_accion import (
    registrar_despacho, consultar_registros, validar_datos_obligatorios,
    generar_huella_plan
)
from orquestador_inteligente import iniciar_consola_inteligente
import webbrowser

from datetime import datetime
from pathlib import Path

from orquestador import (
    consultar_mercados,
    ejecutar_planificacion,
    resumir_plan,
    explicar_plan_con_ia
)


def mostrar_menu():

    print("\n" + "=" * 55)
    print("                 LOGIANDES-IA")
    print("       SISTEMA DE PLANIFICACION LOGISTICA")
    print("=" * 55)

    print("1. Asistente inteligente conversacional")
    print("2. Consultar mercados")
    print("3. Consultar normativa")
    print("4. Planificar despachos manualmente")
    print("5. Ejecutar demostracion del sistema")
    print("6. Consultar ultimo plan")
    print("7. Analizar ultimo plan con Gemini")
    print("8. Abrir mapa interactivo")
    print("9. Registrar despacho con confirmacion")
    print("10. Consultar historial de despachos")
    print("11. Planificar despacho desde una imagen")
    print("12. Salir")
    print("=" * 55)


def leer_entero(mensaje, minimo=1, maximo=None):

    while True:

        try:

            valor = int(input(mensaje))

            if valor >= minimo and (maximo is None or valor <= maximo):
                return valor

            print(f"Ingrese un valor desde {minimo}" + (f" hasta {maximo}." if maximo is not None else "."))

        except ValueError:

            print("Ingrese un numero entero valido.")


def leer_texto(mensaje):
    while True:
        valor = input(mensaje).strip()
        if valor:
            return valor
        print("Este campo es obligatorio.")


def ingresar_pedidos():

    pedidos = []

    cantidad = leer_entero(
        "Cantidad de pedidos: "
    )

    for i in range(cantidad):

        print(f"\n--- PEDIDO {i + 1} ---")

        while True:
            mercado = input("ID del mercado (MER-XXX): ").strip().upper()
            if re.fullmatch(r"MER-\d{3}", mercado):
                break
            print("Ingrese un identificador con formato MER-XXX.")

        cajas = leer_entero("Cantidad de cajas: ", maximo=200)
        producto = leer_texto("Producto: ")
        comerciante = leer_texto("Comerciante: ")
        while True:
            prioridad = input("Pedido urgente (s/n): ").strip().lower()
            if prioridad in ("s", "n"):
                break
            print("Responda s o n.")
        urgente = prioridad == "s"

        pedidos.append({
            "id": f"PED-{i + 1:03d}",
            "mercado": mercado,
            "cajas": cajas,
            "producto": producto,
            "comerciante": comerciante,
            "urgente": urgente
        })

    return pedidos


def ingresar_fecha():

    while True:

        try:

            texto = input(
                "Fecha y hora de salida "
                "(AAAA-MM-DD HH:MM): "
            ).strip()

            texto = " ".join(texto.split())

            return datetime.strptime(
                texto,
                "%Y-%m-%d %H:%M"
            )

        except ValueError:

            print("Formato de fecha incorrecto.")
            print("Ejemplo: 2026-12-14 05:30")   


def mostrar_plan(plan):

    resumen = resumir_plan(plan)

    print("\n" + "=" * 55)
    print("             RESULTADO DEL DESPACHO")
    print("=" * 55)

    print("Estado:", resumen["estado"])
    print("Fecha:", resumen["fecha"])
    print("Viajes:", resumen["cantidad_viajes"])
    print("Cajas solicitadas:", resumen["cajas_solicitadas"])
    print("Cajas asignadas:", resumen["cajas_asignadas"])
    print("Cajas pendientes:", resumen["cajas_pendientes"])
    print("Distancia:", resumen["distancia_total_km"], "km")
    print("Costo total: USD", resumen["costo_total_usd"])

    for viaje in resumen["viajes"]:

        print("\n" + "-" * 45)

        print("Viaje:", viaje["viaje"])
        print("Camion:", viaje["camion"])
        print("Placa:", viaje["placa"])
        print("Cajas:", viaje["cajas"])
        print("Ocupacion:", viaje["ocupacion"], "%")
        print("Distancia:", round(viaje["distancia_km"], 2), "km")
        print("Costo: USD", viaje["costo_usd"])

        print("\nOrden de entregas:")

        for i, entrega in enumerate(
            viaje["entregas"], 1
        ):

            print(
                f"{i}. {entrega['mercado']} | "
                f"{entrega['cajas']} cajas | "
                f"Llegada: {entrega['llegada'][:19]}"
            )

        print("Retorno:", viaje["retorno"][:19])

        print(
            "Cadena de frio:",
            "Valida"
            if viaje["cadena_frio"]["permitido"]
            else "Excedida"
        )

        print(
            "Jornada laboral:",
            "Valida"
            if viaje["jornada"]["permitido"]
            else "Excedida"
        )

    if resumen["pedidos_pendientes"]:

        print("\nPEDIDOS PENDIENTES")

        for pedido in resumen["pedidos_pendientes"]:

            print(
                pedido["mercado"],
                pedido["cajas"],
                "cajas"
            )

    print("\nADVERTENCIA:")
    print("Normativa ficticia y factibilidad provisional.")
    print("Horarios comerciales no verificados.")


def cargar_ultimo_plan():

    archivo = (
        Path(__file__).resolve().parent
        / "resultados"
        / "plan_despachos.json"
    )

    if not archivo.exists():

        print("Todavia no existe un plan guardado.")

        return None

    with open(archivo, encoding="utf-8") as contenido:

        return json.load(contenido)


def demostracion():

    pedidos = [
        {
            "mercado": "MER-012",
            "cajas": 80,
            "urgente": True
        },
        {
            "mercado": "MER-024",
            "cajas": 60
        },
        {
            "mercado": "MER-023",
            "cajas": 90
        }
    ]

    salida = datetime(2026, 12, 14, 5, 30)

    return ejecutar_planificacion(
        pedidos,
        salida
    )


def registrar_desde_menu():
    plan = cargar_ultimo_plan()
    if plan is None:
        return
    mostrar_plan(plan)
    conductor = input("Nombre y apellido del conductor: ").strip()
    errores = validar_datos_obligatorios(plan, conductor)
    if errores:
        print("Registro rechazado:\n- " + "\n- ".join(errores))
        return
    huella = generar_huella_plan(plan)
    print("Conductor:", conductor)
    print("Se registrara un plan provisional, no una entrega fisica.")
    if input("Escriba CONFIRMAR para registrar: ").strip() != "CONFIRMAR":
        print("Registro cancelado. No se guardaron datos.")
        return
    actual = cargar_ultimo_plan()
    if actual is None or generar_huella_plan(actual) != huella:
        print("El plan cambio. Revise el nuevo plan antes de confirmar.")
        return
    print(registrar_despacho.invoke({"confirmacion": True, "conductor": conductor}))


def main():

    while True:

        mostrar_menu()

        opcion = input(
            "Seleccione una opcion: "
        ).strip()

        try:

            if opcion == "1":
                iniciar_consola_inteligente()

            elif opcion == "2":

                consulta = input(
                    "Consulta sobre mercados: "
                )

                print("\nConsultando inteligencia artificial...")

                print(consultar_mercados(consulta))

            elif opcion == "3":
                print(consultar_normativa(leer_texto("Consulta sobre normativa: ")))

            elif opcion == "4":

                pedidos = ingresar_pedidos()
                salida = ingresar_fecha()

                print("\nCalculando plan logistico...")

                resultado = ejecutar_planificacion(
                    pedidos,
                    salida
                )

                mostrar_plan(resultado["plan"])

                print("\nMapa:", resultado["archivo_mapa"])
                print("JSON:", resultado["archivo_json"])

            elif opcion == "5":

                print("\nEjecutando demostracion...")

                resultado = demostracion()

                mostrar_plan(resultado["plan"])

                print("\nMapa:", resultado["archivo_mapa"])
                print("JSON:", resultado["archivo_json"])

            elif opcion == "6":

                plan = cargar_ultimo_plan()

                if plan is not None:
                    mostrar_plan(plan)

            elif opcion == "7":

                plan = cargar_ultimo_plan()

                if plan is not None:

                    print("\nAnalizando plan con Gemini...")

                    print(explicar_plan_con_ia(plan))

            elif opcion == "8":

                mapa = (
                    Path(__file__).resolve().parent
                    / "resultados"
                    / "mapa_despachos.html"
                )

                if mapa.exists():

                    webbrowser.open(mapa.as_uri())

                    print("Mapa abierto en el navegador.")

                else:

                    print("Primero genere un despacho.")

            elif opcion == "9":
                registrar_desde_menu()

            elif opcion == "10":
                print(consultar_registros.invoke({}))

            elif opcion == "11":

                resultado = iniciar_flujo_multimodal()

                if resultado is not None:

                    mostrar_plan(resultado["plan"])

                    print(
                        "\nMapa:",
                        resultado["archivo_mapa"]
                    )

                    print(
                        "JSON:",
                        resultado["archivo_json"]
                    )

            elif opcion == "12":

                print("Gracias por utilizar LogiAndes-IA.")

                break

            else:

                print("Opcion no valida.")

        except Exception as error:

            print(f"\nError: {error}")

        input("\nPresione ENTER para continuar...")


if __name__ == "__main__":
    main()
