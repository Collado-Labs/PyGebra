"""Clasificación, verificación y métodos exactos de ecuaciones diferenciales ordinarias."""

from fractions import Fraction
import math
import re

from backend.certificacion_real import EnvolventeReal, SignoIncierto
from backend.polinomios import Polinomio, leer_polinomio

VARIABLES = ("x", "y", "d1", "d2")
CERO = Polinomio.constante(VARIABLES)
MARCAS = str.maketrans({"′": "'", "’": "'", "″": "''"})
# d1 y d2 también son variables reconocidas directamente por leer_polinomio.
INCOGNITA = re.compile(r"dy\s*/\s*dx|d[12]|y(?:\s*('{1,2}))?(\s*\(\s*x\s*\))?")
DOMINIO_GLOBAL = "Válida para todo x real."
PRECISION_MUESTRAS = 48  # Cifras decimales de trabajo, sin refinamientos por punto.


class EvaluacionNoAdmitida(ValueError):
    def __init__(self, campo):
        self.campo = campo
        if campo == "candidata":
            mensaje = "Escribe la candidata como un polinomio de x, sin evaluar y ni sus derivadas."
        else:
            mensaje = ("Solo se admite evaluar en x. Escribe y(x), y′(x), y″(x) o dy/dx sin paréntesis. "
                       "Para multiplicar, usa y*(x+1). Escribe los datos puntuales en Condición inicial.")
        super().__init__(mensaje)


def numero_texto(n):
    return str(n).replace("-", "−")


def _texto(p):
    return str(p).replace("d1", "y′").replace("d2", "y″")


def _suma(primero, segundo):
    if segundo.startswith("−"):
        return f"{primero} − {segundo[1:]}" if primero != "0" else segundo
    return f"{primero} + {segundo}" if primero != "0" else segundo


def _producto(coeficiente, factor):
    if coeficiente == 0:
        return "0"
    if coeficiente == 1:
        return factor
    if coeficiente == -1:
        return f"−{factor}"
    return f"{numero_texto(coeficiente)} {factor}"


def _normalizar_incognita(texto, campo):
    """Distingue evaluaciones de productos antes de que el lector polinómico inserte *."""
    def sustituir(m):
        primas, en_x = m.groups()
        if en_x:
            if campo == "candidata":
                raise EvaluacionNoAdmitida(campo)
        else:
            # También es ambiguo (y′)(2), incluso con más paréntesis de agrupación.
            antes = m.string[:m.start()].rstrip()
            despues = m.string[m.end():].lstrip()
            while antes.endswith("(") and despues.startswith(")"):
                antes, despues = antes[:-1].rstrip(), despues[1:].lstrip()
            if despues.startswith("("):
                raise EvaluacionNoAdmitida(campo)
        if m[0].startswith("dy"):
            return "d1"
        if m[0].startswith("y"):
            return f"d{len(primas)}" if primas else "y"
        return m[0]

    # Una frontera de palabra impediría reconocer la y de 2y(x).
    return INCOGNITA.sub(sustituir, texto.translate(MARCAS))


def _leer_ecuacion(ecuacion):
    normalizada = _normalizar_incognita(ecuacion, "expresion")
    partes = normalizada.split("=")
    if len(partes) != 2:
        raise ValueError("Escribe ambos miembros de la ecuación con un único signo =.")
    izquierda, derecha = (leer_polinomio(lado, VARIABLES) for lado in partes)
    residual = izquierda - derecha
    orden = 2 if residual.depende_de("d2") else int(residual.depende_de("d1"))
    return residual, orden


def _salida(titulo, pasos, respuesta, estado="exacto", restricciones=(), **datos):
    return {"titulo": titulo, "pasos": pasos, "respuesta": respuesta, "estado": estado,
            "restricciones": list(restricciones), **datos}


def _paso(titulo, formula, detalle=""):
    return {"titulo": titulo, "formula": formula, "detalle": detalle}


def _lineal(residual, orden):
    coeficientes = []
    for nombre in ("y", "d1", "d2")[:orden + 1]:
        grupos = residual.agrupar(nombre)
        if any(n > 1 for n in grupos):
            return None
        coeficiente = grupos.get(1, CERO)
        if any(coeficiente.depende_de(v) for v in ("y", "d1", "d2")):
            return None
        coeficientes.append(coeficiente)
        residual = grupos.get(0, CERO)
    return coeficientes, residual.escalar(-1)


