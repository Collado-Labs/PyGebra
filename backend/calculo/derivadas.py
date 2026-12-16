"""Reglas de derivación del AST y comprobación local en puntos singulares."""

import ast

import sympy as sp

from .limites import Conclusion, coinciden, lateral
from .simbolico import Dominio, X, VACIO, reducir, texto


def derivar(funcion):
    """Devuelve fórmula, conjunto donde se demostró válida y traza de reglas."""
    dominio_f = funcion.dominio
    dominio = Dominio(dominio_f.conjunto.interior, dominio_f.polos, dominio_f.pendientes)
    pasos = []

    def regla(nombre, original, derivada, condicion=""):
        pasos.append((nombre, f"D[{texto(original)}] = {texto(derivada)}. {condicion}".strip()))
        return derivada

    def nodo(n):
        nonlocal dominio
        u = funcion.nodos[n]
        if X not in u.free_symbols:
            return regla("Constante", u, sp.S.Zero)
        if isinstance(n, ast.Name):
            return regla("Variable", u, sp.S.One)
        if isinstance(n, ast.UnaryOp):
            du = nodo(n.operand)
            return regla("Linealidad", u, -du if isinstance(n.op, ast.USub) else du)
        if isinstance(n, ast.Call):
            a = funcion.nodos[n.args[0]]
            nombre = n.func.id
            if nombre == "sqrt" and not (u.is_Pow and u.exp == sp.S.Half):
                # Solo se elimina la raíz cuando el radicando es el cuadrado de una expresión no negativa.
                if u.is_polynomial(X):
                    original = sp.Pow(a, sp.S.Half, evaluate=False)
                    return regla("Raíz de un cuadrado", original, u.diff(X),
                                 f"√({texto(a)}) = {texto(u)} por no negatividad de la raíz.")
            da = nodo(n.args[0])
            if nombre == "abs" and (a.is_nonnegative or a.is_nonpositive):
                signo = 1 if a.is_nonnegative else -1
                return regla("Valor absoluto de signo fijo", sp.Abs(a, evaluate=False), signo * da,
                             f"En el dominio original, |{texto(a)}| = {texto(signo * a)}.")
            condicion = ""
            if nombre == "sqrt":
                dominio = dominio.restringir(a, ">")
                derivada, condicion = da / (2 * sp.sqrt(a)), "La regla requiere radicando positivo."
            elif nombre == "abs":
                dominio = dominio.restringir(a, "!=")
                derivada, condicion = da * sp.sign(a), "La regla de signo se aplica cuando el argumento es no nulo."
            else:
                derivada = da * {
                    "sin": lambda: sp.cos(a), "cos": lambda: -sp.sin(a),
                    "tan": lambda: 1 / sp.cos(a)**2, "exp": lambda: sp.exp(a),
                    "ln": lambda: 1 / a, "log": lambda: 1 / a,
                    "log10": lambda: 1 / (a * sp.log(10)),
                }[nombre]()
                if nombre == "log10":
                    condicion = "Usa log₁₀(u) = ln(u)/ln(10) con u > 0."
            return regla("Cadena", u, derivada, condicion)
        a, b = funcion.nodos[n.left], funcion.nodos[n.right]
        op = type(n.op)
        if (op is ast.Pow and not n.exponente_variable and b.is_Integer and b > 1
                and isinstance(n.left, ast.Call) and n.left.func.id == "abs"):
            interior = n.left.args[0]
            v = funcion.nodos[interior]
            if b.is_even:
                return regla("Potencia par del valor absoluto", u, b * v**(b - 1) * nodo(interior),
                             f"|{texto(v)}|^({texto(b)}) = ({texto(v)})^({texto(b)}) en todo el dominio.")
            return regla("Potencia del valor absoluto y cadena", u, b * sp.Abs(v)**(b - 1) * sp.sign(v) * nodo(interior),
                         "En el cero del argumento, el cociente incremental de |u|^n vale cero para n > 1.")
        da = nodo(n.left)
        if op is ast.Pow and not n.exponente_variable:
            return regla("Potencia entera y cadena", u, b * a**(b - 1) * da)
        db = nodo(n.right)
        if op is ast.Add:
            return regla("Suma", u, da + db)
        if op is ast.Sub:
            return regla("Diferencia", u, da - db)
        if op is ast.Mult:
            return regla("Múltiplo constante" if da == 0 or db == 0 else "Producto", u, da*b + a*db)
        if op is ast.Div:
            return regla("Cociente", u, (da*b - a*db) / b**2, f"Se conserva {texto(b)} ≠ 0.")
        if a == sp.E:
            return regla("Exponencial y cadena", u, u * db)
        return regla("Potencia con exponente variable", u, u * (db*sp.log(a) + b*da/a),
                     f"Con base {texto(a)} > 0, escribe u^v = exp(v·ln(u)) y aplica la cadena.")

    if dominio_f.conjunto == VACIO:
        return None, dominio, [("Dominio original", "La expresión no está definida en ningún real.")]
    if dominio.conjunto == VACIO:
        return None, dominio, [("Dominio original", "El dominio carece de intervalos abiertos.")]
    formula = nodo(funcion.real.arbol)
    if dominio.conjunto == VACIO:
        return None, dominio, pasos
    simplificada = reducir(formula)
    if formula != simplificada:
        pasos.append(("Forma equivalente", f"{texto(formula)} = {texto(simplificada)} en el dominio de validez."))
    return simplificada, dominio, pasos


