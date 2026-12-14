# LogiAndes-IA

## Proyecto Final – Semillero de Inteligencia Artificial

**Netlife & Universidad de Guayaquil**

**Autor:** Alexander Sagñay

## 1. Descripción del proyecto

LogiAndes-IA es un sistema inteligente orientado a la planificación de despachos y rutas logísticas sobre la red vial real de Quito, Ecuador.

El sistema combina inteligencia artificial generativa, recuperación aumentada por generación (RAG), bases de datos vectoriales, algoritmos de grafos y técnicas heurísticas de optimización para facilitar la distribución de productos hacia diferentes mercados de la ciudad.

La inteligencia artificial interpreta la información documental y explica los resultados, mientras que los cálculos logísticos son realizados mediante algoritmos programados en Python.

## 2. Objetivo general

Desarrollar un asistente inteligente que permita consultar información normativa, localizar mercados y planificar despachos logísticos considerando capacidades vehiculares, restricciones de circulación, tiempos de entrega y costos operativos.

## 3. Tecnologías utilizadas

| Tecnología | Aplicación |
|---|---|
| Python 3.12 | Lenguaje de programación |
| Google Gemini | Inteligencia artificial generativa |
| LangChain | Componentes de recuperación documental |
| ChromaDB | Almacenamiento vectorial |
| OSMnx | Obtención de la red vial |
| NetworkX | Procesamiento de grafos y rutas |
| Folium | Visualización cartográfica interactiva |
| GeoPandas | Procesamiento de información geográfica |
| Shapely | Análisis de geometrías |
| Git y GitHub | Control de versiones |

## 4. Arquitectura del sistema

El proyecto está organizado mediante componentes especializados que separan la recuperación documental, la inteligencia artificial, el procesamiento geográfico y la planificación logística.

```text
LogiAndes-IA/
├── agentes/
│   ├── agente_normativa.py
│   └── agente_lugares.py
├── base_conocimiento/
├── base_vectorial/
├── configuracion/
├── datos_mapa/
├── herramientas/
├── imagenes/
├── pruebas/
├── resultados/
├── app.py
├── orquestador.py
├── .env.example
├── requirements.txt
└── README.md
```

## 5. Componentes implementados

### Agente de normativa RAG

Permite realizar consultas sobre restricciones de circulación, horarios de descarga, sanciones, capacidades vehiculares, costos y políticas internas de despacho.

Utiliza ChromaDB, embeddings, similitud coseno y Gemini para generar respuestas fundamentadas en documentos.

La base documental contiene nueve fragmentos vectorizados.

### Agente de lugares

Permite consultar información sobre 51 mercados de Quito mediante recuperación híbrida.

Combina búsquedas por identificador, coincidencias de nombres y similitud semántica.

Las respuestas pueden incluir ubicación, horarios, identificadores y fuentes documentales.

### Motor geográfico

Utiliza una red vial dirigida obtenida mediante OSMnx y procesada con NetworkX.

Características:

- 65.906 nodos.
- 160.010 aristas.
- 51 mercados georreferenciados.
- Matriz de distancias de 51 × 51.
- 2.601 combinaciones de origen y destino.
- Algoritmo Dijkstra para calcular caminos de menor distancia.

### Motor de restricciones

Evalúa las condiciones de circulación definidas en la normativa ficticia del proyecto.

Considera restricciones por placa, horarios, capacidad vehicular, zonas logísticas y determinadas restricciones viales.

El sistema diferencia entre infracciones detectadas y alertas preventivas.

### Planificador logístico CVRP

Implementa una estrategia heurística de planificación de rutas con restricciones de capacidad y prioridades de entrega.

Permite:

- Asignar pedidos a vehículos.
- Organizar entregas.
- Priorizar pedidos urgentes.
- Calcular recorridos de ida y retorno.
- Identificar pedidos pendientes.
- Evaluar costos y tiempos.
- Comprobar límites temporales de cadena de frío y jornada laboral.

### Visualización cartográfica

Genera mapas interactivos mediante Folium.

Los mapas incluyen:

- Ubicación de la planta.
- Mercados asignados.
- Recorridos de los vehículos.
- Rutas de retorno.
- Capas independientes por viaje.
- Resumen de costos, distancias y cantidades.

### Integración con inteligencia artificial

Gemini interpreta los resultados calculados por el motor logístico y genera explicaciones en lenguaje natural, sin sustituir los algoritmos responsables de los cálculos.

## 6. Configuración e instalación

### Requisitos previos

