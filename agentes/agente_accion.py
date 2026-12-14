from datetime import datetime, date
from pathlib import Path
from uuid import uuid4
from hashlib import sha256
from math import isfinite
import json

from langchain_core.tools import tool

BASE_DIR = Path(__file__).resolve().parent.parent
ARCHIVO_PLAN = BASE_DIR / 'resultados' / 'plan_despachos.json'
ARCHIVO_REGISTRO = BASE_DIR / 'registro_despachos.txt'


def cargar_ultimo_plan():
    if not ARCHIVO_PLAN.exists():
        raise FileNotFoundError('No existe un plan logistico generado.')
    with open(ARCHIVO_PLAN, encoding='utf-8') as archivo:
        plan = json.load(archivo)
    if not isinstance(plan, dict):
        raise ValueError('Formato de plan incorrecto.')
    if not plan.get('viajes'):
        raise ValueError('El plan no contiene viajes para registrar.')
    return plan


def numero_valido(valor, minimo=0):
    return type(valor) in (int, float) and isfinite(valor) and valor >= minimo


def validar_datos_obligatorios(plan, conductor):
    errores = []
    if not isinstance(plan, dict):
        return ['Formato del plan incorrecto.']
    try:
        date.fromisoformat(plan.get('fecha', ''))
    except (ValueError, TypeError):
        errores.append('Fecha del despacho faltante o invalida.')
    if not isinstance(conductor, str) or len(conductor.split()) < 2:
        errores.append('Falta el nombre y apellido del conductor.')
    viajes = plan.get('viajes')
    if not isinstance(viajes, list) or not viajes:
        return errores + ['No existen viajes para registrar.']
    for campo in ('distancia_total_km', 'costo_total_usd'):
        if not numero_valido(plan.get(campo)):
            errores.append(f'Campo invalido: {campo}.')
    for campo in ('cantidad_viajes', 'cajas_solicitadas', 'cajas_entregadas_planificadas', 'cajas_pendientes'):
        valor = plan.get(campo)
        if type(valor) is not int or valor < 0:
            errores.append(f'Campo invalido: {campo}.')
    if plan.get('cantidad_viajes') != len(viajes):
        errores.append('Cantidad de viajes inconsistente.')
    if not plan.get('estado'):
        errores.append('Falta el estado del plan.')
    camiones = set()
    for i, viaje in enumerate(viajes, 1):
        prefijo = f'Viaje {i}:'
        if not isinstance(viaje, dict):
            errores.append(f'{prefijo} Formato incorrecto.')
            continue
        camion = viaje.get('camion')
        if not isinstance(camion, str) or not camion.strip():
            errores.append(f'{prefijo} Falta el camion asignado.')
        else:
         camiones.add(camion)
        entregas = viaje.get('entregas')
        if not isinstance(entregas, list) or not entregas:
            errores.append(f'{prefijo} Faltan los mercados en orden de visita.')
        else:
            for j, entrega in enumerate(entregas, 1):
                pedido = entrega.get('pedido') if isinstance(entrega, dict) else None
                if not isinstance(pedido, dict):
                    errores.append(f'{prefijo} Pedido {j} invalido.')
                    continue
                mercado = pedido.get('mercado')
                if not isinstance(mercado, str) or not mercado.strip():
                    errores.append(f'{prefijo} Falta el mercado de la entrega {j}.')
                cajas = pedido.get('cajas')
                if type(cajas) is not int or cajas <= 0:
                    errores.append(f'{prefijo} Cajas invalidas en la entrega {j}.')
        evaluacion = viaje.get('evaluacion')
        if not isinstance(evaluacion, dict):
            errores.append(f'{prefijo} Falta la evaluacion logistica.')
            continue
        if not numero_valido(evaluacion.get('distancia_total_km')):
            errores.append(f'{prefijo} Distancia invalida.')
        if not numero_valido(evaluacion.get('duracion_total_minutos')) or evaluacion['duracion_total_minutos'] <= 0:
            errores.append(f'{prefijo} Duracion invalida.')
        costos = evaluacion.get('costos')
        if not isinstance(costos, dict) or not numero_valido(costos.get('costo_total_usd')):
            errores.append(f'{prefijo} Costo invalido.')
    if len(camiones) > 1:
        errores.append('El registro con un solo conductor requiere un unico camion. Falta implementar conductores por camion.')
    return errores


