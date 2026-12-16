"""Álgebra exacta de polinomios reales con coeficientes racionales y tamaño acotado."""

import ast
from fractions import Fraction
import tokenize

from .funciones_reales import SIGNOS_MATEMATICOS, explicitar_productos, normalizar_potencias

GRADO_ENTRADA = 12
GRADO_TRABAJO = 48
SUPERINDICES = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


class FueraDeDominio(ValueError):
    """La sintaxis tiene restricciones que un polinomio no representa."""


class PresupuestoPolinomio(ValueError):
    """Se agotó el tamaño de trabajo permitido."""


class Polinomio:
    def __init__(self, variables, terminos):
        self.variables = tuple(variables)
        self.terminos = {m: c for m, c in terminos.items() if c}
        if len(self.terminos) > 500 or any(
            sum(m) > GRADO_TRABAJO or max(c.numerator.bit_length(), c.denominator.bit_length()) > 512
            for m, c in self.terminos.items()
        ):
            raise PresupuestoPolinomio("Se agotó el presupuesto de álgebra exacta para estas expresiones.")

    @classmethod
    def constante(cls, variables, valor=0):
        return cls(variables, {(0,) * len(variables): Fraction(valor)})

    @classmethod
    def variable(cls, variables, nombre):
        return cls(variables, {tuple(int(x == nombre) for x in variables): Fraction(1)})

    @property
    def constante_si_existe(self):
        monomio = (0,) * len(self.variables)
        if not self.terminos or self.terminos.keys() == {monomio}:
            return self.terminos.get(monomio, Fraction(0))
        return None

    def depende_de(self, nombre):
        indice = self.variables.index(nombre)
        return any(m[indice] for m in self.terminos)

    def __bool__(self):
        return bool(self.terminos)

    def __add__(self, otro):
        terminos = self.terminos.copy()
        for m, c in otro.terminos.items():
            terminos[m] = terminos.get(m, 0) + c
        return Polinomio(self.variables, terminos)

    def __sub__(self, otro):
        return self + otro.escalar(-1)

    def __mul__(self, otro):
        if len(self.terminos) * len(otro.terminos) > 8000:
            raise PresupuestoPolinomio("El producto supera el presupuesto de álgebra exacta.")
        terminos = {}
        for m, c in self.terminos.items():
            for n, d in otro.terminos.items():
                producto = tuple(a + b for a, b in zip(m, n))
                terminos[producto] = terminos.get(producto, 0) + c * d
        return Polinomio(self.variables, terminos)

    def escalar(self, valor):
        return Polinomio(self.variables, {m: c * valor for m, c in self.terminos.items()})

    def potencia(self, exponente):
        resultado = self.constante(self.variables, 1)
        base = self
        while exponente:
            if exponente % 2:
                resultado = resultado * base
            exponente //= 2
            if exponente:
                base = base * base
        return resultado

    def derivar(self, nombre):
        i = self.variables.index(nombre)
        return Polinomio(self.variables, {m[:i] + (m[i] - 1,) + m[i + 1:]: m[i] * c
                                          for m, c in self.terminos.items() if m[i]})

    def integrar(self, nombre):
        i = self.variables.index(nombre)
        return Polinomio(self.variables, {m[:i] + (m[i] + 1,) + m[i + 1:]: c / (m[i] + 1)
                                          for m, c in self.terminos.items()})

    def agrupar(self, nombre):
        """Coeficientes de cada potencia de una variable, en el mismo espacio de variables."""
        i = self.variables.index(nombre)
        grupos = {}
        for m, c in self.terminos.items():
            grupos.setdefault(m[i], {})[m[:i] + (0,) + m[i + 1:]] = c
        return {n: Polinomio(self.variables, terminos) for n, terminos in grupos.items()}

    def evaluar(self, **valores):
        """Usa coordenadas racionales para conservar la exactitud incluso al muestrear."""
        total = 0
        for m, c in self.terminos.items():
            termino = c
            for nombre, n in zip(self.variables, m):
                if n:
                    termino *= valores[nombre] ** n
            total += termino
        return total

    def evaluador_en(self, variable, **fijas):
        """Evalúa una columna de la malla. Usa racionales para las coordenadas fijas y la libre."""
        # Al recorrer y, los coeficientes que dependen de x y z se calculan una sola vez.
        coeficientes = {n: p.evaluar(**fijas) for n, p in self.agrupar(variable).items()}
        constante = coeficientes.pop(0, 0)

        def evaluar(valor):
            return sum((c * valor**n for n, c in coeficientes.items()), constante)

        return evaluar

    def sustituir(self, **valores):
        """Sustituye variables simultáneamente por polinomios del mismo espacio."""
        total = self.constante(self.variables)
        for m, c in self.terminos.items():
            termino = self.constante(self.variables, c)
            for nombre, n in zip(self.variables, m):
                if n:
                    base = valores.get(nombre)
                    if base is None:
                        base = self.variable(self.variables, nombre)
                    termino = termino * base.potencia(n)
            total = total + termino
        return total

    def __str__(self):
        if not self:
            return "0"
        partes = []
        for m, c in sorted(self.terminos.items(), key=lambda item: item[0], reverse=True):
            letras = "".join(v + (str(n).translate(SUPERINDICES) if n > 1 else "")
                             for v, n in zip(self.variables, m) if n)
            coef = "" if letras and abs(c) == 1 else str(abs(c))
            cuerpo = " ".join(filter(None, (coef, letras)))
            partes.append(("−" if c < 0 else "+", cuerpo))
        signo, cuerpo = partes[0]
        return ("−" if signo == "−" else "") + cuerpo + "".join(f" {s} {t}" for s, t in partes[1:])


