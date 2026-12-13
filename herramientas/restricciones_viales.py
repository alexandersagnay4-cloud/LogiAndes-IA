
import json

from pathlib import Path
from datetime import datetime, timedelta
from functools import lru_cache

from herramientas.clasificador_zonas import clasificar_mercado


BASE_DIR = Path(__file__).resolve().parent.parent

ARCHIVO_RESTRICCIONES = (
    BASE_DIR
    / "configuracion"
    / "restricciones_logisticas.json"
)


@lru_cache(maxsize=1)
def cargar_restricciones():

    if not ARCHIVO_RESTRICCIONES.exists():

        raise FileNotFoundError(
            f"No se encontro: {ARCHIVO_RESTRICCIONES}"
        )

    with open(
        ARCHIVO_RESTRICCIONES,
        "r",
        encoding="utf-8-sig"
    ) as archivo:

        return json.load(archivo)


def obtener_camion(identificador):

    identificador = str(
        identificador
    ).strip().upper()

    flota = cargar_restricciones()["flota"]

    if identificador not in flota:

        raise ValueError(
            f"Camion no encontrado: {identificador}"
        )

    camion = flota[identificador].copy()

    camion["id"] = identificador

    return camion


def convertir_hora(hora):

    return datetime.strptime(
        hora,
        "%H:%M"
    ).time()


def dentro_de_horarios(momento, horarios):

    hora_actual = momento.time()

    for inicio, fin in horarios:

        inicio = convertir_hora(inicio)
        fin = convertir_hora(fin)

        if inicio <= hora_actual < fin:

            return True

    return False


def intervalo_dentro_de_horarios(
    inicio,
    fin,
    horarios
):

    for hora_inicio, hora_fin in horarios:

        limite_inicio = datetime.combine(
            inicio.date(),
            convertir_hora(hora_inicio)
        )

        limite_fin = datetime.combine(
            inicio.date(),
            convertir_hora(hora_fin)
        )

        if limite_inicio <= inicio and fin <= limite_fin:

            return True

    return False


def existe_solapamiento(
    inicio,
    fin,
    horarios
):

    fecha = inicio.date()

    while fecha <= fin.date():

        for hora_inicio, hora_fin in horarios:

            limite_inicio = datetime.combine(
                fecha,
                convertir_hora(hora_inicio)
            )

            limite_fin = datetime.combine(
                fecha,
                convertir_hora(hora_fin)
            )

            if inicio < limite_fin and fin > limite_inicio:

                return True

        fecha += timedelta(days=1)

    return False


def evaluar_pico_y_placa(
    camion_id,
    zona,
    momento,
    es_feriado=False
):

    camion = obtener_camion(camion_id)

    zona = str(zona).strip().upper()

    if zona not in ("A", "B", "C"):

        raise ValueError(
            f"Zona no valida: {zona}"
        )

    if not isinstance(momento, datetime):

        raise TypeError(
            "El momento debe ser datetime."
        )

    reglas = cargar_restricciones()["pico_y_placa"]

    if zona not in reglas["zonas"]:

        return False

    if es_feriado and reglas["excluir_feriados"]:

        return False

    dia = str(momento.weekday())

    terminacion = int(camion["placa"][-1])

    restringidas = reglas["terminaciones"][dia]

    return (
        terminacion in restringidas
        and dentro_de_horarios(
            momento,
            reglas["horarios"]
        )
    )


def evaluar_ingreso(
    camion_id,
    zona,
    momento,
    cajas,
    es_feriado=False,
    permiso_emergencia=False
):

    camion = obtener_camion(camion_id)

    zona = str(zona).strip().upper()

    if zona not in ("A", "B", "C"):

        raise ValueError(
            f"Zona no valida: {zona}"
        )

    if not isinstance(momento, datetime):

        raise TypeError(
            "El momento debe ser datetime."
        )

    if type(cajas) is not int or cajas < 0:

        raise ValueError(
            "Cantidad de cajas no valida."
        )

    motivos = []

    if cajas > camion["capacidad_cajas"]:

        motivos.append(
            "Capacidad del camion excedida."
        )

    if evaluar_pico_y_placa(
        camion_id,
        zona,
        momento,
        es_feriado
    ):

        motivos.append(
            "Restriccion por pico y placa."
        )

    reglas = cargar_restricciones()

    if zona == "A" and not permiso_emergencia:

        zona_a = reglas["zona_a"]

        horario_general = dentro_de_horarios(
            momento,
            zona_a["horarios_generales"]
        )

        excepcion = zona_a["excepcion_livianos"]

        horario_liviano = (
            camion["tipo"] == "liviano"
            and 0 < cajas <= excepcion["maximo_cajas"]
            and dentro_de_horarios(
                momento,
                excepcion["horarios"]
            )
        )

        if not horario_general and not horario_liviano:

            motivos.append(
                "Ingreso fuera del horario "
                "permitido en Zona A."
            )

    return {
        "permitido": len(motivos) == 0,
        "camion": camion_id,
        "zona": zona,
        "momento": momento.isoformat(),
        "motivos": motivos
    }