def _integracion(q, inicial):
    primitiva = q.integrar("x")
    pasos = [_paso("Integra los dos miembros", f"∫ ({q}) dx = {primitiva} + C", "C es una constante real.")]
    if inicial:
        x, y = inicial
        valor = primitiva.evaluar(x=x)
        c = y - valor
        pasos.append(_paso("Aplica la condición inicial", f"C = {numero_texto(y)} − ({numero_texto(valor)}) = {numero_texto(c)}"))
        solucion = primitiva + Polinomio.constante(VARIABLES, c)
        formula, muestra = str(solucion), lambda x: solucion.evaluar(x=x)
    else:
        formula, muestra = _suma(str(primitiva), "C"), None
    return _salida("Integración directa", pasos, f"y(x) = {formula}", restricciones=[DOMINIO_GLOBAL]), muestra


def _ordenada(intervalo):
    # Solo después de combinar los términos: ambos extremos deben redondear
    # al mismo número de máquina, sin confundir subdesbordamiento con cero.
    lo, hi = intervalo
    if lo == hi == 0:
        return 0
    valor = float(lo)
    if not valor or not math.isfinite(valor) or valor != float(hi):
        raise SignoIncierto("La precisión de la muestra no basta para representar esta ordenada.")
    return valor


def _exponencial(e, coeficiente, exponente):
    if not coeficiente or not exponente:
        return e.racional(coeficiente)
    return e.multiplicar(e.racional(coeficiente), e.monotona("exp", e.racional(exponente)))


def _restado(n):
    return f"({numero_texto(n)})" if n < 0 else numero_texto(n)


def _resolver_lineal(p, q, inicial):
    if not p:
        return _integracion(q, inicial)
    primitiva = p.integrar("x")
    producto = "(μ(x) y(x))′ = μ(x)·q(x)" + (f"; q(x) = {q}" if q else " = μ(x)·0 = 0")
    pasos = [_paso("Calcula el factor integrante", f"P′(x) = p(x) = {p}; μ(x) = exp(P(x)) = exp({primitiva})",
                   "La ecuación queda como y′ + p(x)·y = q(x). P es una primitiva de p, y μ(x) > 0."),
             _paso("Multiplica por el factor", producto, "Aplica la regla del producto antes de integrar.")]
    constante = p.constante_si_existe
    if q and constante is None:
        if inicial:
            x0, y0 = map(numero_texto, inicial)
            texto = f"y(x) = [μ({x0}) ({y0}) + ∫[{x0}, x] μ(t) q(t) dt] / μ(x)"
        else:
            texto = "y(x) = [C + ∫[0, x] μ(t) q(t) dt] / μ(x)"
        if inicial:
            integrada = f"μ(x) y(x) = μ(x₀)·y₀ + ∫[x₀, x] μ(t)·q(t) dt; x₀ = {x0}; y₀ = {y0}"
            constantes = "t es la variable de integración."
        else:
            integrada = "μ(x) y(x) = C + ∫[0, x] μ(t)·q(t) dt"
            constantes = "t es la variable de integración y C una constante real arbitraria."
        pasos.append(_paso("Integra la derivada del producto", integrada,
                           f"{constantes} La integral definida da una solución exacta por el teorema fundamental del "
                           "cálculo; al dividir entre μ(x) queda despejada y(x)."))
        return _salida("Factor integrante con cuadratura exacta", pasos, texto,
                       restricciones=[DOMINIO_GLOBAL], caso="lineal_cuadratura"), None
    particular = CERO
    if q:
        resto = q
        while resto:
            termino = resto.escalar(1 / constante)
            particular = particular + termino
            resto = termino.derivar("x").escalar(-1)
        pasos.append(_paso("Construye una particular polinómica", f"Y(x) = {particular}",
                           f"Al sustituir, Y′ + ({p})Y = {particular.derivar('x') + p * particular}."))
    if inicial:
        x0, y0 = inicial
        valor = particular.evaluar(x=x0)
        amplitud = y0 - valor
        exponente = (primitiva - Polinomio.constante(VARIABLES, primitiva.evaluar(x=x0))).escalar(-1)
        sin_particular = "" if q else "Y(x) = 0; "
        pasos.append(_paso("Ajusta la solución homogénea",
                           f"{sin_particular}A = y₀ − Y(x₀) = {numero_texto(y0)} − {_restado(valor)} = {numero_texto(amplitud)}",
                           f"La solución es y(x) = Y(x) + A·exp(−(P(x) − P(x₀))), con x₀ = {numero_texto(x0)} "
                           f"e y₀ = {numero_texto(y0)}. En x₀ la exponencial vale 1, así que A es la constante que fija "
                           "el dato inicial."))
        e = EnvolventeReal(PRECISION_MUESTRAS)

        def muestra(x):
            valor = particular.evaluar(x=x)
            if not amplitud:
                return valor
            argumento = exponente.evaluar(x=x)
            if not argumento:
                return valor + amplitud
            return _ordenada(e.sumar(e.racional(valor), _exponencial(e, amplitud, argumento)))

        cola = _producto(amplitud, f"exp({exponente})")
    else:
        exponente = primitiva.escalar(-1)
        cola = f"C exp({exponente})"
        pasos.append(_paso("Escribe la solución general", ("" if q else "Y(x) = 0; ") + "y(x) = Y(x) + C exp(−P(x))",
                           "C es una constante real arbitraria: sin condición inicial no queda determinada."))
        muestra = None
    texto = (str(particular) if cola == "0" else _suma(str(particular), cola))
    return _salida("Ecuación lineal de primer orden", pasos, f"y(x) = {texto}", restricciones=[DOMINIO_GLOBAL]), muestra


