# LogiAndes-IA

**Proyecto final — Semillero de Inteligencia Artificial**  
**Netlife & Universidad de Guayaquil**  
**Autor:** Alexander Sagñay

## 1. Descripción

LogiAndes-IA es un prototipo académico de asistencia inteligente para la planificación de despachos hacia mercados de Quito, Ecuador. Integra recuperación aumentada por generación (RAG), inteligencia artificial multimodal, herramientas de planificación logística, memoria conversacional y visualización cartográfica.

Gemini interpreta consultas y documentos; los algoritmos de Python calculan rutas, capacidades, tiempos y costos. Las propuestas son provisionales y requieren revisión humana. La normativa del ejercicio es ficticia.

## 2. Objetivo

Desarrollar un asistente capaz de consultar normativa, identificar mercados, interpretar pedidos fotografiados y planificar despachos considerando capacidad vehicular, prioridades, restricciones de circulación, tiempos y costos, con confirmación humana antes del registro.

## 3. Tecnologías

| Tecnología | Versión del entorno de desarrollo | Aplicación |
|---|---|---|
| Python | 3.12 | Implementación |
| Google GenAI | 3.9.0 | Gemini y extracción multimodal |
| LangChain | 1.6.0 | Agentes y herramientas |
| LangGraph | 1.3.3 | Orquestación y memoria |
| LangChain Google GenAI | 4.6.0 | Integración del modelo |
| ChromaDB | 1.5.9 | Colecciones vectoriales |
| Pydantic | 2.14.4 | Esquemas y validación |
| OSMnx | 2.2.0 | Red vial |
| NetworkX | 3.7 | Grafos y Dijkstra |
| Folium | 1.0.0 | Mapas interactivos |
| GeoPandas | 1.2.1 | Procesamiento espacial |
| Shapely | 2.2.0 | Geometrías |
| python-dotenv | 1.2.4 | Configuración privada |
| Git / GitHub | — | Control de versiones |

Las versiones corresponden al archivo `requirements.txt` del proyecto.

## 4. Arquitectura

```mermaid
flowchart TD
    U[Usuario] --> A[Aplicación de consola]
    A --> O[Orquestador inteligente]
    O <--> M[Memoria por conversación]
    O --> N[Agente normativo RAG]
    O --> L[Agente de lugares RAG]
    N --> CN[(Chroma: normativa)]
    L --> CL[(Chroma: mercados)]
    A --> I[Agente multimodal Gemini]
    I --> H[Validación y confirmación humana]
    H --> P[Planificador CVRP]
    O --> P
    A --> P
    P --> G[Grafo vial y restricciones]
    P --> C[Motor de tiempos y costos]
    P --> J[Plan JSON]
    J --> F[Mapa Folium]
    J --> R[Agente de acción]
    A --> R
    R --> D[Registro local tras confirmación]
```

El diagrama representa el flujo funcional, no todas las llamadas internas. La entrada multimodal se gestiona mediante un flujo específico de consola.

```text
LogiAndes-IA/
├── agentes/
│   ├── agente_normativa.py
│   ├── agente_lugares.py
│   ├── agente_multimodal.py
│   └── agente_accion.py
├── base_conocimiento/       # Normativa y política ficticias
├── base_vectorial/          # Índices generados localmente
├── configuracion/           # Modelo, embeddings, zonas y flota
├── datos_mapa/              # Grafos, mercados, matriz y geometrías
├── herramientas/            # RAG, rutas, validación y planificación
├── imagenes/                # Imagen de prueba
├── pruebas/                 # Escenario oficial y embeddings
├── resultados/              # Planes, mapas y comparaciones
├── app.py
├── orquestador.py
├── orquestador_inteligente.py
├── .env.example
├── requirements.txt
└── README.md
```

## 5. Componentes

### 5.1 Agente normativo RAG

Consulta dos documentos del ejercicio, organizados en nueve fragmentos vectorizados. Recupera contexto mediante similitud coseno en ChromaDB y solicita a Gemini respuestas fundamentadas con fuentes documentales. Cuando no existe respaldo suficiente, debe reconocer la ausencia de información.

### 5.2 Agente de lugares RAG

Consulta 51 fichas de mercados mediante identificadores, coincidencias de nombres y búsqueda semántica. Conserva metadatos de ubicación, horarios y fuente. La similitud semántica propone candidatos, pero no garantiza una identificación exacta.

### 5.3 Orquestación y memoria

