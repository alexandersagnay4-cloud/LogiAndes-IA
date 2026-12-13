
import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings


# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Cargar variables de entorno
load_dotenv(BASE_DIR / ".env")


def obtener_embeddings():
    """Configura y devuelve el modelo de embeddings."""

    api_key = os.getenv("GOOGLE_API_KEY")
    modelo = os.getenv("GEMINI_EMBEDDING_MODEL")

    if not api_key:
        raise ValueError(
            "No se encontro GOOGLE_API_KEY en el archivo .env"
        )

    if not modelo:
        raise ValueError(
            "No se encontro GEMINI_EMBEDDING_MODEL en el archivo .env"
        )

    embeddings = GoogleGenerativeAIEmbeddings(
        model=modelo,
        google_api_key=api_key
    )

    return embeddings
 