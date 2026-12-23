"""Corpus de la exportación a PDF: resoluciones reales calculadas por las herramientas de la app.

Dos grupos que nunca se mezclan:

- ``GUIA``: ejercicios del banco académico con su número y su enunciado original (46 igualado a 0 y 47
  a 2, como se acordó). Solo se añade la expresión ``AB`` en el 59 y se marca en su título.
- ``LIMITE``: casos sintéticos para el contenido ancho y los estados raros. Sus números empiezan por
  «L» y su título dice qué ponen a prueba; no pertenecen a la guía.

``poblar`` resuelve cada caso con el cliente de Django (vistas, formularios y middleware sin cambios) y
arma los proyectos del cuaderno. Lo usan ``tests/test_exportacion.py`` (subconjuntos) y
``scripts/ejemplos_exportacion.py`` (los PDF de ejemplo).
"""

import re

from tests.test_determinantes_web import datos_det
from tests.test_matrices_web import datos_simbolos, matriz
from tests.test_matriz_inversa_web import datos_inversa

TOL = "10^-6"


def sistema(texto, metodo="gauss_jordan"):
    return {"tipo_entrada": "sistema", "sistema": texto, "metodo": metodo}


def iterativo(texto, metodo, limite, tolerancia=TOL, criterio="absoluto"):
    return {"tipo_entrada": "sistema", "sistema": texto, "metodo": metodo, "criterio": criterio,
            "tolerancia_iterativa": tolerancia, "max_iteraciones": str(limite), "inicial_iterativo": ""}


def raiz(funcion, tolerancia=TOL, criterio="absoluto", **extremos):
    return {"funcion": funcion, "precision": tolerancia, "criterio": criterio, "max_iteraciones": "200", **extremos}


def expresiones(lista, operandos):
    return datos_simbolos(lista[0], operandos, **{f"expresion_{i}": t for i, t in enumerate(lista[1:], 1)})


def _lineal(nombre, *componentes):
    return {"nombre": nombre, "tipo": "vector_lineal", "valor": list(componentes)}


def vectores(lista):
    return {"dimension": str(len(lista[0])), "cantidad": str(len(lista)),
            **{f"celda_v{i}_{fila}_0": str(v) for i, vector in enumerate(lista, 1) for fila, v in enumerate(vector)}}


def ax_b(a, b, metodo="gauss_jordan"):
    datos = {"filas": str(len(a)), "columnas": str(len(a[0])), "metodo": metodo}
    datos.update({f"celda_A_{i}_{j}": str(v) for i, fila in enumerate(a) for j, v in enumerate(fila)})
    datos.update({f"celda_b_{i}_0": str(v) for i, v in enumerate(b)})
    return datos


def conjuntos(expresion, *definiciones):
    datos = {"cantidad": str(len(definiciones)), "expresion": expresion, "accion": "calcular"}
    for i, (nombre, contenido) in enumerate(definiciones):
        datos.update({f"nombre_{i}": nombre, f"contenido_{i}": contenido, f"anterior_{i}": nombre})
    return datos


RUTAS = {
    "reduccion": "/matrices/reduccion/", "inversa": "/matrices/inversa/", "determinantes": "/matrices/determinantes/",
    "operaciones": "/matrices/operaciones/", "axb": "/matrices/ecuaciones/", "independencia": "/vectores/independencia/",
    "biseccion": "/metodos-numericos/metodos-cerrados/biseccion/", "regla": "/metodos-numericos/metodos-cerrados/regla-falsa/",
    "newton": "/metodos-numericos/metodos-abiertos/newton-raphson/", "secante": "/metodos-numericos/metodos-abiertos/secante/",
    "iterativos": "/metodos-numericos/metodos-iterativos/", "conjuntos": "/conjuntos/relaciones/",
    "cardinalidad": "/conjuntos/cardinalidad/", "bases": "/bases/conversion/", "romanos": "/romanos/conversion/",
    "frecuencias": "/estadistica/frecuencias/",
}

A20 = [[-4, 5, -4, 5], [-3, 3, -1, 3], [-3, 5, 1, -1], [1, -4, -1, -3]]
E12 = ("0.5x - 0.75y + 2z - (1/3)w = 181/60\n1.5x + y - 2.5z + (2/3)w = -0.75\n"
       "-x + 0.5y + (3/4)z - 2w = 7/30\n(2/3)x - 2y + 0.5z + 1.25w = 253/120")