El orquestador inteligente utiliza herramientas de LangChain y memoria de LangGraph (`InMemorySaver`, `thread_id`). Permite consultas sucesivas, recuperación del contexto y planificación con datos estructurados. La memoria es temporal, no persistente entre reinicios. Los comandos `/nueva`, `/historial` y `/salir` permiten gestionar la conversación.

### 5.4 Motor geográfico

| Indicador | Resultado |
|---|---:|
| Nodos del grafo ampliado | 65.906 |
| Aristas dirigidas | 160.010 |
| Mercados | 51 |
| Mercados con ida y retorno, grafo original | 45/51 |
| Mercados con ida y retorno, grafo ampliado | 51/51 |
| Matriz de distancias | 51 × 51 |
| Entradas de la matriz, incluida diagonal | 2.601 |

Dijkstra calcula caminos de menor distancia sobre el grafo dirigido. El motor incorpora filtros viales y búsqueda acotada de recorridos alternativos ante conflictos detectados. La clasificación geográfica combina nombres de vías y áreas experimentales; no equivale a una delimitación municipal oficial.

### 5.5 Restricciones y CVRP

El planificador aplica una heurística de rutas con capacidad vehicular (CVRP), prioridades, fechas límite y viajes sucesivos con retorno a la planta. Evalúa restricciones por placa, horarios de descarga, carga, zonas y atributos viales disponibles. Distingue infracciones detectadas de alertas preventivas.

| Vehículo | Capacidad |
|---|---:|
| LA-01 | 200 cajas |
| LA-02 | 200 cajas |
| LA-03 | 120 cajas |

Según la política ficticia, cada caja pesa 12 kg; el tiempo de descarga es `15 + cajas/10` minutos. El costo por viaje se calcula como:

`Costo = 0,85 × kilómetros + 6,50 × horas + 12,00 USD`

La cadena de frío se aproxima mediante un máximo de cuatro horas hasta la última entrega; la jornada máxima acumulada es de ocho horas, incluyendo retornos y descargas. No se mide temperatura real.

### 5.6 Agente multimodal

Gemini interpreta imágenes PNG, JPG, JPEG o WebP de hasta 10 MB y devuelve datos estructurados: mercado, cajas, producto, comerciante, urgencia y fecha límite. Los campos ausentes deben representarse como nulos. Se emplean instrucciones explícitas, un ejemplo few-shot y un esquema Pydantic.

El flujo permite revisar y corregir los campos, resolver el mercado contra el catálogo, normalizar la fecha, seleccionar un vehículo y exigir la palabra `CONFIRMAR` antes de planificar. Una cancelación no debe modificar el plan ni el mapa existentes. La planificación no registra automáticamente el despacho.

### 5.7 Agente de acción

Valida datos obligatorios, exige confirmación y nombre del conductor antes del registro local. Utiliza una huella SHA-256 del plan para detectar registros duplicados. El registro actual admite planes de un único vehículo, incluso con varios viajes; la asignación de conductores para múltiples vehículos queda pendiente.

### 5.8 Visualización

Folium genera mapas con planta, mercados, paradas numeradas, líneas continuas de ida, líneas discontinuas de retorno, capas por viaje y resúmenes de distancia, costo y cajas.

## 6. Instalación y configuración

Requisitos: Python 3.12, Git, conexión a Internet y clave API de Google Gemini. Los comandos siguientes están orientados a Windows PowerShell.

```powershell
git clone https://github.com/alexandersagnay4-cloud/LogiAndes-IA.git
cd LogiAndes-IA
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Editar `.env` con las credenciales propias:

```env
GOOGLE_API_KEY=TU_CLAVE_API
GEMINI_MODEL=gemini-3.5-flash-lite
```

El modelo indicado es el configurado durante el desarrollo; su disponibilidad depende de la cuenta y del proveedor. Nunca publicar `.env` ni claves privadas.

Generar los índices vectoriales:

```powershell
python -m herramientas.vectorizador_normativa
python -m herramientas.vectorizador_mercados
```

Ejecutar:

```powershell
python app.py
```

Los grafos y la matriz ya están incluidos en el repositorio; no es necesario descargarlos nuevamente para la ejecución habitual. La instalación desde una clonación limpia todavía requiere comprobación independiente.

## 7. Manual de usuario

| Opción | Función |
|---:|---|
| 1 | Asistente inteligente conversacional |
| 2 | Consultar mercados |
| 3 | Consultar normativa |
| 4 | Planificar despachos manualmente |
| 5 | Ejecutar demostración |
| 6 | Consultar último plan |
| 7 | Analizar último plan con Gemini |
| 8 | Abrir mapa del último despacho |
| 9 | Registrar despacho con confirmación |
| 10 | Consultar historial de registros |
| 11 | Planificación multimodal |
| 12 | Salir |

Para probar el asistente, seleccionar la opción 1 y consultar, por ejemplo, las restricciones de descarga en Zona A. Para probar el flujo multimodal, seleccionar 11, indicar `imagenes/nota_pedido_san_roque.png`, introducir `2026-12-15 05:15`, revisar los campos y elegir LA-02. Confirmar únicamente si los datos son correctos. La opción 8 permite visualizar el resultado.

Si el mapa no se abre correctamente:

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory resultados
```