def _separable(f, inicial):
    grupos = f.agrupar("y")
    if len(grupos) != 1:
        return None
    n, p = next(iter(grupos.items()))
    if n < 2:
        return None
    k = n - 1
    potencia = str(k).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) if k != 1 else ""
    inversa = f"1/y{potencia}"
    g = p.integrar("x").escalar(-k)
    pasos = [_paso("Conserva el equilibrio", "y(x) = 0", "La ecuación admite y=0 antes de dividir."),
             _paso("Separa e integra donde y ≠ 0", f"{inversa} = {_suma(str(g), 'C')}",
                   "Por la regla de la cadena, (y elevado a 1−n)′ = (1−n)p(x).")]
    if not inicial:
        condiciones = ["En cada rama no nula, el miembro derecho debe conservar el signo de y en potencias impares. "
                       "En potencias pares debe ser positivo; se elige una de las dos ramas reales."]
        respuesta, muestra = f"{inversa} = {_suma(str(g), 'C')}; también y(x) = 0", None
    else:
        x0, y0 = inicial
        if not y0:
            return _salida("Separación de variables", pasos, "y(x) = 0", restricciones=[DOMINIO_GLOBAL],
                           caso="separable_potencia"), lambda x: 0
        ancla = y0 ** (-k)
        c = ancla - g.evaluar(x=x0)
        paso = _paso("Sustituye la condición inicial", f"C = {numero_texto(c)}")
        pasos.append(paso)
        h = g + Polinomio.constante(VARIABLES, c)
        mayor = ancla > 0
        signo = "positivo" if mayor else "negativo"
        condiciones = [f"Toma la componente conexa que contiene x₀ donde {h} es {signo}. "
                       f"La rama elegida tiene y {'positiva' if y0 > 0 else 'negativa'}."]
        grado = max((m[0] for m in h.terminos), default=0)
        muestra = None
        if grado <= 1:
            a = h.derivar("x").constante_si_existe
            if a:
                polo = -h.evaluar(x=0) / a
                derecho = (a > 0) == mayor
                intervalo = f"({numero_texto(polo)}, +∞)" if derecho else f"(−∞, {numero_texto(polo)})"
                condiciones.append(f"Intervalo maximal de la rama inicial: {intervalo}.")
            e = EnvolventeReal(PRECISION_MUESTRAS)

            def muestra(x):
                u = h.evaluar(x=x)
                if (u > 0 if mayor else u < 0):
                    if k == 1:
                        return 1 / u
                    logaritmo = e.monotona("ln", e.racional(abs(u)))
                    raiz = _ordenada(e.monotona("exp", e.dividir(logaritmo, e.racional(-k))))
                    return raiz if y0 > 0 else -raiz
                return None
        respuesta = f"{inversa} = {h}"
    return _salida("Separación de variables", pasos, respuesta, restricciones=condiciones,
                   caso="separable_potencia"), muestra


