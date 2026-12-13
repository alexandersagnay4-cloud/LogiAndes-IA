
import json

from pathlib import Path
from collections import Counter
from functools import lru_cache

from herramientas.localizador_mercados import localizar_mercados


BASE_DIR = Path(__file__).resolve().parent.parent

ARCHIVO_ZONAS = (
    BASE_DIR
    / "configuracion"
    / "zonas_logisticas.json"
)


@lru_cache(maxsize=1)
def cargar_configuracion_zonas():

    if not ARCHIVO_ZONAS.exists():

        raise FileNotFoundError(
            f"No se encontro el archivo: {ARCHIVO_ZONAS}"
        )

    with open(
        ARCHIVO_ZONAS,
        "r",
        encoding="utf-8-sig"
    ) as archivo:

        configuracion = json.load(archivo)

    zonas = configuracion["zonas"]

    if set(zonas) != {"A", "B", "C"}:

        raise ValueError(
            "La configuracion debe contener las zonas A, B y C."
        )

    zona_defecto = configuracion[
        "zona_mercados_por_defecto"
    ]

    if zona_defecto not in zonas:

        raise ValueError(
            "La zona por defecto no es valida."
        )

    identificadores = set()

    for zona, datos in zonas.items():

        for campo in (
            "velocidad_kmh",
            "velocidad_pico_kmh"
        ):

            velocidad = datos[campo]

            if not isinstance(velocidad, (int, float)) \
                    or velocidad <= 0:

                raise ValueError(
                    f"Velocidad invalida en zona {zona}."
                )

        for identificador in datos["mercados"]:

            identificador = identificador.strip().upper()

            if identificador in identificadores:

                raise ValueError(
                    f"Mercado duplicado en zonas: "
                    f"{identificador}"
                )

            identificadores.add(identificador)

    return configuracion


@lru_cache(maxsize=1)
def obtener_indice_mercados():

    mercados = localizar_mercados()

    indice = {}

    for mercado in mercados:

        identificador = mercado["id"].strip().upper()

        if identificador in indice:

            raise ValueError(
                f"Identificador duplicado: {identificador}"
            )

        indice[identificador] = mercado

    if not indice:

        raise ValueError(
            "No se encontraron mercados."
        )

    configuracion = cargar_configuracion_zonas()

    for zona, datos in configuracion["zonas"].items():

        for identificador in datos["mercados"]:

            identificador = identificador.strip().upper()

            if identificador not in indice:

                raise ValueError(
                    f"Mercado inexistente en zona {zona}: "
                    f"{identificador}"
                )

    return indice


def clasificar_mercado(identificador):

    identificador = str(
        identificador
    ).strip().upper()

    indice = obtener_indice_mercados()

    if identificador not in indice:

        raise ValueError(
            f"Mercado no encontrado: {identificador}"
        )

    configuracion = cargar_configuracion_zonas()

    for zona, datos in configuracion["zonas"].items():

        identificadores = {
            valor.strip().upper()
            for valor in datos["mercados"]
        }

        if identificador in identificadores:

            return zona

    return configuracion[
        "zona_mercados_por_defecto"
    ]


def obtener_velocidad_zona(zona, hora_pico=False):

    zona = str(zona).strip().upper()

    configuracion = cargar_configuracion_zonas()

    zonas = configuracion["zonas"]

    if zona not in zonas:

        raise ValueError(
            f"Zona no valida: {zona}"
        )

    datos = zonas[zona]

    if hora_pico:

        return float(
            datos["velocidad_pico_kmh"]
        )

    return float(
        datos["velocidad_kmh"]
    )


def obtener_informacion_mercado(identificador):

    identificador = str(
        identificador
    ).strip().upper()

    zona = clasificar_mercado(identificador)

    indice = obtener_indice_mercados()

    mercado = indice[identificador].copy()

    configuracion = cargar_configuracion_zonas()

    datos_zona = configuracion["zonas"][zona]

    mercado["zona"] = zona

    mercado["nombre_zona"] = datos_zona["nombre"]

    mercado["velocidad_kmh"] = obtener_velocidad_zona(
        zona
    )

    mercado["velocidad_pico_kmh"] = obtener_velocidad_zona(
        zona,
        hora_pico=True
    )

    mercado["restriccion_placa"] = datos_zona[
        "restriccion_placa"
    ]

    mercado["clasificacion_explicita"] = (
        identificador in {
            valor.strip().upper()
            for valor in datos_zona["mercados"]
        }
    )

    return mercado


def clasificar_todos_mercados():

    indice = obtener_indice_mercados()

    resultados = []

    for identificador in sorted(indice):

        mercado = obtener_informacion_mercado(
            identificador
        )

        resultados.append(mercado)

    return resultados


def main():

    print("===== CLASIFICADOR DE ZONAS LOGIANDES =====")

    mercados = clasificar_todos_mercados()

    conteo = Counter(
        mercado["zona"]
        for mercado in mercados
    )

    print("\n===== RESUMEN GENERAL =====")

    print(f"Total mercados: {len(mercados)}")

    for zona in ("A", "B", "C"):

        print(
            f"Zona {zona}: "
            f"{conteo.get(zona, 0)} mercados"
        )

    print("\n===== MERCADOS CLASIFICADOS =====")

    for zona in ("A", "B", "C"):

        print(f"\n--- ZONA {zona} ---")

        for mercado in mercados:

            if mercado["zona"] == zona:

                origen = (
                    "Explicita"
                    if mercado["clasificacion_explicita"]
                    else "Por defecto"
                )

                print(
                    f"{mercado['id']} | "
                    f"{mercado['nombre']} | "
                    f"{mercado['velocidad_kmh']} km/h | "
                    f"{origen}"
                )

    print("\n===== VALIDACION =====")

    print(
        "Total clasificado:",
        sum(conteo.values())
    )

    print(
        "Clasificacion completa:",
        sum(conteo.values()) == len(mercados)
    )

    print(
        "\nNota: la clasificacion corresponde "
        "a mercados, no a todos los tramos viales."
    )

    print("\n===== CLASIFICACION COMPLETADA =====")


if __name__ == "__main__":

    main()
  