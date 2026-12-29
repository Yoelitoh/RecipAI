"""Paso 2 de RecipAI: de una frase del usuario a ingredientes y tipo de plato."""
import difflib
import getpass
import os
import re

import spacy

from normalizacion import clave

# Tipos de plato que no se confunden con un ingrediente
TIPOS = ["postre", "ensalada", "sopa", "salsa", "bebida"]
FUERA_DE_TEMA = "Solo puedo ayudarte con recetas. Dime qué ingredientes tienes."

nlp = spacy.load("es_core_news_sm")

# Lo que sigue a estas expresiones NO se puede usar en la receta
NEGACION = re.compile(
    r"\b(?:no tengo|no me quedan?|no quiero|no me gustan?|no como|"
    r"no puedo comer|sin|al[eé]rgic[oa] al?|alergia al?|intolerante al?)\b"
    r"(.*?)(?=$|[,.;!?]| pero | s[oó]lo | tengo | quiero )")


# Palabras de cantidad que nunca cuentan como ingrediente
IGNORADAS = {"media", "medio", "solo", "bote", "lata", "poco", "kilo", "trozo"}


def sonido(palabra):
    """Cómo suena una palabra, para las faltas b/v, ll/y, s/c/z y la h."""
    palabra = palabra.replace("v", "b").replace("ll", "y").replace("z", "s")
    palabra = re.sub(r"c(?=[ei])", "s", palabra)
    return re.sub(r"(?<!c)h", "", palabra)


def singulares(palabra):
    """Posibles formas de una palabra: tal cual y sin la s o es final."""
    formas = [palabra]
    if palabra.endswith("s"):
        formas.append(palabra[:-1])
    if palabra.endswith("es"):
        formas.append(palabra[:-2])
    return formas


def preparar(nombres):
    """Diccionario {nombre sin tildes: nombre en la base de datos}."""
    return {clave(nombre): nombre for nombre in nombres}


def buscar(trozo, vocabulario):
    """Busca un grupo de palabras (tokens de spaCy) entre los ingredientes."""
    opciones = [""]
    for token in trozo:
        formas = singulares(clave(token.text))
        formas.append(clave(token.lemma_))
        opciones = [f"{o} {f}".strip() for o in opciones for f in formas]
    for opcion in opciones:
        if opcion in vocabulario:
            return vocabulario[opcion]
    return None


def interpretar(frase, vocabulario):
    """Devuelve (lista de ingredientes, tipo de plato o None)."""
    doc = nlp(frase.lower())
    ingredientes = []
    tipo = None
    i = 0
    while i < len(doc):
        token = doc[i]
        texto = clave(token.text)
        # primero los nombres largos: "aceite de oliva" antes que "aceite"
        for largo in (4, 3, 2, 1):
            trozo = doc[i:i + largo]
            nombre = buscar(trozo, vocabulario) if len(trozo) == largo else None
            if nombre:
                break
        if texto in IGNORADAS:
            i += 1
            continue
        if texto in TIPOS:
            tipo = texto
            i += 1
            continue
        # corrector: solo palabras con contenido y de 4 letras o más
        if not nombre and token.is_alpha and not token.is_stop and len(texto) >= 4:
            # se prueba también en singular: "huebos" -> "huebo" -> "huevo"
            # primero, una palabra que suene igual: "poyo" -> "pollo"
            sonidos = {sonido(c): c for c in vocabulario if c not in IGNORADAS}
            for forma in singulares(texto):
                if sonido(forma) in sonidos:
                    nombre = vocabulario[sonidos[sonido(forma)]]
                    break
            for forma in [] if nombre else singulares(texto):
                parecidas = difflib.get_close_matches(
                    forma, vocabulario, n=1, cutoff=0.8)
                if parecidas:
                    nombre = vocabulario[parecidas[0]]
                    break
        if nombre:
            if nombre not in ingredientes:
                ingredientes.append(nombre)
            i += largo
        else:
            i += 1
    return ingredientes, tipo


def separar_negados(frase, vocabulario):
    """Devuelve (frase sin las negaciones, ingredientes negados, si se negó algo)."""
    frase = frase.lower()
    trozos = NEGACION.findall(frase)
    negados = []
    for trozo in trozos:
        for nombre in interpretar(trozo, vocabulario)[0]:
            if nombre not in negados:
                negados.append(nombre)
    return NEGACION.sub(" ", frase), negados, bool(trozos)


def cargar_ingredientes():
    """Lee los ingredientes de MySQL con el usuario de solo lectura."""
    import mysql.connector

    conexion = mysql.connector.connect(
        host="localhost",
        user="recipai_app",
        password=os.environ.get("DB_PASSWORD") or getpass.getpass("Contraseña: "),
        database="recipai",
    )
    cursor = conexion.cursor()
    cursor.execute("SELECT nombre FROM ingrediente")
    nombres = [fila[0] for fila in cursor.fetchall()]
    conexion.close()
    return nombres


if __name__ == "__main__":
    vocabulario = preparar(cargar_ingredientes())
    while True:
        frase = input("\n> ").strip()
        if not frase:
            break
        ingredientes, tipo = interpretar(frase, vocabulario)
        if ingredientes:
            print("Ingredientes:", ingredientes, "| Tipo:", tipo)
        else:
            print(FUERA_DE_TEMA)