Abrir http://127.0.0.1:8000/mapa_despachos.html. Detener el servidor con Ctrl+C.

## 8. Resultados experimentales

### 8.1 Escenario oficial

Salida: 15 de diciembre de 2026, 05:15. Vehículo exclusivo LA-02.

| Mercado | Cajas | Prioridad |
|---|---:|---|
| San Roque | 80 | Urgente; descarga finalizada antes de las 08:00 |
| Central | 120 | Normal |
| Santa Clara | 60 | Normal |
| Iñaquito | 90 | Normal |
| **Total** | **350** | |

| Indicador | Versión inicial | Heurística mejorada |
|---|---:|---:|
| Cajas asignadas | 260 | 350 |
| Cajas pendientes | 90 | 0 |
| Cobertura | 74,29 % | 100 % |
| Viajes | 2 | 3 |
| Distancia | 32,441 km | 59,109 km |
| Costo | USD 73,42 | USD 122,96 |

La versión mejorada completa los cuatro pedidos bajo las restricciones modeladas. El aumento del costo corresponde a una cobertura diferente, por lo que no constituye una comparación directa de eficiencia.

| Viaje | Mercados | Cajas | Costo |
|---|---|---:|---:|
| VIA-001 | San Roque, Central | 200 | USD 36,79 |
| VIA-002 | Santa Clara | 60 | USD 36,63 |
| VIA-003 | Iñaquito | 90 | USD 49,54 |

San Roque finaliza su descarga aproximadamente a las 06:04:22, antes de las 08:00. La jornada acumulada estimada es de 338,96 minutos. Estado: `PLAN_COMPLETO_PROVISIONAL`.

Evidencias: [JSON oficial](resultados/escenario_oficial.json) · [Mapa oficial](resultados/mapa_escenario_oficial.html).

Reproducción:

```powershell
python -m pruebas.escenario_oficial
```

### 8.2 Heurística frente a fuerza bruta

Se evaluaron 100 candidatos compatibles con capacidad de un espacio teórico de 192 combinaciones; 14 fueron factibles y 86 rechazados por las restricciones modeladas.

| Indicador | Heurística | Fuerza bruta acotada |
|---|---:|---:|
| Cajas asignadas | 350 | 350 |
| Viajes | 3 | 3 |
| Distancia | 59,109 km | 50,512 km |
| Costo | USD 122,96 | USD 112,17 |
| Jornada | 338,96 min | 306,82 min |
| Tiempo de cálculo | 139,53 s | 5.932,13 s |

La mejor solución enumerada reduce el costo en USD 10,79 (8,78 %) y la distancia en 14,54 %. La heurística fue aproximadamente 42,51 veces más rápida en esta ejecución. Se mantiene como método operativo por su menor tiempo de cálculo. La enumeración está limitada a las combinaciones y rutas consideradas; no demuestra optimalidad global.

[Evidencia de comparación](resultados/comparacion_cvrp.json).

```powershell
python -m herramientas.comparador_cvrp
```

Advertencia: la ejecución experimental tardó aproximadamente 1 hora y 39 minutos en el equipo de desarrollo.

### 8.3 Multimodalidad

| Indicador | Resultado |
|---|---:|
| Mercado | San Roque (MER-046) |
| Cajas asignadas | 80/80 |
| Vehículo | LA-02 |
| Viajes | 1 |
| Ocupación | 40 % |
| Distancia | 11,266 km |
| Costo | USD 29,26 |
| Llegada estimada | 05:41:22 |
| Retorno estimado | 06:25:57 |

