import json
from pathlib import Path
from html import escape

import folium

from herramientas.gestor_grafo import cargar_grafo

from herramientas.localizador_mercados import (
    localizar_mercados
)


BASE_DIR = Path(__file__).resolve().parent.parent

CARPETA_MAPAS = BASE_DIR / "resultados"

COLORES = [
    "blue",
    "red",
    "green",
    "purple",
    "orange",
    "darkblue",
    "darkgreen"
]


def obtener_coordenadas_arista(grafo, arista):

    origen = arista["origen"]
    destino = arista["destino"]
    clave = arista["clave"]

    datos = grafo.get_edge_data(
        origen,
        destino,
        clave
    )

    if datos is None:
        raise ValueError(
            f"Arista inexistente: {origen}, {destino}, {clave}"
        )

    geometria = datos.get("geometry")

    nodo_origen = grafo.nodes[origen]
    nodo_destino = grafo.nodes[destino]

    if geometria is not None and geometria.geom_type == "LineString":

        coordenadas = list(geometria.coords)

        # Orientar la geometria en el sentido del recorrido.
        x = nodo_origen["x"]
        y = nodo_origen["y"]

        distancia_inicio = (
            (coordenadas[0][0] - x) ** 2
            + (coordenadas[0][1] - y) ** 2
        )

        distancia_fin = (
            (coordenadas[-1][0] - x) ** 2
            + (coordenadas[-1][1] - y) ** 2
        )

        if distancia_fin < distancia_inicio:
            coordenadas.reverse()

        return [
            (punto[1], punto[0])
            for punto in coordenadas
        ]

    return [
        (nodo_origen["y"], nodo_origen["x"]),
        (nodo_destino["y"], nodo_destino["x"])
    ]


def obtener_coordenadas_ruta(grafo, estimacion):

    coordenadas = []

    for arista in estimacion["detalle_aristas"]:

        puntos = obtener_coordenadas_arista(
            grafo,
            arista
        )

        if coordenadas and coordenadas[-1] == puntos[0]:
            coordenadas.extend(puntos[1:])
        else:
            coordenadas.extend(puntos)

    return coordenadas


def dibujar_recorrido(
    capa,
    grafo,
    estimacion,
    color,
    descripcion,
    retorno=False
):

    coordenadas = obtener_coordenadas_ruta(
        grafo,
        estimacion
    )

    if len(coordenadas) >= 2:

        folium.PolyLine(
            locations=coordenadas,
            color=color,
            weight=4 if retorno else 6,
            opacity=0.75,
            dash_array="10,8" if retorno else None,
            tooltip=descripcion
        ).add_to(capa)

    return coordenadas