def calcular_tiempo_descarga(cajas):

    if type(cajas) is not int or cajas <= 0:

        raise ValueError(
            "La cantidad de cajas debe ser positiva."
        )

    return 15 + cajas / 10


def evaluar_descarga(
    camion_id,
    mercado_id,
    inicio,
    cajas,
    permiso_emergencia=False
):

    camion = obtener_camion(camion_id)

    zona = clasificar_mercado(mercado_id)

    if not isinstance(inicio, datetime):

        raise TypeError(
            "El inicio debe ser datetime."
        )

    duracion = calcular_tiempo_descarga(cajas)

    fin = inicio + timedelta(
        minutes=duracion
    )

    motivos = []

    if cajas > camion["capacidad_cajas"]:

        motivos.append(
            "Capacidad del camion excedida."
        )

    reglas = cargar_restricciones()

    if zona == "A" and not permiso_emergencia:

        zona_a = reglas["zona_a"]

        horario_general = intervalo_dentro_de_horarios(
            inicio,
            fin,
            zona_a["horarios_generales"]
        )

        excepcion = zona_a["excepcion_livianos"]

        horario_liviano = (
            camion["tipo"] == "liviano"
            and cajas <= excepcion["maximo_cajas"]
            and intervalo_dentro_de_horarios(
                inicio,
                fin,
                excepcion["horarios"]
            )
        )

        if not horario_general and not horario_liviano:

            motivos.append(
                "La descarga no cabe dentro "
                "del horario permitido en Zona A."
            )

    elif zona == "B":

        horarios = reglas["zona_b"][
            "horarios_prohibidos_descarga"
        ]

        if existe_solapamiento(
            inicio,
            fin,
            horarios
        ):

            motivos.append(
                "Descarga durante horario "
                "prohibido en Zona B."
            )

    return {
        "permitido": len(motivos) == 0,
        "camion": camion_id,
        "mercado": mercado_id,
        "zona": zona,
        "cajas": cajas,
        "inicio": inicio.isoformat(),
        "fin": fin.isoformat(),
        "duracion_minutos": duracion,
        "motivos": motivos
    }


def main():

    print("===== MOTOR DE RESTRICCIONES LOGIANDES =====")

    print("\n===== FLOTA DISPONIBLE =====")

    for identificador in cargar_restricciones()["flota"]:

        camion = obtener_camion(identificador)

        print(
            f"{camion['id']} | "
            f"{camion['tipo']} | "
            f"{camion['capacidad_cajas']} cajas | "
            f"{camion['placa']}"
        )

    print("\n===== EVALUACION DE INGRESO =====")

    camion_id = input(
        "ID del camion: "
    ).strip().upper()

    mercado_id = input(
        "ID del mercado: "
    ).strip().upper()

    fecha = input(
        "Fecha (AAAA-MM-DD): "
    ).strip()

    hora = input(
        "Hora (HH:MM): "
    ).strip()

    cajas = int(input(
        "Cantidad de cajas: "
    ))

    momento = datetime.strptime(
        f"{fecha} {hora}",
        "%Y-%m-%d %H:%M"
    )

    zona = clasificar_mercado(mercado_id)

    ingreso = evaluar_ingreso(
        camion_id,
        zona,
        momento,
        cajas
    )

    descarga = evaluar_descarga(
        camion_id,
        mercado_id,
        momento,
        cajas
    )

    print("\n===== RESULTADO DE INGRESO =====")

    print(json.dumps(
        ingreso,
        indent=4,
        ensure_ascii=False
    ))

    print("\n===== RESULTADO DE DESCARGA =====")

    print(json.dumps(
        descarga,
        indent=4,
        ensure_ascii=False
    ))

    print("\n===== RESULTADO GENERAL =====")

    permitido = (
        ingreso["permitido"]
        and descarga["permitido"]
    )

    print(
        "Cumple las reglas evaluadas:",
        permitido
    )


if __name__ == "__main__":

    try:

        main()

    except (ValueError, TypeError, FileNotFoundError) as error:

        print(f"\nError: {error}")
 