Se comprobó la modificación manual de 80 a 85 cajas y la cancelación posterior. Los hashes SHA-256 del plan y mapa coincidieron antes y después de la prueba. Esta última reutilizó una extracción almacenada con `unittest.mock`, sin realizar otra llamada al modelo.

Evidencias: [Plan multimodal](resultados/plan_multimodal_san_roque.json) · [Mapa multimodal](resultados/mapa_multimodal_san_roque.html) · [Extracción de prueba](resultados/evidencia_extraccion_san_roque.json).

La extracción conservada corresponde a una llamada diferente de la que generó el plan exitoso; no deben interpretarse como un registro único de auditoría.

## 9. Ingeniería de prompts y evaluación

Los prompts separan instrucciones, contexto documental y consulta. Se solicita citar fuentes, reconocer datos ausentes y evitar inventar identificadores o resultados logísticos. La extracción multimodal utiliza un ejemplo few-shot y salida JSON estructurada. Los cálculos se delegan a herramientas deterministas.

En una prueba de recuperación de mercados con siete consultas válidas, los valores top-k 3 y 5 recuperaron el resultado esperado en primera posición (7/7). Es una muestra pequeña y no demuestra precisión general; las consultas inexistentes pueden producir candidatos semánticos incorrectos.

Consumo observado en cuatro llamadas multimodales:

| Llamada | Entrada | Salida | Total |
|---|---:|---:|---:|
| 1 | 1.562 | 121 | 1.683 |
| 2 | 1.562 | 127 | 1.689 |
| 3 | 1.562 | 121 | 1.683 |
| 4 | 1.562 | 127 | 1.689 |
| Total | 6.248 | 496 | 6.744 |
| Promedio | 1.562 | 124 | 1.686 |

El modelo Flash Lite se eligió buscando un equilibrio entre latencia, costo y capacidad de extracción estructurada. No se realizó una comparación controlada entre modelos. El costo monetario de estas llamadas depende de las tarifas y condiciones de la cuenta; no se dispone de facturación verificada. Si las tarifas por millón de tokens son `P_entrada` y `P_salida`, el costo estimado de las cuatro llamadas es `(6248 × P_entrada + 496 × P_salida) / 1000000` USD, sin incluir otros cargos.

## 10. Archivos generados y seguridad

- `resultados/plan_despachos.json`: último plan, reemplazable.
- `resultados/mapa_despachos.html`: último mapa, reemplazable.
- `resultados/extraccion_multimodal.json`: extracción sin confirmar, reemplazable.
- `registro_despachos.txt`: historial local de registros confirmados.
- Los archivos con nombres específicos de escenario conservan evidencias experimentales.

No publicar claves, registros reales ni fotografías con información personal sin autorización. Los ejemplos publicados deben contener datos ficticios o autorizados. Las validaciones y confirmaciones reducen errores operativos, pero no constituyen una auditoría de seguridad integral.

## 11. Limitaciones y trabajo futuro

- La normativa es ficticia y las zonas geográficas son experimentales.
- No se dispone de tráfico en tiempo real, pendientes completamente verificadas ni información vial exhaustiva.
- Los horarios comerciales requieren comprobación adicional; la planta se aproxima mediante un punto del catálogo.
- La cadena de frío se estima por tiempo, no por sensores.
- La heurística y la búsqueda de alternativas no garantizan optimalidad global ni cumplimiento vial integral.
- La memoria conversacional no persiste entre reinicios.
- La extracción multimodal puede variar entre llamadas; falta una evaluación sistemática contra imágenes anotadas.
- El JSON de extracción conserva el estado previo a la confirmación; falta un registro de auditoría integral del flujo.
- Queda pendiente ampliar pruebas de seguridad, validar una instalación limpia y verificar la privacidad de las evidencias.

## 12. Video demostrativo

**Enlace:** https://drive.google.com/drive/folders/1p-n8eYp2AzgMEUSF4B6wCCzG02seIx1v?usp=sharing 

## 13. Conclusión

LogiAndes-IA integra inteligencia artificial, recuperación documental, grafos y optimización logística en un prototipo funcional. Los experimentos muestran la capacidad de planificar 350 cajas con un único vehículo mediante viajes sucesivos y de transformar un pedido fotografiado en una propuesta logística revisable. Los resultados son estimaciones académicas, no autorizaciones reales de circulación o despacho.

---
Proyecto académico — Semillero de Inteligencia Artificial, Netlife & Universidad de Guayaquil.
