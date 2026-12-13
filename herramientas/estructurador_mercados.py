import re
from pathlib import Path
from langchain_core.documents import Document


# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Archivo de fichas de mercados
ARCHIVO_MERCADOS = (
    BASE_DIR / "datos_mapa" / "fichas_mercados_quito.txt"
)


def estructurar_mercados():

    if not ARCHIVO_MERCADOS.exists():
        raise FileNotFoundError(
            f"No se encontro: {ARCHIVO_MERCADOS}"
        )

    contenido = ARCHIVO_MERCADOS.read_text(
        encoding="utf-8-sig"
    )

    # Separar las fichas mediante su identificador
    bloques = re.split(
        r"(?m)(?=^ID:\s*MER-\d+)",
        contenido
    )

    documentos = []

    for bloque in bloques:

        bloque = bloque.strip()

        if not bloque.startswith("ID:"):
            continue

        datos = {}

        # Extraer los campos de cada mercado
        for linea in bloque.splitlines():

            if ":" in linea:

                clave, valor = linea.split(":", 1)

                datos[clave.strip().lower()] = (
                    valor.strip()
                )

        if not datos.get("nombre"):
            continue

        # Metadatos del mercado
        metadatos = {
            "fuente": ARCHIVO_MERCADOS.name,
            "id": datos.get("id", ""),
            "nombre": datos.get("nombre", ""),
            "tipo": datos.get("tipo", ""),
            "parroquia": datos.get("parroquia", ""),
            "direccion": datos.get("dirección", ""),
            "horario": datos.get("horario", ""),
            "categoria": "mercado"
        }

        # Incorporar coordenadas cuando existan
        for campo in ("latitud", "longitud"):

            if datos.get(campo):
                try:
                    metadatos[campo] = float(
                        datos[campo]
                    )
                except ValueError:
                    pass

        # Crear documento compatible con LangChain
                # Excluir coordenadas del contenido semantico
        contenido_semantico = "\n".join( 
            linea
            for linea in bloque.splitlines()
            if linea.split(":", 1)[0].strip().lower()
            not in ("latitud", "longitud")
        ).strip()

        # Crear documento compatible con LangChain
        documento = Document(
            page_content=contenido_semantico,
            metadata=metadatos
        )
 
        documentos.append(documento)   

    return documentos


def main():

    print("===== ESTRUCTURACION DE MERCADOS =====")

    documentos = estructurar_mercados()

    print("Mercados estructurados:", len(documentos))

    for numero, documento in enumerate(
        documentos, start=1
    ):

        print("\n" + "-" * 45)

        print("Documento:", numero)

        print("Metadatos:")

        for clave, valor in documento.metadata.items():
            print(f"{clave}: {valor}")

        print("\nContenido:")
        print(documento.page_content)

    print("\n===== ESTRUCTURACION COMPLETADA =====")


if __name__ == "__main__":
    main()  