def _exacta(m, n, inicial):
    cruzada = m.derivar("y")
    if cruzada.terminos != n.derivar("x").terminos:
        return None
    por_x = m.integrar("x")
    faltante = n - por_x.derivar("y")
    potencial = por_x + faltante.integrar("y")
    pasos = [_paso("Compara las parciales cruzadas", f"Mᵧ = Nₓ = {cruzada}"),
             _paso("Integra M respecto de x", f"Φ(x, y) = {por_x} + g(y)"),
             _paso("Recupera la función de y", f"g′(y) = N − ∂/∂y ({por_x}) = {faltante}")]
    constante = "C"
    condiciones = [f"Familia implícita válida localmente donde N(x, y) = {n} es distinto de cero.",
                   "Los puntos con N=0 requieren analizar la ecuación original por separado."]
    if inicial:
        x, y = inicial
        if not n.evaluar(x=x, y=y):
            falla = m.evaluar(x=x, y=y)
            restricciones = [f"En el punto inicial N=0 y M={numero_texto(falla)}."]
            if falla:
                restricciones.append("Ninguna pendiente finita satisface la igualdad en ese punto.")
            else:
                restricciones.append("El método no determina la existencia ni la unicidad de una rama allí.")
            return _salida("Condición inicial singular", pasos, "La rama regular no se puede determinar en ese punto.",
                           estado="sin_certificar", restricciones=restricciones, caso="singular"), None
        constante = numero_texto(potencial.evaluar(x=x, y=y))
        pasos.append(_paso("Fija el nivel del potencial", f"Φ({numero_texto(x)}, {numero_texto(y)}) = {constante}"))
    return _salida("Ecuación exacta", pasos, f"{potencial} = {constante}", restricciones=condiciones), None


def _fraccion_raiz(n):
    a, b = math.isqrt(n.numerator), math.isqrt(n.denominator)
    return Fraction(a, b) if a * a == n.numerator and b * b == n.denominator else None


def _desplazamiento(x0):
    if not x0:
        return "x"
    return f"(x {'−' if x0 > 0 else '+'} {abs(x0)})"


