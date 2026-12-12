
from configuracion.gemini_config import generar_respuesta


def main():
    print("===== PRUEBA DE CONEXION GEMINI =====")

    try:
        prompt = (
            "Responde brevemente: "
            "Que es la optimizacion de rutas logisticas?"
        )

        respuesta = generar_respuesta(prompt)

        print("\nConexion exitosa con Gemini.")
        print("\nRespuesta de la inteligencia artificial:")
        print(respuesta)

    except Exception as error:
        print("\nError durante la conexion:")
        print(error)


if __name__ == "__main__":
    main()
  