E13 = "12x + 6y + 4z + 3w = 9\n30x + 20y + 15z + 12w = 23\n20x + 15y + 12z + 10w = 16\n105x + 84y + 70z + 60w = 87"
E17 = ("2x₁ + (2/3)x₂ − (1/2)x₃ + x₄ = 2\n(3/4)x₁ + x₂ + (2/5)x₃ − x₄ = 1\n"
       "x₁ − (1/3)x₂ + 2x₃ + (1/2)x₄ = 5\n2x₁ + x₂ + (1/4)x₃ + (3/2)x₄ = 6")
E52 = ("x₁ + 2x₂ − x₃ + x₄ + x₅ = 6\n2x₁ − x₂ + x₃ + 3x₄ − x₅ = 2\n"
       "3x₁ + x₂ + 2x₃ − x₄ + 2x₅ = 9\nx₁ + 3x₂ + x₃ + 2x₄ + x₅ = 8")
E51 = ("x₁ + x₂ + x₃ + x₄ = 10\n2x₁ − x₂ + x₃ + 2x₄ = 7\nx₁ + 2x₂ − x₃ + x₄ = 4\n"
       "3x₁ + x₂ + 2x₃ + 3x₄ = 17\n2x₁ + 3x₂ + x₃ + 3x₄ = 14")
M59 = (matriz("A", [[1, 2, 0, -1], [3, -2, 4, 1], [0, 5, -3, 2]]), matriz("B", [[-1, 0, 2, 3], [2, 1, -1, 0], [4, -2, 1, -3]]),
       matriz("C", [[2, 1, -2, 0], [-1, 3, 0, 2], [1, 0, 4, -1]]))

# (sección, número, título, enunciado, [(clave, ruta, POST)])
GUIA = [
    ("Parte I. Sistemas de ecuaciones lineales", "12", "",
     "Resuelva el sistema lineal de cuatro incógnitas operando de forma exacta (mediante fracciones) o conservando al menos "
     "ocho cifras significativas según las orientaciones generales.", [("g12", "reduccion", sistema(E12))]),
    ("Parte I. Sistemas de ecuaciones lineales", "13", "", "Resuelva el siguiente sistema lineal.",
     [("g13", "reduccion", sistema(E13)), ("g13gs", "iterativos", iterativo(E13, "gauss_seidel", 150))]),
    ("Parte I. Sistemas de ecuaciones lineales", "15", "Coeficientes fraccionarios", "", []),
    ("Parte I. Sistemas de ecuaciones lineales", "17", "Fracciones propias e impropias", "",
     [("g17", "iterativos", iterativo(E17, "comparar_iterativos", 100))]),
    ("Parte II. Determinante e inversa de matrices", "20", "",
     "Dada la matriz A, calcule su determinante y su matriz inversa.",
     [("g20d", "determinantes", datos_det(A20, metodo="reduccion")), ("g20i", "inversa", datos_inversa(A20, verificar="on"))]),
    ("Parte III. Ecuaciones no lineales", "30", "",
     "Resuelva numéricamente la ecuación x³ − 4x − 9 = 0. Localice una raíz real y determine un intervalo inicial que "
     "permita sustentar la búsqueda. Explique por qué el intervalo o los valores iniciales seleccionados son apropiados.",
     [("g30", "biseccion", raiz("x³ − 4x − 9", a="2", b="3"))]),
    ("Parte III. Ecuaciones no lineales", "41", "", "Ecuación: e(−x) + cos(x) = 0.5. Método sugerido: Secante.",
     [("g41", "secante", raiz("e^(−x) + cos(x) = 0.5", x0="1", x1="1.5"))]),
    ("Parte III. Ecuaciones no lineales", "42", "", "Ecuación: x² − 3 sen(x) − ln(x + 2) = 0. Método sugerido: Newton-Raphson",
     [("g42", "newton", raiz("x² − 3sen(x) − ln(x + 2)", x0="2"))]),
    ("Parte IV. Ecuaciones fraccionarias y funciones compuestas", "46", "",
     "Ecuación: √(2x³/(x − 3)) = 0. Método sugerido: Falsa posición.", [("g46", "regla", raiz("√(2x^3/(x − 3))", a="-1", b="0"))]),
    ("Parte IV. Ecuaciones fraccionarias y funciones compuestas", "47", "",
     "Ecuación: e(1/x) + 2x / tan(x) = 2. Método sugerido: Newton", [("g47", "newton", raiz("e^(1/x) + 2x/tan(x) = 2", x0="1.5"))]),
    ("Parte V. Sistemas rectangulares", "51", "Distribución de carga entre cuatro centros",
     "Determine si las cinco condiciones pueden satisfacerse simultáneamente. Si el sistema es incompatible, identifique la contradicción.",
     [("g51", "reduccion", sistema(E51))]),
    ("Parte V. Sistemas rectangulares", "52", "Balance de materiales en cinco procesos", "La solución general si el sistema es compatible.",
     [("g52", "reduccion", sistema(E52))]),
    ("Parte VI. Operaciones con matrices", "59", "Matrices de orden 3×4 (con AB añadida para un error parcial)",
     "Calcule A + B, B − C y A + B + C.", [("g59", "operaciones", expresiones(("A + B", "B - C", "A + B + C", "AB"), M59))]),
    ("Parte VII. Independencia lineal", "63", "Cuatro vectores en R⁴",
     "Determine la independencia lineal mediante reducción por filas. Si son dependientes, exprese un vector como "
     "combinación lineal de los restantes.", [("g63", "independencia", vectores(((1, 2, 0, 1), (0, 1, 1, -1), (2, 0, 1, 3), (1, 3, 1, 0))))]),
]