def generar_mapa_plan(
    plan,
    nombre_archivo="mapa_despachos.html"
):

    grafo = cargar_grafo()

    mercados = {
        mercado["id"]: mercado
        for mercado in localizar_mercados()
    }

    planta = mercados[plan["planta"]]

    centro = [
        planta["latitud"],
        planta["longitud"]
    ]

    mapa = folium.Map(
        location=centro,
        zoom_start=12,
        tiles=None,
        control_scale=True
    )

    folium.TileLayer(
        tiles="https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png",
        attr="&copy; OpenStreetMap contributors, Tiles style by HOT, hosted by OpenStreetMap France",
        name="Mapa de Quito",
        max_zoom=19
    ).add_to(mapa)
    puntos_mapa = [centro]
  
    folium.Marker(
        location=centro,
        tooltip="Planta LogiAndes",
        popup=(
            "<b>Planta de distribucion</b><br>"
            "Referencia: Mercado Quito Sur"
        ),
        icon=folium.Icon(
            color="black",
            icon="home"
        )
    ).add_to(mapa)

    resumen_viajes = []
    for indice, viaje in enumerate(plan["viajes"]):

        color = COLORES[indice % len(COLORES)]

        identificador = escape(str(viaje["id_viaje"]))
        camion = escape(str(viaje["camion"]))
        evaluacion = viaje["evaluacion"]
        costo = evaluacion["costos"]["costo_total_usd"]
        distancia = evaluacion["distancia_total_km"]
        carga = viaje["cajas_transportadas"]
        capacidad = viaje["capacidad_cajas"]
        resumen_viajes.append(f"""
            <div style="border-left:5px solid {color};padding:5px 8px;margin:6px 0;background:#f4f6f8">
            <b>{identificador} · {camion}</b><br>
            {carga}/{capacidad} cajas · {distancia:.3f} km<br>
            USD {costo:.2f} · {evaluacion['jornada']['duracion_viaje_minutos']:.1f} min
            </div>""")

        capa = folium.FeatureGroup(
            name=f"{identificador} - {camion}",
            show=True
        )

        for orden, entrega in enumerate(
            viaje["entregas"], 1
        ):

            pedido = entrega["pedido"]
            recorrido = entrega["recorrido"]

            mercado = mercados[
                entrega["destino"]
            ]

            nombre = escape(str(mercado["nombre"]))

            posicion = [
                mercado["latitud"],
                mercado["longitud"]
            ]

            puntos_mapa.append(posicion)

            descripcion = (
                f"{identificador} | "
                f"Entrega {orden} | "
                f"{nombre}"
            )

            puntos = dibujar_recorrido(
                capa,
                grafo,
                recorrido["estimacion"],
                color,
                descripcion
            )

            puntos_mapa.extend(puntos)

            popup = f"""
            <div style="width:250px">
                <h4>{nombre}</h4>
                <b>Viaje:</b> {identificador}<br>
                <b>Camion:</b> {camion}<br>
                <b>Orden de entrega:</b> {orden}<br>
                <b>Cajas:</b> {pedido['cajas']}<br>
                <b>Zona:</b> {pedido['zona']}<br>
                <b>Llegada:</b>
                {recorrido['hora_llegada_estimada'][:19]}<br>
                <b>Fin descarga:</b>
                {recorrido['hora_fin_descarga_estimada'][:19]}<br>
                <b>Distancia:</b>
                {recorrido['distancia_km']:.2f} km<br>
                <b>Costo del viaje:</b> USD {costo:.2f}<br>
                <b>Estado:</b>
                {recorrido['estado']}
            </div>
            """

            folium.Marker(
                location=posicion,
                tooltip=f"{identificador} · Parada {orden}: {nombre}",
                popup=folium.Popup(
                    popup,
                    max_width=320
                ),
                icon=folium.DivIcon(
                    icon_size=(58, 34),
                    icon_anchor=(29, 17),
                    class_name="logiandes-stop",
                    html=f"""<div style="background:{color};color:white;
                    border:2px solid white;border-radius:18px;
                    box-shadow:0 2px 6px #555;text-align:center;
                    font:bold 13px Arial;line-height:30px;width:58px;">
                    V{indice + 1}-{orden}</div>"""
                )
            ).add_to(capa)

        retorno = viaje["retorno"]

        puntos_retorno = dibujar_recorrido(
            capa,
            grafo,
            retorno["estimacion"],
            color,
            f"{identificador} - Retorno a planta",
            retorno=True
        )

        puntos_mapa.extend(puntos_retorno)

        capa.add_to(mapa)

    # Mercados con pedidos pendientes.
    if plan["pedidos_pendientes"]:

        capa_pendientes = folium.FeatureGroup(
            name="Pedidos pendientes"
        )

        for pedido in plan["pedidos_pendientes"]:

            mercado = mercados[pedido["mercado"]]

            posicion = [
                mercado["latitud"],
                mercado["longitud"]
            ]

            puntos_mapa.append(posicion)

            nombre = escape(str(mercado["nombre"]))

            folium.Marker(
                location=posicion,
                tooltip=f"Pendiente: {nombre}",
                popup=(
                    f"<b>{nombre}</b><br>"
                    f"Cajas pendientes: {pedido['cajas']}"
                ),
                icon=folium.Icon(
                    color="gray",
                    icon="warning-sign"
                )
            ).add_to(capa_pendientes)

        capa_pendientes.add_to(mapa)

    resumen = f"""
    <div style="
        position:fixed;
        top:15px;
        left:60px;
        z-index:9999;
        background:white;
        color:#222;
        padding:14px;
        border:1px solid #aaa;
        border-radius:8px;
        font-family:Arial;
        font-size:13px;
        max-height:75vh;
        max-width:calc(100vw - 100px);
        overflow-y:auto;
        box-shadow:0 2px 8px #999;
    ">
        <h3 style="margin:0 0 8px 0;">
            LogiAndes-IA
        </h3>
        <b>Planificacion logistica inteligente</b><br>
        Fecha: {escape(str(plan['fecha']))}<br>
        Viajes: {plan['cantidad_viajes']}<br>
        Cajas asignadas:
        {plan['cajas_entregadas_planificadas']}
        / {plan['cajas_solicitadas']}<br>
        Cajas pendientes: {plan['cajas_pendientes']}<br>
        Distancia: {plan['distancia_total_km']:.3f} km<br>
        Costo: USD {plan['costo_total_usd']:.2f}<br>
        <hr>
        {"".join(resumen_viajes)}
        <hr>
        V1-2: viaje 1, parada 2<br>
        Linea continua: entregas<br>
        Linea discontinua: retorno<br>
        <small>Normativa ficticia.<br>
        Factibilidad provisional.</small>
    </div>
    """
  
    mapa.get_root().html.add_child(
        folium.Element(resumen)
    )

    folium.LayerControl(
        collapsed=False
    ).add_to(mapa)

    puntos_validos = []

    for latitud, longitud in puntos_mapa:

        if (
            -0.50 <= latitud <= 0.10
            and -78.70 <= longitud <= -78.20
        ):
            puntos_validos.append(
                (latitud, longitud)
            )
        else:
            print(
                "ADVERTENCIA: Coordenada fuera de Quito:",
                latitud,
                longitud
            )

    if len(puntos_validos) > 1:
        mapa.fit_bounds(
            puntos_validos,
            padding=(30, 30),
            max_zoom=14
        ) 

    CARPETA_MAPAS.mkdir(
        parents=True,
        exist_ok=True
    )

    archivo = CARPETA_MAPAS / nombre_archivo

    mapa.save(str(archivo))

    return archivo


if __name__ == "__main__":

    ruta = input(
        "Ruta del archivo JSON del plan: "
    ).strip().strip('"')

    with open(ruta, encoding="utf-8") as archivo:

        plan = json.load(archivo)

    resultado = generar_mapa_plan(plan)

    print(f"Mapa generado: {resultado}")