def generar_huella_plan(plan):
    contenido = json.dumps(plan, sort_keys=True, ensure_ascii=False)
    return sha256(contenido.encode('utf-8')).hexdigest()


def cargar_registros():
    if not ARCHIVO_REGISTRO.exists():
        return []
    with open(ARCHIVO_REGISTRO, encoding='utf-8') as archivo:
        return [json.loads(linea) for linea in archivo if linea.strip()]


@tool
def registrar_despacho(confirmacion: bool, conductor: str = '') -> str:
    """Registra el ultimo plan logistico con confirmacion explicita del usuario. No registra entregas fisicas realizadas."""
    if confirmacion is not True:
        return 'Registro cancelado. Se requiere confirmacion explicita.'
    conductor = conductor.strip()
    if not conductor:
        return 'No se puede registrar el despacho. Falta el nombre del conductor.'
    if len(conductor.split()) < 2:
        return 'Ingrese el nombre y apellido del conductor.'
    try:
        plan = cargar_ultimo_plan()
        errores = validar_datos_obligatorios(plan, conductor)
        if errores:
            return 'Registro rechazado. Datos obligatorios faltantes o invalidos:\n- ' + '\n- '.join(errores)
        huella = generar_huella_plan(plan)
        for registro in cargar_registros():
            if registro.get('huella_plan') == huella:
                return f"El plan ya se encuentra registrado.\nIdentificador: {registro['id_despacho']}"
        identificador = 'DES-' + uuid4().hex[:12].upper()
        registro = {
            'id_despacho': identificador,
            'conductor': conductor,
            'huella_plan': huella,
            'fecha_registro': datetime.now().isoformat(),
            'fecha_despacho': plan['fecha'],
            'estado': plan['estado'],
            'cantidad_viajes': plan['cantidad_viajes'],
            'cajas_solicitadas': plan['cajas_solicitadas'],
            'cajas_asignadas': plan['cajas_entregadas_planificadas'],
            'cajas_pendientes': plan['cajas_pendientes'],
            'distancia_total_km': plan['distancia_total_km'],
            'costo_total_usd': plan['costo_total_usd'],
            'factibilidad_provisional': True,
            'entrega_fisica_confirmada': False,
            'plan': plan
        }
        with open(ARCHIVO_REGISTRO, 'a', encoding='utf-8') as archivo:
            archivo.write(json.dumps(registro, ensure_ascii=False) + '\n')
        return (
            'Despacho registrado correctamente.\n'
            f'Identificador: {identificador}\n'
            f'Conductor: {conductor}\n'
            f"Fecha: {registro['fecha_despacho']}\n"
            f"Viajes: {registro['cantidad_viajes']}\n"
            f"Cajas asignadas: {registro['cajas_asignadas']}\n"
            f"Cajas pendientes: {registro['cajas_pendientes']}\n"
            f"Distancia: {registro['distancia_total_km']} km\n"
            f"Costo total: USD {registro['costo_total_usd']}\n"
            'Factibilidad provisional.\n'
            f'Archivo: {ARCHIVO_REGISTRO}'
        )
    except (OSError, ValueError, KeyError, TypeError) as error:
        return f'No se pudo registrar el despacho: {error}'


@tool
def consultar_registros() -> str:
    """Consulta los despachos logisticos registrados sin modificar el archivo."""
    try:
        registros = cargar_registros()
        if not registros:
            return 'No existen despachos registrados.'
        resumen = []
        for registro in registros:
            resumen.append({
                'id_despacho': registro['id_despacho'],
                'conductor': registro.get('conductor', 'No registrado'),
                'fecha_despacho': registro['fecha_despacho'],
                'estado': registro['estado'],
                'viajes': registro['cantidad_viajes'],
                'cajas': registro['cajas_asignadas'],
                'costo_usd': registro['costo_total_usd']
            })
        return json.dumps({'total_registros': len(resumen), 'despachos': resumen}, indent=4, ensure_ascii=False)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return f'Error al consultar registros: {error}'