_H7 = [[1 if i == j else (i + 2 * j) % 5 - 2 for j in range(7)] for i in range(7)]
def _ecuacion(coeficientes, termino):
    """«(3/2)x1 - (2/3)x2 + …»: fracciones positivas entre paréntesis y el signo fuera, como pide el parser."""
    texto = ""
    for j, (p, q) in enumerate(coeficientes, 1):
        if p == 0:
            continue
        signo = "-" if p < 0 else "+"
        texto += (f" {signo} " if texto else ("-" if p < 0 else "")) + f"({abs(p)}/{q})x{j}"
    return f"{texto} = {termino}"


_SISTEMA_6X9 = "\n".join(_ecuacion([((3 * i + j) % 7 - 3, j % 3 + 2) for j in range(9)], f"{i - 2}/7") for i in range(6))
_DIAG10 = "\n".join(" + ".join(f"{20 if i == j else (i + j) % 3 + 1}x{j + 1}" for j in range(10)) + f" = {i + 1}" for i in range(10))
_M6 = lambda k: [[(k * (i + 2) + 3 * j) % 11 - 5 for j in range(6)] for i in range(6)]  # noqa: E731
_A20 = [["-2/3", 5], [1, -2]]
_B20 = {f"celda_B_{i}_{j}": str(x) for i, fila in enumerate([[2, 1], [4, 3]]) for j, x in enumerate(fila)}

