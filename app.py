"""Servidor web de RecipAI. Arranca con: python app.py"""
import ast
import os
import re
from pathlib import Path

import mysql.connector
from flask import Flask, jsonify, request

from interprete import FUERA_DE_TEMA, interpretar, preparar, separar_negados
from recipai import SALUDOS, buscar_recetas, que_falta

app = Flask(__name__)


def leer_env():
    """Carga las variables del archivo .env, si existe."""
    ruta = Path(__file__).with_name(".env")
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
            if "=" in linea and not linea.startswith("#"):
                nombre, valor = linea.split("=", 1)
                os.environ.setdefault(nombre.strip(), valor.strip())


def conectar():
    return mysql.connector.connect(
        host="localhost",
        user=os.environ.get("DB_USER", "recipai_app"),
        password=os.environ["DB_PASSWORD"],
        database=os.environ.get("DB_NAME", "recipai"),
    )


def consultar(funcion):
    """Abre una conexión, ejecuta la función con su cursor y la cierra."""
    conexion = conectar()
    try:
        return funcion(conexion.cursor())
    finally:
        conexion.close()


def cargar_vocabulario(cursor):
    cursor.execute("SELECT nombre FROM ingrediente")
    return preparar([fila[0] for fila in cursor.fetchall()])


leer_env()
vocabulario = None


def detalle(cursor, filas, ingredientes):
    return [{"id": i, "nombre": n,
             "falta": que_falta(cursor, i, ingredientes) if faltan else []}
            for i, n, faltan, _ in filas]


def responder(cursor, frase, tipo_pendiente):
    """La misma lógica que el chat de consola, pero devolviendo datos."""
    resto, excluidos, hay_negacion = separar_negados(frase, vocabulario)
    ingredientes, tipo = interpretar(resto, vocabulario)
    if hay_negacion and not excluidos:
        return {"mensaje": "No he entendido qué ingrediente hay que evitar. "
                           "Escríbelo de otra forma.", "tipo": tipo_pendiente}
    if not ingredientes:
        limpia = re.sub(r"[^\w ]", "", frase.lower()).strip()
        if tipo:
            return {"mensaje": f"Vale, {tipo}. ¿Qué ingredientes tienes?", "tipo": tipo}
        if limpia in SALUDOS:
            return {"mensaje": "¡Hola! Dime qué ingredientes tienes."}
        if re.search(r"\b(cenar|comer|cocinar|desayunar)\b", limpia):
            return {"mensaje": "Claro. ¿Qué ingredientes tienes?"}
        return {"mensaje": FUERA_DE_TEMA}
    tipo = tipo or tipo_pendiente
    completas = buscar_recetas(cursor, ingredientes, tipo, excluidos,
                               solo_completas=True, limite=3)
    otras = []
    if not completas or completas[0][3] < len(ingredientes):
        ids = [r[0] for r in completas]
        mejor = completas[0][3] if completas else 0
        otras = buscar_recetas(cursor, ingredientes, tipo, excluidos)
        otras = [r for r in otras if r[0] not in ids and r[3] > mejor]
    entendido = "He entendido: " + ", ".join(ingredientes)
    if tipo:
        entendido += f" ({tipo})"
    if excluidos:
        entendido += ". Evito: " + ", ".join(excluidos)
    if not completas and not otras:
        entendido += ". No he encontrado ninguna receta con eso."
    return {"mensaje": entendido,
            "aviso": bool(excluidos),
            "completas": detalle(cursor, completas, ingredientes),
            "otras": detalle(cursor, otras, ingredientes)}


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.post("/recomendacion")
def recomendacion():
    global vocabulario
    datos = request.get_json(silent=True) or {}
    frase = str(datos.get("frase", "")).strip()[:300]
    if not frase:
        return jsonify(mensaje="Escribe qué ingredientes tienes.")

    def funcion(cursor):
        global vocabulario
        if vocabulario is None:
            vocabulario = cargar_vocabulario(cursor)
        return responder(cursor, frase, datos.get("tipo"))

    return jsonify(consultar(funcion))


@app.get("/receta/<int:receta_id>")
def receta(receta_id):
    def funcion(cursor):
        cursor.execute("SELECT instrucciones FROM receta WHERE id = %s", [receta_id])
        fila = cursor.fetchone()
        if not fila:
            return None
        cursor.execute(
            "SELECT texto_original FROM receta_ingrediente WHERE receta_id = %s",
            [receta_id])
        lineas = []
        for (texto,) in cursor.fetchall():
            lineas += [t for t in texto.split(" | ") if t not in lineas]
        try:
            pasos = ast.literal_eval(fila[0])
        except (ValueError, SyntaxError):
            pasos = None
        if not isinstance(pasos, list):
            pasos = fila[0].split("\n")
        # el dataset numera los pasos dentro del texto: se quita ese número
        pasos = [re.sub(r"^\d+\s+(?=[A-ZÁÉÍÓÚ¿¡])", "", str(p)) for p in pasos]
        return {"ingredientes": lineas, "pasos": pasos}

    datos = consultar(funcion)
    return (jsonify(datos), 200) if datos else (jsonify(error="No existe"), 404)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)