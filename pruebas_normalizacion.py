import sys

from normalizacion import analizar_linea, canonico

CASOS = [
    ("½ kilogramo de Carne picada", ["carne picada"]),
    ("6 unidades de Patatas", ["patata"]),
    ("3 cucharadas de aceite de oliva virgen extra", ["aceite de oliva"]),
    ("1 cucharadita de esencia de vainilla", ["esencia de vainilla"]),
    ("1 vaina de vainilla", ["esencia de vainilla"]),
    ("1 cucharada de extracto de vainilla", ["esencia de vainilla"]),
    ("Esencia de azahar", ["aroma de azahar"]),
    ("2 paltas maduras", ["aguacate"]),
    ("3 duraznos", ["melocotón"]),
    ("½ kg de papas", ["patata"]),
    ("2 jitomates", ["tomate"]),
    ("1 zucchini", ["calabacín"]),
    ("400 g de carne de res", ["carne de ternera"]),
    ("2 bistec de puerco", ["bistec de cerdo"]),
    ("1 pechuga de pollo", ["pechuga de pollo"]),
    ("2 alitas de pollo", ["alita de pollo"]),
    ("1 kilo de costillas de cerdo", ["costilla de cerdo"]),
    ("Hueso de jamón serrano", ["hueso de jamón"]),
    ("1 zancarrón", None),
    ("3 pechugas", None),
    ("500 g de cordero o pavo", None),
    ("1 cucharada de condimentos", None),
    ("250 g de crema", None),
    ("Pastilla de caldo", None),
    ("1 cucharada de crema ácida", ["crema ácida"]),
    ("1 taza de caldo de pollo", ["caldo de pollo"]),
    ("1 cucharada de salsa de soya", ["salsa de soja"]),
    ("30 gramos de copos de avena", ["copo de avena"]),
    ("1 puñado de miga de pan", ["miga de pan"]),
    ("30 gramos de Orejones de albaricoque", ["orejón de albaricoque"]),
    ("1 cucharada de pasta de wasabi", ["pasta de wasabi"]),
    ("Queso parmesano rallado", ["queso parmesano"]),
    ("Queso rallado", ["queso"]),
    ("100 g de parmesano", ["queso parmesano"]),
    ("2 lonchas de queso de cabra", ["queso de cabra"]),
    ("2 huevos de gallina", ["huevo"]),
    ("2 dientes de ajo", ["ajo"]),
    ("8 cucharadas rasas de mantequilla", ["mantequilla"]),
    ("1 cucharada de postre de sal", ["sal"]),
    ("100 centímetros cúbicos de vino blanco", ["vino"]),
    ("2 Atados de acelgas", ["acelga"]),
    ("la piel de 1 limón", ["limón"]),
    ("200 g de corazón de cerdo", ["corazón de cerdo"]),
    ("1/4 caballito de ron añejo", ["ron"]),
    ("Spray vegetal", ["aceite"]),
    ("2 bayas de pimienta", ["pimienta"]),
    ("1 astilla de canela", ["canela"]),
    ("1 hojita de cilantro", ["cilantro"]),
    ("1 cucharita de vinagre", ["vinagre"]),
    ("1½ litros de Refresco de limón", ["refresco de limón"]),
    ("Sal y pimienta al gusto", ["sal", "pimienta"]),
    ("Para las Albóndigas:", []),
    ("ligeramente batidas", []),
    ("2 Pkg. 7,5 onzas sopa de letras", ["sopa"]),
]


def resultado(linea):
    estado, palabras = analizar_linea(linea)
    if estado == "fallo":
        return None
    if estado == "ignorar":
        return []
    return [canonico(p) for p in palabras]


def main():
    fallos = 0
    for linea, esperado in CASOS:
        obtenido = resultado(linea)
        if obtenido != esperado:
            fallos += 1
            print("FALLO: %-48s esperado=%s obtenido=%s" % (linea, esperado, obtenido))
    print("%d casos, %d fallos" % (len(CASOS), fallos))
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