LIMITE = [
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L1", "Inversa 7×7: matrices aumentadas de 14 columnas", "",
     [("l1", "inversa", datos_inversa(_H7, verificar="on"))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L2", "Sistema 6×9 con fracciones: matrices de 10 columnas", "",
     [("l2", "reduccion", sistema(_SISTEMA_6X9))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L3", "Jacobi y Gauss-Seidel con 10 incógnitas: tabla de 13 columnas", "",
     [("l3", "iterativos", iterativo(_DIAG10, "comparar_iterativos", 60))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L4", "Operaciones con matrices 6×6: desarrollo ancho y producto", "",
     [("l4", "operaciones", expresiones(("A + B - C", "2A - 3B + C", "AB", "Aᵀ + B"),
                                         (matriz("A", _M6(2)), matriz("B", _M6(3)), matriz("C", _M6(5)))))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L5", "Función extensa con fracciones y radicales anidados", "",
     [("l5", "biseccion", raiz("ln(x + 1)/(x² − 4) + sen(x)·e^(x/2)/(1 + x²) − √(x + 3)/(2 + cos(x)) = −0.1", a="0", b="1.9"))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L6", "Criterio porcentual y Newton sin convergencia", "",
     [("l6a", "regla", raiz("x³ − 2x − 5", tolerancia="0.01%", criterio="porcentual", a="2", b="3")),
      ("l6b", "newton", raiz("x^(1/3)", x0="0.5"))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L7", "Ax = b: única, infinitas e inconsistente", "",
     [("l7a", "axb", ax_b([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]], [8, -11, -3])),
      ("l7b", "axb", ax_b([[1, 2, 3], [2, 4, 6], [1, 1, 1]], [6, 12, 3])),
      ("l7c", "axb", ax_b([[1, 1], [2, 2]], [1, 3]))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L8", "Determinantes: cofactores 4×4, Sarrus, LU y 2×2", "",
     [("l8a", "determinantes", datos_det(A20, metodo="cofactores")),
      ("l8b", "determinantes", datos_det([[2, -1, 3], [0, 4, 1], [5, 2, -2]], metodo="sarrus")),
      ("l8c", "determinantes", datos_det([[4, 3, 2, 1], [8, 7, 5, 3], [4, 6, 8, 9], [12, 9, 7, 6]], metodo="lu")),
      ("l8d", "determinantes", datos_det([[3, -7], [5, 2]], metodo="directo_2x2"))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L9", "Conjuntos: Venn de tres conjuntos, intervalos y potencia", "",
     [("l9a", "conjuntos", conjuntos("(A ∪ B) ∖ C", ("A", "{1,2,3,4,7,8,9,10}"), ("B", "{3,4,5,11,12}"), ("C", "{1,4,6,12}"))),
      ("l9b", "conjuntos", conjuntos("A ∩ B", ("A", "intervalo(0, 5, cerrado, abierto)"), ("B", "intervalo(2, inf, abierto, abierto)"))),
      ("l9c", "conjuntos", conjuntos("potencia(A)", ("A", "{1,2,3}"))),
      ("l9d", "conjuntos", conjuntos("A ⊆ B", ("A", "{1,2}"), ("B", "{1,2,3}")))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L10", "Cardinalidad por regiones con tres conjuntos", "",
     [("l10", "cardinalidad", {"numero": "3", "modo": "regiones", "expresion": "(A ∪ B) ∩ C",
                               **{f"region_{m}": str(m * 3 + 1) for m in range(1, 8)}, "universo": "", "accion": "calcular"})]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L11", "Bases: fracción periódica, hexadecimal y entero grande", "",
     [("l11a", "bases", {"numero": "0.1", "base_origen": "10", "bases_destino": ["2", "16"]}),
      ("l11b", "bases", {"numero": "3FA.8", "base_origen": "16", "bases_destino": ["10", "2", "8"]}),
      ("l11c", "bases", {"numero": "123456789", "base_origen": "10", "bases_destino": ["2"]})]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L12", "Números romanos en ambas direcciones", "",
     [("l12a", "romanos", {"direccion": "decimal_a_romano", "numero": "3999"}),
      ("l12b", "romanos", {"direccion": "romano_a_decimal", "numero": "MMXXVI"})]),
    # Contraejemplos de tests/test_fiabilidad_raices.py (#168): tolerancias cumplidas sin raíz, signo sin
    # certificar, cero de máquina sin verificar y una cota certificada pese a la cancelación.
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L13", "Certificación de raíces: contraejemplos del #168", "",
     [("l13a", "newton", raiz("x^2-2*x+1.000000000001", x0="1.000002")),
      ("l13b", "secante", raiz("x^2-2*x+1.000000000001", x0="1.000004", x1="1.000002")),
      ("l13c", "biseccion", raiz("cos(1e-70)-1", a="0", b="2")),
      ("l13d", "newton", raiz("cos(1e-70)-1", x0="1")),
      ("l13e", "biseccion", raiz("(10000000000000000+x)-10000000000000000-1.5", a="0", b="2"))]),
    # Clasificación exacta del #170: un sistema sin solución que en float casi coincide y uno con infinitas.
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L14", "Jacobi y Gauss-Seidel: compatibilidad exacta", "",
     [("l14a", "iterativos", iterativo("x + y = 1\nx + y = 1.000001", "jacobi", 50)),
      ("l14b", "iterativos", iterativo("x + y = 2\n2x + 2y = 4", "gauss_seidel", 50)),
      # Solución x = 0: el cambio relativo queda indefinido, pero el residuo exacto es cero.
      ("l14c", "iterativos", iterativo("2x + y = 0\nx + 3y = 0", "jacobi", 50, criterio="relativo"))]),
    # Modalidades de Operaciones (#172, MAT-09): igualdades constantes, cero, cancelaciones y fracciones en un
    # lote con un error; igualdades numéricas e incomparables; determinación; combinación; una subexpresión.
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L15", "Operaciones: igualdades, determinación y combinación", "",
     [("l15a", "operaciones", expresiones(("u = v", "u = w", "s - s = z", "s - s + u = v", "u +"), (
         _lineal("u", "2", "-1/2"), _lineal("v", "2", "-1/2"), _lineal("w", "3", "-1/2"), _lineal("z", "0", "0"),
         _lineal("s", "x1", "x2"), _lineal("t", "1/2x1 - 3", "x2")))),
      ("l15b", "operaciones", expresiones(("AB = BA", "A(u + v) = Au + Av", "A = u"), (
          matriz("A", [[1, 2], [3, 4]]), matriz("B", [[0, 1], [1, 0]]),
          {"nombre": "u", "tipo": "vector", "valor": [1, 2]}, {"nombre": "v", "tipo": "vector", "valor": [3, -1]}))),
      ("l15c", "operaciones", expresiones(("Ax = b",), (
          {"nombre": "A", "tipo": "matriz_desconocida", "filas": 2, "columnas": 2},
          {"nombre": "x", "tipo": "vector_simbolico", "filas": 2}, _lineal("b", "3x1 - 2x2", "1/2x1 + 4x2")))),
      ("l15d", "operaciones", expresiones(("x1 u + x2 v = b",), (
          {"nombre": "u", "tipo": "vector", "valor": [1, 2]}, {"nombre": "v", "tipo": "vector", "valor": [2, 4]},
          {"nombre": "b", "tipo": "vector", "valor": [1, 1]}))),
      # «Calcular solo esta parte» sobre A + B dentro de A + B + C.
      ("l15e", "operaciones", {**expresiones(("A + B + C",), (matriz("A", [[1, 2]]), matriz("B", [[3, 4]]),
                                                              matriz("C", [[5, 6]]))), "nodo": "0.0"})]),
    # Ax = b por LU y por Cramer: su procedimiento (no el de Gauss-Jordan) y los casos en que no se aplican.
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L16", "Ax = b por LU y por la Regla de Cramer", "",
     [("l16a", "axb", ax_b([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]], [8, -11, -3], "lu")),
      ("l16b", "axb", ax_b([[1, 2], [2, 4]], [1, 3], "lu")),
      ("l16c", "axb", ax_b([[0, 1], [1, 0]], [2, 3], "lu")),
      ("l16d", "axb", ax_b([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]], [8, -11, -3], "cramer")),
      ("l16e", "axb", ax_b([[1, 2], [2, 4]], [1, 3], "cramer"))]),
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L17", "Inversa 2×2: regla directa y aplicaciones", "",
     [("l17a", "inversa", datos_inversa([[2, 1], [5, 3]], "directo_2x2", verificar="on")),
      ("l17b", "inversa", datos_inversa([[1, 2], [2, 4]], "directo_2x2")),
      # Aplicaciones y propiedades: (Aᵀ)⁻¹ = (A⁻¹)ᵀ, (AB)⁻¹ con B sin inversa y x = A⁻¹b.
      ("l17c", "inversa", datos_inversa([[2, 1], [5, 3]], funcion_adicional="traspuesta")),
      ("l17d", "inversa", datos_inversa([[2, 1], [5, 3]], funcion_adicional="producto", celda_B_0_0="1", celda_B_0_1="2",
                                        celda_B_1_0="2", celda_B_1_1="4")),
      ("l17e", "inversa", datos_inversa([[2, 1], [5, 3]], funcion_adicional="vector", celda_b_0_0="1", celda_b_1_0="2"))]),
    # Reauditoría del PDF (RPDF-01, 02 y 07): raíces a menos de un ulp de un extremo binario, potencias cuya base
    # no es un átomo y una medida a ambos lados de la tolerancia.
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L18", "Extremos binarios, potencias y umbrales del criterio", "",
     [("l18a", "biseccion", raiz("x-0.100000000000000001", "1e-6", a="0", b="0.1", max_iteraciones="60")),
      ("l18b", "biseccion", raiz("x+0.100000000000000001", "1e-6", a="-0.1", b="0", max_iteraciones="60")),
      ("l18c", "biseccion", raiz("x-0.1000000000000000055511151231257827021181583404541015625", a="0.1", b="2")),
      ("l18d", "biseccion", raiz("exp(x)^2=3", a="0", b="2")),
      ("l18e", "biseccion", raiz("(2e-1)^2*x=1", a="0", b="40")),
      ("l18f", "biseccion", raiz("x^2-3", "0.00006102", a="1", b="2", max_iteraciones="14")),
      ("l18g", "biseccion", raiz("x^2-3", "0.00006104", a="1", b="2", max_iteraciones="14")),
      # La longitud final 1/16384 igual a la tolerancia: Bisección exige «<», así que no se cumple.
      ("l18h", "biseccion", raiz("x^2-3", "0.00006103515625", a="1", b="2", max_iteraciones="14"))]),
    # RPDF-03, 04 y 08: tablas completas de Bisección con criterio relativo y porcentual, y Newton en una cúspide
    # (√(x²) = |x|: derivada «x/|x| − 2» no evaluable en 0) junto a sus dos controles de MAT-08.
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L19", "Tablas de Bisección y derivadas de Newton archivadas", "",
     [("l19a", "biseccion", raiz("x^2-5/2", "1e-8", "relativo", a="1", b="2", max_iteraciones="20")),
      ("l19b", "biseccion", raiz("x^2-5/2", "0.007%", "porcentual", a="1", b="2", max_iteraciones="20")),
      ("l19c", "newton", raiz("sqrt(x^2)-2x+1", x0="0", max_iteraciones="60")),
      ("l19d", "newton", raiz("sqrt(x^4)-2x+1", x0="0")),
      ("l19e", "newton", raiz("abs(x)-2x+1", x0="0"))]),
    # RPDF-05 y 09: aplicaciones de la regla directa 2×2 (cada inversión adicional con su método) y la
    # determinación de X en ambos órdenes (se agrupa u, a la izquierda o a la derecha).
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L20", "Inversa directa en sus aplicaciones y determinación", "",
     [("l20a", "inversa", datos_inversa(_A20, "directo_2x2", funcion_adicional="producto", **_B20)),
      ("l20b", "inversa", datos_inversa(_A20, "directo_2x2", funcion_adicional="inversa_inversa")),
      ("l20c", "inversa", datos_inversa(_A20, "directo_2x2", funcion_adicional="traspuesta")),
      ("l20d", "inversa", datos_inversa(_A20, "directo_2x2", funcion_adicional="producto", celda_B_0_0="1", celda_B_0_1="2",
                                        celda_B_1_0="2", celda_B_1_1="4")),
      ("l20e", "inversa", datos_inversa(_A20, "gauss_jordan", funcion_adicional="producto", **_B20)),
      ("l20f", "operaciones", expresiones(("u = Xv", "Xv = u"), (
          {"nombre": "X", "tipo": "matriz_desconocida", "filas": 2, "columnas": 2},
          {"nombre": "v", "tipo": "vector_simbolico", "filas": 2}, _lineal("u", "2v1 - v2", "3v2"))))]),
    # RPDF-06: una cota relativa finita enorme (≈5 × 10³⁰⁶) cuyo porcentaje desborda float · 100, la vecina por debajo
    # del límite (≈5 × 10³⁰⁴) y una resolución ordinaria en el mismo proyecto.
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L21", "Porcentajes extremos en un proyecto mixto", "",
     [("l21a", "biseccion", raiz("x-1", "0.01%", "porcentual", a="1e-300", b="1e7", max_iteraciones="1")),
      ("l21b", "biseccion", raiz("x-1", "0.01%", "porcentual", a="1e-298", b="1e7", max_iteraciones="1")),
      ("l21c", "biseccion", raiz("x^2-2", a="1", b="2"))]),
    # Revalidación de la ronda 5 (R5-01 y R5-02): tolerancias escritas que el motor convierte al mismo umbral binario
    # que la longitud final 1/16384, y abscisas cuyo decimal escrito no es el número de máquina evaluado (los cuatro
    # métodos, una abscisa diminuta y un intervalo de dos números de máquina contiguos).
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L22", "Abscisas evaluadas y tolerancias efectivas", "",
     [("l22a", "biseccion", raiz("x^2-3", "0.000061035156250000000001", a="1", b="2", max_iteraciones="14")),
      ("l22b", "biseccion", raiz("x^2-3", "0.000061035156249999999999", a="1", b="2", max_iteraciones="14")),
      ("l22c", "regla", raiz("x^3-0.100000000000000001^3", "1e-6", a="0", b="0.1", max_iteraciones="8")),
      ("l22d", "newton", raiz("x-0.100000000000000001", x0="0.1")),
      ("l22e", "secante", raiz("x-0.100000000000000001", x0="0", x1="0.1")),
      ("l22f", "biseccion", raiz("x-3e-30", "1e-40", a="1e-30", b="1e-29", max_iteraciones="5")),
      ("l22g", "biseccion", raiz("x^2-2", a="1.4142135623730950", b="1.4142135623730951", max_iteraciones="5"))]),
    # Frecuencias: las tres variables, categorías de 80 caracteres (con y sin espacios), 60 valores y más de 100 datos.
    ("Casos límite (sintéticos, no pertenecen a la guía)", "L23", "Tablas de frecuencias", "",
     [("l23a", "frecuencias", {"variable": "Color", "definicion": "Color elegido", "tipo": "nominal", "datos": "rojo\nazul\n\nrojo\n"}),
      ("l23b", "frecuencias", {"variable": "Acuerdo", "tipo": "ordinal", "escala": "Nada\nPoco\nMucho", "datos": "Mucho\nNada\nMucho\n"}),
      ("l23c", "frecuencias", {"variable": "V" * 80, "tipo": "ordinal", "definicion": "d" * 400,
                               "escala": "\n".join(("Categoría larga " * 6)[:78] + str(i) for i in range(3)) + "\n" + "W" * 80,
                               "datos": "\n".join([("Categoría larga " * 6)[:78] + str(i) for i in range(3)] + ["W" * 80] * 7)}),
      ("l23d", "frecuencias", {"variable": "Medida", "tipo": "numerico", "decimal": "coma",
                               "datos": "\n".join(f"{i % 59},5" for i in range(150)) + "\n-1/3"})]),
]


