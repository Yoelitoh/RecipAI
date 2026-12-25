"""Chat de consola de RecipAI: interpreta la frase y busca recetas."""
import getpass
import os

import mysql.connector

from interprete import FUERA_DE_TEMA, interpretar, preparar

# Ingredientes que se dan por disponibles en cualquier casa
BASICOS = ["sal", "agua", "pimienta", "aceite", "aceite de oliva"]

SALUDOS = ["hola", "buenas", "kaixo", "hey"]


def marcas(lista):
    """Un %s por cada elemento, para las consultas parametrizadas."""
    return ", ".join(["%s"] * len(lista))


def buscar_recetas(cursor, ingredientes, tipo, limite=5):
    """Recetas que usan algo del usuario, primero a las que menos les falta."""
    tienes = ingredientes + BASICOS
    sql = f"""
        SELECT r.id, r.nombre,
               SUM(i.nombre NOT IN ({marcas(tienes)})) AS faltan,
               SUM(i.nombre IN ({marcas(ingredientes)})) AS usa
        FROM receta r
        JOIN receta_ingrediente ri ON ri.receta_id = r.id
        JOIN ingrediente i ON i.id = ri.ingrediente_id
    """
    valores = tienes + ingredientes
    if tipo:
        sql += " WHERE r.tipo_plato = %s"
        valores.append(tipo)
    sql += """
        GROUP BY r.id, r.nombre
        HAVING usa > 0
        ORDER BY faltan, usa DESC
        LIMIT %s
    """
    valores.append(limite)
    cursor.execute(sql, valores)
    recetas = cursor.fetchall()
    completas = [r for r in recetas if r[2] == 0]
    return completas or recetas


def que_falta(cursor, receta_id, ingredientes):
    """Nombres de los ingredientes de la receta que habría que comprar."""
    tienes = ingredientes + BASICOS
    cursor.execute(
        f"""SELECT i.nombre
            FROM receta_ingrediente ri
            JOIN ingrediente i ON i.id = ri.ingrediente_id
            WHERE ri.receta_id = %s AND i.nombre NOT IN ({marcas(tienes)})""",
        [receta_id] + tienes,
    )
    return [fila[0] for fila in cursor.fetchall()]


def main():
    conexion = mysql.connector.connect(
        host="localhost",
        user="recipai_app",
        password=os.environ.get("DB_PASSWORD") or getpass.getpass("Contraseña: "),
        database="recipai",
    )
    cursor = conexion.cursor()
    cursor.execute("SELECT nombre FROM ingrediente")
    vocabulario = preparar([fila[0] for fila in cursor.fetchall()])

    while True:
        frase = input("\n> ").strip()
        if not frase:
            break
        ingredientes, tipo = interpretar(frase, vocabulario)
        if not ingredientes:
            if tipo:
                print(f"Vale, {tipo}. ¿Qué ingredientes tienes?")
            elif frase.lower() in SALUDOS:
                print("¡Hola! Dime qué ingredientes tienes.")
            else:
                print(FUERA_DE_TEMA)
            continue
        recetas = buscar_recetas(cursor, ingredientes, tipo)
        if not recetas:
            print("No he encontrado ninguna receta con eso.")
        for receta_id, nombre, faltan, _ in recetas:
            print(f"- {nombre}")
            if faltan:
                falta = que_falta(cursor, receta_id, ingredientes)
                print("  Te falta:", ", ".join(falta))
    conexion.close()


if __name__ == "__main__":
    main()