def _desde_nodo(nodo, fuente, variables):
    constante = Polinomio.constante
    if isinstance(nodo, ast.Constant) and type(nodo.value) in (int, float):
        literal = ast.get_source_segment(fuente, nodo)
        if len(literal) > 30 or ("e" in literal.lower() and abs(int(literal.lower().split("e")[-1])) > 60):
            raise PresupuestoPolinomio("La constante excede el rango admitido de cifras o exponentes.")
        return constante(variables, Fraction(literal))
    if isinstance(nodo, ast.Name) and nodo.id in variables:
        return Polinomio.variable(variables, nodo.id)
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.UAdd, ast.USub)):
        return _desde_nodo(nodo.operand, fuente, variables).escalar(-1 if isinstance(nodo.op, ast.USub) else 1)
    if not isinstance(nodo, ast.BinOp) or not isinstance(nodo.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
        raise ValueError(f"Usa números racionales, +, −, *, /, potencias y las variables {', '.join(variables)}.")
    a = _desde_nodo(nodo.left, fuente, variables)
    b = _desde_nodo(nodo.right, fuente, variables)
    if isinstance(nodo.op, ast.Add):
        return a + b
    if isinstance(nodo.op, ast.Sub):
        return a - b
    if isinstance(nodo.op, ast.Mult):
        return a * b
    valor = b.constante_si_existe
    if isinstance(nodo.op, ast.Div):
        if valor is None:
            raise FueraDeDominio("Un divisor con variables puede excluir puntos del dominio, incluso si se cancela.")
        if not valor:
            raise ValueError("Una división entre cero no está definida.")
        return a.escalar(1 / valor)
    if valor is None or valor.denominator != 1 or valor < 0:
        raise FueraDeDominio("Las potencias polinómicas usan exponentes enteros no negativos.")
    if valor > GRADO_ENTRADA:
        raise PresupuestoPolinomio(f"Las potencias de entrada admiten exponentes de hasta {GRADO_ENTRADA}.")
    return a.potencia(int(valor))


def leer_polinomio(texto, variables):
    """Interpreta un polinomio sin ejecutar la entrada. Las divisiones requieren un número constante."""
    if not texto.strip() or len(texto) > 256 or len(texto.splitlines()) != 1:
        raise ValueError("Escribe un polinomio en una línea de hasta 256 caracteres.")
    texto = texto.strip().translate(SIGNOS_MATEMATICOS).replace(",", ".")
    try:
        fuente = explicitar_productos(normalizar_potencias(texto), variables).strip()
        arbol = ast.parse(fuente, mode="eval").body
        if len(list(ast.walk(arbol))) > 140:
            raise PresupuestoPolinomio("La expresión tiene demasiadas operaciones.")
        resultado = _desde_nodo(arbol, fuente, tuple(variables))
    except (SyntaxError, tokenize.TokenError, RecursionError) as error:
        raise ValueError("Revisa la sintaxis y escribe * si un producto es ambiguo.") from error
    if any(sum(m) > GRADO_ENTRADA for m in resultado.terminos):
        raise PresupuestoPolinomio(f"El grado total admitido en la entrada es {GRADO_ENTRADA}.")
    return resultado