def resolver(cliente, cuaderno, ruta, datos):
    """Resuelve un POST y devuelve el id de la resolución guardada (o None). Confirma el costo si la app lo pide."""
    antes = {f["id"] for f in cuaderno.listar()}
    respuesta = cliente.post(RUTAS[ruta], datos)
    contexto = getattr(respuesta, "context", None) or {}
    confirmacion = contexto.get("confirmacion") if hasattr(contexto, "get") else None
    if confirmacion and confirmacion.get("firma"):
        respuesta = cliente.post(RUTAS[ruta], {**datos, "confirmacion": confirmacion["firma"]})
    nuevas = [f["id"] for f in cuaderno.listar() if f["id"] not in antes]
    if nuevas:
        return nuevas[0]
    # El mismo cálculo ya estaba en el cuaderno (no se guarda dos veces): su aviso dice cuál es.
    existente = re.search(r"exportar/\?resolucion=(\d+)", respuesta.content.decode("utf-8", "replace"))
    return int(existente.group(1)) if existente else None


def poblar(cliente, cuaderno, plan, nombre_proyecto, objetivo=None):
    """Un proyecto con ``plan`` resuelto: secciones, ejercicios con enunciado y referencias. Devuelve (proyecto, ids, fallidos)."""
    proyecto = cuaderno.crear_proyecto(nombre_proyecto, objetivo=objetivo)
    secciones, ids, fallidos = {}, {}, []
    for titulo_seccion, numero, titulo, enunciado, casos in plan:
        if titulo_seccion not in secciones:
            secciones[titulo_seccion] = cuaderno.crear_seccion(proyecto, titulo_seccion)
        ejercicio = cuaderno.crear_ejercicio(titulo, proyecto=proyecto, seccion=secciones[titulo_seccion], numero=numero,
                                             enunciado=enunciado)
        presentes = []
        for clave, ruta, datos in casos:
            identificador = resolver(cliente, cuaderno, ruta, datos)
            if identificador is None:
                fallidos.append(clave)
            else:
                ids[clave] = identificador
                presentes.append(identificador)
        if presentes:
            cuaderno.anadir(presentes, ejercicio)
    return proyecto, ids, fallidos