- Python 3.12.
- Git.
- Conexión a Internet.
- Clave API de Google Gemini.

### Clonar el repositorio

```bash
git clone https://github.com/alexandersagnay4-cloud/LogiAndes-IA.git
cd LogiAndes-IA
```

### Crear el entorno virtual

```bash
python -m venv .venv
```

### Activar el entorno virtual en Windows

```powershell
.venv\Scripts\Activate.ps1
```

### Instalar dependencias

```bash
pip install -r requirements.txt
```

### Configurar las variables de entorno

Crear un archivo `.env` a partir de `.env.example` y configurar las credenciales correspondientes.

```env
GOOGLE_API_KEY=TU_CLAVE_API
GEMINI_MODEL=gemini-3.5-flash-lite
```

La clave API es privada y no debe publicarse en GitHub.

### Generar las bases vectoriales

```bash
python -m herramientas.vectorizador_normativa
python -m herramientas.vectorizador_mercados
```

### Ejecutar la aplicación

```bash
python app.py
```

## 7. Manual de usuario

La aplicación dispone de un menú principal por consola:

1. Consultar mercados con inteligencia artificial.
2. Planificar despachos.
3. Ejecutar demostración del sistema.
4. Consultar último plan.
5. Analizar último plan con Gemini.
6. Abrir mapa del último despacho.
7. Salir.

Para realizar una demostración rápida, seleccionar la opción 3 y posteriormente la opción 5.

El agente normativo también puede ejecutarse de manera independiente:

```bash
python -m agentes.agente_normativa
```

Si el mapa presenta problemas al abrirse directamente, ejecutar:

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory resultados
```

Abrir en el navegador:

http://127.0.0.1:8000/mapa_despachos.html

## 8. Resultados experimentales

Se ejecutó un escenario de prueba con fecha 14 de diciembre de 2026, a las 05:30.

| Mercado | Cajas |
|---|---:|
| Central | 80 |
| Guamaní | 90 |
| Iñaquito | 60 |
| Total | 230 |

### Resultados obtenidos

| Indicador | Resultado |
|---|---:|
| Viajes planificados | 2 |
| Cajas solicitadas | 230 |
| Cajas asignadas | 230 |
| Cajas pendientes | 0 |
| Distancia total | 54,893 km |
| Costo total | USD 100,76 |

### Distribución de vehículos

| Vehículo | Cajas | Ocupación | Costo |
|---|---:|---:|---:|
| LA-01 | 170 | 85 % | USD 54,07 |
| LA-03 | 60 | 50 % | USD 46,69 |

Ambos viajes cumplen los límites temporales de cadena de frío y jornada laboral establecidos para el escenario evaluado.

### Pruebas del agente normativo

- Identificación de la multa de USD 60 por detenerse en doble fila en la Zona B.
- Identificación de restricciones de ingreso al Centro Histórico.
- Rechazo de preguntas sin respaldo documental.
- Identificación de restricciones por pico y placa.
- Recuperación de tarifas de operación logística.

## 9. Archivos generados

El sistema genera los siguientes archivos:

- `resultados/plan_despachos.json`: información estructurada del plan.
- `resultados/mapa_despachos.html`: visualización interactiva de los recorridos.

## 10. Limitaciones y trabajo futuro

El proyecto constituye un prototipo académico funcional.

- La normativa utilizada es ficticia y no representa la legislación municipal vigente.
- Las zonas geográficas son aproximaciones experimentales.
- No se dispone de información de tráfico en tiempo real.
- Las pendientes viales no están completamente verificadas.
- La cadena de frío se evalúa mediante límites temporales, no mediante sensores de temperatura.
- La heurística no garantiza una solución globalmente óptima.
- Los horarios comerciales requieren validación adicional.
- La integración del agente de acción, la memoria conversacional y la comparación exhaustiva de algoritmos quedan pendientes de completar y validar.

Los resultados deben interpretarse como propuestas de planificación provisional.

## 11. Video demostrativo

Enlace al video: pendiente de incorporar.

## 12. Conclusión

LogiAndes-IA demuestra la integración de inteligencia artificial generativa, recuperación documental, procesamiento geográfico y algoritmos de planificación logística dentro de una aplicación funcional.

El proyecto permite transformar información documental y geográfica en propuestas de despacho estructuradas, explicables y visualizables, estableciendo una base para futuras mejoras en la automatización de procesos logísticos.

---

Proyecto académico desarrollado para el Semillero de Inteligencia Artificial – Netlife & Universidad de Guayaquil.  