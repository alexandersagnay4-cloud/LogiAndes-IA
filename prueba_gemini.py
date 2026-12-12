
import os
from dotenv import load_dotenv
from langchain_google_genai import (
    ChatGoogleGenerativeAI,
    GoogleGenerativeAIEmbeddings
)

# Cargar las variables del archivo .env
load_dotenv()

# Verificar que existe la API key
if not os.getenv("GOOGLE_API_KEY"):
    raise ValueError("No se encontro la API key de Google.")

print("API key detectada correctamente.")

# PRUEBA 1: Modelo conversacional
print("\n===== PRUEBA DE GEMINI =====")

modelo = ChatGoogleGenerativeAI(
    model="gemini-3.1-flash-lite",
    temperature=0
)

respuesta = modelo.invoke(
    "Presentate brevemente como el asistente "
    "inteligente de LogiAndes."
)

print(respuesta.text)  

# PRUEBA 2: Modelo de embeddings
print("\n===== PRUEBA DE EMBEDDINGS =====")

embeddings = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-2-preview"
)

vector = embeddings.embed_query(
    "Distribucion de productos lacteos en Quito."
)

print("Embedding generado correctamente.")
print("Dimension del vector:", len(vector))

print("\n===== PRUEBAS COMPLETADAS =====")
 