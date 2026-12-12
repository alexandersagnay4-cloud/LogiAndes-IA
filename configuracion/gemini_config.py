
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Cargar las variables de entorno
load_dotenv(BASE_DIR / ".env")

# Obtener la API Key
API_KEY = os.getenv("GOOGLE_API_KEY")

# Validar la existencia de la API Key
if not API_KEY:
    raise ValueError(
        "No se encontro GOOGLE_API_KEY en el archivo .env"
    )

# Configuracion del modelo
MODELO_GEMINI = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")  


# Crear el cliente de Gemini
def obtener_cliente():
    return genai.Client(api_key=API_KEY)


# Generar una respuesta
def generar_respuesta(prompt):
    cliente = obtener_cliente()

    respuesta = cliente.models.generate_content(
        model=MODELO_GEMINI,
        contents=prompt
    )

    return respuesta.text
  