def _caracteristica(coeficientes, q, inicial):
    a, b, c = [p.constante_si_existe for p in reversed(coeficientes)]
    if a is None or b is None or c is None or q:
        return None
    discriminante = b * b - 4 * a * c
    alfa = -b / (2 * a)
    beta2 = abs(discriminante) / (4 * a * a)
    beta = _fraccion_raiz(beta2)
    rotulo_beta = numero_texto(beta) if beta is not None else f"√({beta2})"
    x0 = inicial[0] if inicial else 0
    s = _desplazamiento(x0)
    r = Polinomio.variable(("r",), "r")
    polinomio = r.potencia(2).escalar(a) + r.escalar(b) + Polinomio.constante(("r",), c)
    pasos = [_paso("Forma el polinomio característico", f"{polinomio} = 0", "Al sustituir exp(rx), queda un factor común no nulo."),
             _paso("Calcula el discriminante", f"Δ = b² − 4ac = {numero_texto(discriminante)}")]
    caso = "caracteristica_distinta"
    e = EnvolventeReal(PRECISION_MUESTRAS)
    if discriminante > 0 and beta is not None:
        r1, r2 = alfa - beta, alfa + beta
        pasos.append(_paso("Usa las dos raíces reales", f"r₁ = {numero_texto(r1)}; r₂ = {numero_texto(r2)}"))
        if inicial:
            _, y0, v0 = inicial
            c2 = (v0 - r1 * y0) / (r2 - r1)
            c1 = y0 - c2
            pasos.append(_paso("Impón ambas condiciones", f"C₁ = {numero_texto(c1)}; C₂ = {numero_texto(c2)}",
                               "En x₀, C₁+C₂=y₀ y r₁C₁+r₂C₂=y′₀."))
            def muestra(x):
                t = x - x0
                if not t:
                    return y0
                return _ordenada(e.sumar(_exponencial(e, c1, r1*t), _exponencial(e, c2, r2*t)))
        else:
            c1, c2 = "C₁", "C₂"
            muestra = None
        terminos = [_producto(coef, f"exp({_producto(raiz, s)})") if raiz else numero_texto(coef)
                    for raiz, coef in ((r1, c1), (r2, c2))]
        respuesta = terminos[0] if terminos[1] == "0" else _suma(*terminos)
    else:
        if not discriminante:
            caso = "caracteristica_doble"
            pasos.append(_paso("Usa una raíz doble", f"r = {numero_texto(alfa)}",
                               "Se usan exp(rs) y s exp(rs), que son linealmente independientes."))
            base_a, base_b = "1", s
        elif discriminante < 0:
            caso = "caracteristica_compleja"
            pasos.append(_paso("Convierte el par conjugado en una base real",
                               f"r = {numero_texto(alfa)} ± {rotulo_beta} i"))
            argumento = f"{rotulo_beta} {s}" if beta != 1 else s
            base_a, base_b = f"cos({argumento})", f"sen({argumento})"
        else:
            pasos.append(_paso("Usa dos raíces reales irracionales", f"r = {numero_texto(alfa)} ± {rotulo_beta}",
                               "El coseno y el seno hiperbólicos combinan las dos exponenciales de la base."))
            argumento = f"{rotulo_beta} {s}"
            base_a, base_b = f"cosh({argumento})", f"senh({argumento})"
        if inicial:
            _, y0, v0 = inicial
            ajuste = v0 - alfa * y0
            if not discriminante:
                b_exacto = numero_texto(ajuste)
            else:
                b_exacto = numero_texto(ajuste / beta) if beta is not None else f"{numero_texto(ajuste)}/{rotulo_beta}"
            pasos.append(_paso("Impón ambas condiciones", f"A = {numero_texto(y0)}; B = {b_exacto}",
                               "La primera función de la base vale 1 en s=0 y la segunda vale 0. Se deriva la base para hallar B."))
            def muestra(x):
                t = x - x0
                if not t or not (y0 or ajuste):
                    return y0
                if not discriminante:
                    factor = y0 + ajuste*t
                    if not alfa or not factor:
                        return factor
                    return _ordenada(_exponencial(e, factor, alfa*t))
                frecuencia = e.racional(beta) if beta else e.monotona("sqrt", e.racional(beta2))
                angulo = e.racional(beta*t) if beta else e.multiplicar(frecuencia, e.racional(t))
                coef_b = e.racional(ajuste/beta) if beta else e.dividir(e.racional(ajuste), frecuencia)
                if discriminante < 0:
                    u, v = e.trigonometrica(angulo, False), e.trigonometrica(angulo, True)
                else:
                    mas, menos = e.monotona("exp", angulo), e.monotona("exp", e.negar(angulo))
                    u = e.dividir(e.sumar(mas, menos), e.racional(2))
                    v = e.dividir(e.sumar(mas, e.negar(menos)), e.racional(2))
                factor = e.sumar(e.multiplicar(e.racional(y0), u), e.multiplicar(coef_b, v))
                return _ordenada(e.multiplicar(e.monotona("exp", e.racional(alfa*t)), factor))

            if not ajuste:
                termino_b = "0"
            elif beta is None:
                termino_b = f"{'−' if ajuste < 0 else ''}({abs(ajuste)}/{rotulo_beta}) {base_b}"
            else:
                termino_b = _producto(ajuste if not discriminante else ajuste / beta, base_b)
            termino_a = numero_texto(y0) if not discriminante else _producto(y0, base_a)
        else:
            muestra = None
            termino_a = "A" if not discriminante else f"A {base_a}"
            termino_b = f"B {base_b}"
        combinacion = termino_a if termino_b == "0" else _suma(termino_a, termino_b)
        respuesta = f"exp({_producto(alfa, s)}) ({combinacion})" if alfa and combinacion != "0" else combinacion
    return _salida("Polinomio característico", pasos, f"y(x) = {respuesta}", restricciones=[DOMINIO_GLOBAL], caso=caso), muestra