def evaluar(funcion, formula, dominio, punto):
    definido = funcion.dominio.contiene(punto)
    if definido is not True:
        if definido is None:
            return Conclusion("no_determinado", regla="Dominio", razon="No se pudo certificar f en el punto."), None, ()
        if any(base.subs(X, punto).is_nonpositive for base in funcion.bases_variables):
            return Conclusion("fuera_de_alcance", regla="Potencia variable",
                              razon="La fórmula se demuestra en la rama de base estrictamente positiva."), None, ()
        return Conclusion("no_definida", regla="Dominio original",
                          razon="El punto está excluido del dominio de la herramienta."), None, ()
    imagen = funcion.expresion.subs(X, punto)
    if imagen.is_finite is not True or imagen.is_real is not True:
        return Conclusion("no_determinado", regla="Evaluación", razon="No se obtuvo un valor real finito de f."), None, ()
    dominio_f = funcion.dominio
    if (formula is not None and dominio.contiene(punto) is True and all(dominio_f.lado(punto, s) is True for s in (-1, 1))
            and all(dominio.lado(punto, s) is True for s in (-1, 1))):
        pendiente = formula.subs(X, punto)
        if pendiente.is_finite and pendiente.is_real:
            return Conclusion("exacto", pendiente, "Evaluación de la regla",
                              "Las reglas son válidas en un entorno del punto."), imagen, ()
    cociente = (funcion.expresion - imagen) / (X - punto)
    lados = tuple(lateral(cociente, dominio_f, punto, s) for s in (-1, 1))
    finitos = all(c.estado == "exacto" for c in lados)
    iguales = coinciden(lados[0].valor, lados[1].valor) if finitos else None
    if iguales is True:
        return Conclusion("exacto", lados[0].valor, "Cociente incremental",
                          "Los dos cocientes laterales tienen el mismo límite finito."), imagen, lados
    if (any(c.estado in {"sin_acercamiento", "infinito_positivo", "infinito_negativo"} for c in lados)
            or iguales is False):
        return Conclusion("no_derivable", regla="Cociente incremental",
                          razon="No se obtiene una pendiente bilateral finita."), imagen, lados
    return Conclusion("no_determinado", regla="Cociente incremental",
                      razon="Falta justificar al menos un cociente lateral."), imagen, lados
