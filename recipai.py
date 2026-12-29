"""Chat de consola de RecipAI: interpreta la frase y busca recetas."""
import getpass
import os
import re

import mysql.connector

from interprete import FUERA_DE_TEMA, interpretar, preparar, separar_negados

# Ingredientes que se dan por disponibles en cualquier casa
BASICOS = ["sal", "agua", "pimienta", "aceite", "aceite de oliva"]

SALUDOS = ["hola", "buenas", "kaixo", "hey", "buenos días", "buenos dias",
           "buenas tardes", "buenas noches"]


def marcas(lista):
    """Un %s por cada elemento, para las consultas parametrizadas."""
    return ", ".join(["%s"] * len(lista))


def buscar_recetas(cursor, ingredientes, tipo, excluidos=(),
                   solo_completas=False, limite=5):
    """Recetas que usan algo del usuario.

    Con solo_completas devuelve las que no necesitan comprar nada.
    Sin él, primero las que más ingredientes del usuario aprovechan.
    """
    tienes = ingredientes + [b for b in BASICOS if b not in excluidos]
    sql = f"""
        SELECT r.id, r.nombre,
               SUM(i.nombre NOT IN ({marcas(tienes)})) AS faltan,
               SUM(i.nombre IN ({marcas(ingredientes)})) AS usa
        FROM receta r
        JOIN receta_ingrediente ri ON ri.receta_id = r.id
        JOIN ingrediente i ON i.id = ri.ingrediente_id
        WHERE 1 = 1
    """
    valores = tienes + ingredientes
    if tipo:
        sql += " AND r.tipo_plato = %s"
        valores.append(tipo)
    # fuera las recetas con algo que el usuario no puede o no quiere usar
    for nombre in excluidos:
        sql += """
            AND NOT EXISTS (
                SELECT 1 FROM receta_ingrediente x
                JOIN ingrediente e ON e.id = x.ingrediente_id
                WHERE x.receta_id = r.id
                  AND CONCAT(' ', e.nombre, ' ') LIKE %s)
        """
        valores.append(f"% {nombre} %")
    sql += " GROUP BY r.id, r.nombre HAVING usa > 0"
    if solo_completas:
        sql += " AND faltan = 0 ORDER BY usa DESC"
    else:
        sql += " ORDER BY usa DESC, faltan"
    sql += " LIMIT %s"
    valores.append(limite)
    cursor.execute(sql, valores)
    # el dataset trae recetas repetidas: se deja una por nombre
    unicas = {}
    for fila in cursor.fetchall():
        unicas.setdefault(fila[1].lower(), fila)
    return list(unicas.values())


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


def listar(cursor, recetas, ingredientes):
    """Imprime cada receta y, si hace falta, lo que hay que comprar."""
    for receta_id, nombre, faltan, _ in recetas:
        print(f"- {nombre}")
        if faltan:
            falta = que_falta(cursor, receta_id, ingredientes)
            print("  Te falta:", ", ".join(falta))


def mostrar(cursor, ingredientes, tipo, excluidos):
    """Enseña lo que se entendió, las recetas completas y las casi completas."""
    print("He entendido:", ", ".join(ingredientes))
    if tipo:
        print("Tipo de plato:", tipo)
    if excluidos:
        print("Evito:", ", ".join(excluidos))
        print("Ojo: si es una alergia, revisa siempre los ingredientes.")
    completas = buscar_recetas(cursor, ingredientes, tipo, excluidos,
                               solo_completas=True, limite=3)
    if completas:
        print("\nPuedes hacer ya:")
        listar(cursor, completas, ingredientes)
    # si ninguna completa aprovecha todo, se ofrecen otras comprando algo
    if not completas or completas[0][3] < len(ingredientes):
        ids = [r[0] for r in completas]
        mejor = completas[0][3] if completas else 0
        otras = buscar_recetas(cursor, ingredientes, tipo, excluidos)
        otras = [r for r in otras if r[0] not in ids and r[3] > mejor]
        if otras:
            print("\nAprovechas más comprando algo:")
            listar(cursor, otras, ingredientes)
        elif not completas:
            print("No he encontrado ninguna receta con eso.")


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

    tipo_pendiente = None
    while True:
        frase = input("\n> ").strip()
        if not frase:
            break
        resto, excluidos, hay_negacion = separar_negados(frase, vocabulario)
        ingredientes, tipo = interpretar(resto, vocabulario)
        if hay_negacion and not excluidos:
            print("No he entendido qué ingrediente hay que evitar. Escríbelo de otra forma.")
            continue
        if not ingredientes:
            limpia = re.sub(r"[^\w ]", "", frase.lower()).strip()
            if tipo:
                tipo_pendiente = tipo
                print(f"Vale, {tipo}. ¿Qué ingredientes tienes?")
            elif limpia in SALUDOS:
                print("¡Hola! Dime qué ingredientes tienes.")
            elif re.search(r"\b(cenar|comer|cocinar|desayunar)\b", limpia):
                print("Claro. ¿Qué ingredientes tienes?")
            else:
                print(FUERA_DE_TEMA)
            continue
        tipo = tipo or tipo_pendiente
        tipo_pendiente = None
        mostrar(cursor, ingredientes, tipo, excluidos)
    conexion.close()


if __name__ == "__main__":
    main()