def _verificar(residual, orden, candidata, inicial):
    # Comprueba la escritura original antes de que, por ejemplo, y(0) se reduzca a cero.
    _normalizar_incognita(candidata, "candidata")
    polinomio = leer_polinomio(candidata, VARIABLES)
    if any(polinomio.depende_de(nombre) for nombre in VARIABLES[1:]):
        raise ValueError("La candidata debe depender solamente de x.")
    primera = polinomio.derivar("x")
    segunda = primera.derivar("x")
    resta = residual.sustituir(y=polinomio, d1=primera, d2=segunda)
    pasos = [_paso("Deriva la candidata", f"y′ = {primera}" + (f"; y″ = {segunda}" if orden == 2 else "")),
             _paso("Sustituye en ambos miembros y resta", f"Miembro izquierdo − miembro derecho = {resta}")]
    cumple = True
    if inicial:
        x, *esperados = inicial
        for nombre, derivada, esperado in zip(("y", "y′"), (polinomio, primera), esperados):
            valor = derivada.evaluar(x=x)
            cumple = cumple and valor == esperado
            pasos.append(_paso("Comprueba la condición inicial",
                               f"{nombre}({numero_texto(x)}) = {numero_texto(valor)} {'=' if valor == esperado else '≠'} {numero_texto(esperado)}"))
    if resta:
        return _salida("Comprobación por sustitución", pasos, "La candidata no satisface la ecuación en un intervalo.",
                       caso="residuo no nulo")
    if not cumple:
        return _salida("Comprobación por sustitución", pasos,
                       "La candidata satisface la ecuación, pero incumple una condición inicial.", caso="condicion incumplida")
    return _salida("Comprobación por sustitución", pasos, "La candidata satisface la ecuación y todas las condiciones ingresadas.",
                   restricciones=[DOMINIO_GLOBAL], caso="residuo cero")


def resolver(ecuacion, metodo, inicial=(), candidata=""):
    """Resuelve o clasifica EDO polinómicas de orden uno o dos. La condición usa Fraction.

    Las soluciones son exactas en los dominios indicados. El evaluador devuelto es solo para
    mostrar una solución explícita con condición inicial. Recibe una abscisa racional y
    devuelve un racional, una aproximación o None fuera de la rama. Una muestra incierta
    puede lanzar ValueError o ArithmeticError. El campo usa M+Ny′=0 si procede.
    """
    inicial = tuple(map(Fraction, inicial))
    residual, orden = _leer_ecuacion(ecuacion)
    if not orden:
        return _salida("Ecuación sin derivadas", [], "Tras simplificar, la igualdad no contiene derivadas.",
                       estado="sin_certificar", caso="fuera_alcance"), None, None
    if inicial and len(inicial) != orden + 1:
        raise ValueError(f"Para orden {orden}, indica " + ("x₀; y₀; y′₀." if orden == 2 else "x₀; y₀."))
    lineal = _lineal(residual, orden)
    tipo = "lineal" if lineal is not None else "no lineal"
    forma = _paso("Lleva todos los términos al primer miembro", f"{_texto(residual)} = 0", f"EDO {tipo} de orden {orden}.")
    if metodo == "clasificar":
        salida = _salida("Clasificación", [forma], f"EDO {tipo} de orden {orden}.")
        if lineal:
            coef = lineal[0][-1]
            salida["restricciones"] = [f"Para despejar la derivada de mayor orden se requiere {coef} ≠ 0."]
        return salida, None, None
    if metodo == "verificar":
        return _verificar(residual, orden, candidata, inicial), None, None
    res, campo = None, None
    if orden == 1:
        partes = residual.agrupar("d1")
        if max(partes) == 1:
            m, n = partes.get(0, CERO), partes[1]
            campo = (m, n)
            principal = n.constante_si_existe
            if metodo in ("lineal", "auto") and lineal and principal:
                coeficientes, q = lineal
                res = _resolver_lineal(coeficientes[0].escalar(1 / principal), q.escalar(1 / principal), inicial)
            if res is None and metodo in ("separable", "auto") and principal:
                res = _separable(m.escalar(-1 / principal), inicial)
            if res is None and metodo in ("exacta", "auto"):
                res = _exacta(m, n, inicial)
    elif metodo in ("caracteristica", "auto") and lineal is not None:
        res = _caracteristica(*lineal, inicial)
    if res is None:
        res = (_salida("Método fuera del alcance", [], "La forma de la ecuación queda fuera del método implementado.",
                       estado="sin_certificar", caso="fuera_alcance"), None)
    salida, muestra = res
    salida["pasos"].insert(0, forma)
    return salida, muestra, campo
