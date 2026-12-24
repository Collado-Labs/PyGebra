"""Matemática editorial: nodos neutrales y conversores desde lo que PyGebra ya guardó.

Un nodo es una tupla pequeña que la escritura sabe componer:

    ("num", "3")            ("var", "x", "1")        ("op", "=")          ("txt", " es libre ")
    ("frac", a, b)          ("sup", base, exp)       ("sub", base, ind)   ("sqrt", x)
    ("fn", "sen", arg[, potencia])                   ("paren", x, "(", ")")
    ("row", [nodos])        ("mat", filas, barra)    ("abs", x)           ("sci", mantisa, "−7")

Nada aquí calcula: se reconoce la notación de salida de los servicios (racionales «p/q», ecuaciones
«x1 + 30/77x5 = 171/77», operaciones «F2 = F2 - (3/2)F1», productos «(-4)·(17/73)», conjuntos
«{1, 2} ∈ B») y el árbol validado de ``FuncionReal`` para funciones y derivadas guardadas como texto.
Lo que no se reconoce queda como texto literal (``txt``); la escritura nunca lo interpreta como código.
"""

import ast
import re
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Context, Decimal
from fractions import Fraction


MENOS = ("op", "−")
FUNCIONES = frozenset({"sen", "sin", "cos", "tan", "ln", "log", "log10", "exp", "det", "sqrt", "abs", "potencia"})
_SUBINDICES = str.maketrans("₀₁₂₃₄₅₆₇₈₉ᵢⱼₖₙᵤₓᵧ", "0123456789ijknuxy")
_SUPERINDICES = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_SUP_ESPECIAL = {"⁻¹": ("num", "−1"), "ᵀ": ("txt", "T"), "ᶜ": ("var", "c", None)}
_NOMBRES = {"sin": "sen", "log": "ln"}


def M(*partes):
    """Una fila de nodos; ``None`` se omite (así se escriben piezas opcionales en línea)."""
    return ("row", [p for p in partes if p is not None])


_CIFRA = re.compile(r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")


def numero(texto):
    """«-3/4» → −¾; «5» → 5; «2.5» → 2.5. El signo queda fuera de la fracción.

    Una celda con incógnitas (vector lineal «1/2x1 - 3», simbólico «x1») se lee como ``lineal``: partirla por
    la «/» la escribiría como 1/(2x₁ − 3)."""
    texto = str(texto).strip().replace("−", "-")
    negativo = texto.startswith("-")
    cuerpo = texto[1:] if negativo else texto
    p, barra, q = cuerpo.partition("/")
    if barra and _CIFRA.fullmatch(p) and _CIFRA.fullmatch(q):
        nodo = ("frac", ("num", p), ("num", q))
    elif (barra or re.search(r"[A-Za-z]", cuerpo)) and not _CIFRA.fullmatch(cuerpo) \
            and cuerpo.lower() not in ("inf", "infinity", "nan"):
        return lineal(texto)
    else:
        nodo = ("num", cuerpo)
    return M(MENOS, nodo) if negativo else nodo


def matriz(filas, barra=None):
    """Matriz de cadenas exactas; ``barra`` es cuántas columnas quedan antes de la línea vertical."""
    return ("mat", [[numero(c) for c in fila] for fila in filas], barra)


def vector(valores):
    """Un vector columna; acepta la columna guardada como lista de filas de un elemento."""
    return ("mat", [[numero(v[0] if isinstance(v, (list, tuple)) else v)] for v in valores], None)


def tupla(valores, convertir=None):
    """(v₁, v₂, …) en línea."""
    convertir = convertir or numero
    partes = []
    for valor in valores:
        partes += [convertir(valor), ("op", ",")]
    return ("paren", ("row", partes[:-1]), "(", ")")


# ---- Notación lineal de los servicios ----

# Un elemento de texto de Conjuntos («"sin"», «"di \\"x1\\""»): es un dato, ni alias ni índices ni signos (PDF-01).
_LITERAL = r'''"(?:[^"\\]|\\.)*"'''

_TOKEN = re.compile(r"""
    (?P<cadena>""" + _LITERAL + r""")
  | (?P<entrada>[A-Za-z]\[\d+,\s*\d+\])
  | (?P<num>\d+(?:\.\d+)?)
  | (?P<palabra>[A-Za-zÁÉÍÓÚáéíóúñÑ]{3,}|(?<![A-Za-z])(?:es|en|de|la|el)(?![A-Za-z]))
  | (?P<letra>[A-Za-zα-ωΑ-Ω𝛂𝟎εδ∅])
  | (?P<subi>[₀-₉ᵢⱼₖₙᵤₓᵧ]+)
  | (?P<sup>⁻¹|ᵀ|ᶜ|[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)
  | (?P<op><->|[-−+=·×,;|<>≤≥≈→←↔/∪∩∖△∈∉⊆⊂⊄⊈≠∁…:])
  | (?P<abre>[(\[{])
  | (?P<cierra>[)\]}])
  | (?P<espacio>\s+)
  | (?P<otro>.)
""", re.X)


def _tokens(texto):
    return [(m.lastgroup, m.group()) for m in _TOKEN.finditer(texto) if m.lastgroup != "espacio"]


def lineal(texto):
    """Ecuaciones, combinaciones, productos y expresiones de conjuntos de los servicios, como nodos."""
    nodos, pila = [], []
    tokens = _tokens(str(texto))
    i = 0
    while i < len(tokens):
        tipo, valor = tokens[i]
        siguiente = tokens[i + 1] if i + 1 < len(tokens) else (None, None)
        if tipo == "entrada":
            # «a[1,2]»: la entrada (1, 2) de A en un desarrollo (traspuesta): a₁₂.
            letra, fila, columna = re.fullmatch(r"([A-Za-z])\[(\d+),\s*(\d+)\]", valor).groups()
            indice = f"{fila}{columna}" if len(fila) == len(columna) == 1 else f"{fila},{columna}"
            nodos.append(("var", letra, indice))
        elif tipo == "num":
            # p/q pegado es una fracción; un número seguido de una letra es su coeficiente (30/77x5).
            if siguiente == ("op", "/") and i + 2 < len(tokens) and tokens[i + 2][0] == "num":
                nodos.append(("frac", ("num", valor), ("num", tokens[i + 2][1])))
                i += 3
                continue
            nodos.append(("num", valor))
        elif tipo == "palabra":
            if valor == "proy" and siguiente[1] == "ᵦ":
                # En Geometría «proyᵦ(A)» proyecta sobre el vector B.
                nodos.append(("sub", ("fnombre", "proy"), ("var", "B", None)))
                i += 1
            elif valor.lower() in FUNCIONES:
                nodos.append(("fnombre", _NOMBRES.get(valor, valor)))
            elif nodos and nodos[-1][0] == "txt" and nodos[-1][1].endswith(" "):
                nodos[-1] = ("txt", nodos[-1][1] + valor + " ")
            else:
                nodos.append(("txt", " " + valor + " "))
        elif tipo == "letra":
            # x1, F2, x10: los dígitos que siguen a una letra son su índice.
            if siguiente[0] == "num" and "." not in siguiente[1]:
                nodos.append(("var", valor, siguiente[1]))
                i += 2
                continue
            nodos.append(("var", valor, None))
        elif valor in ("′", "″") and nodos and nodos[-1][0] in ("var", "paren", "sub"):
            nodos.append(("sup", nodos.pop(), ("txt", valor)))
        elif tipo == "subi":
            base = nodos.pop() if nodos else ("txt", "")
            nodos.append(("sub", base, ("num", valor.translate(_SUBINDICES))))
        elif tipo == "sup":
            base = nodos.pop() if nodos else ("txt", "")
            exponente = _SUP_ESPECIAL.get(valor) or ("num", valor.translate(_SUPERINDICES).replace("-", "−"))
            nodos.append(("sup", base, exponente))
        elif tipo == "op":
            nodos.append(("op", {"-": "−", "<->": "↔"}.get(valor, valor)))
        elif tipo == "abre":
            pila.append((nodos, valor))
            nodos = []
        elif tipo == "cierra" and pila:
            dentro = ("row", nodos)
            nodos, abre = pila.pop()
            # Componente normalizada: la raíz completa es el denominador, incluso en «(1/2)/√(5/4)».
            if (abre == "(" and valor == ")" and len(nodos) >= 3 and nodos[-3][0] in ("num", "frac", "paren")
                    and (len(nodos) == 3 or nodos[-4] in (("op", ","), ("op", "="), MENOS))
                    and nodos[-2:] == [("op", "/"), ("txt", "√")]):
                nodos[-3:] = [("frac", nodos[-3], ("sqrt", dentro))]
            else:
                nodos.append(("paren", dentro, abre, valor))
        else:
            nodos.append(("txt", valor))
        i += 1
    while pila:
        # Un paréntesis sin cerrar se conserva tal cual: no se inventa el que falta.
        dentro = ("row", nodos)
        nodos, abre = pila.pop()
        nodos += [("txt", abre), dentro]
    return ("row", _limpiar_coeficientes(nodos))


def _limpiar_coeficientes(nodos):
    """«(2)F1» → «2F₁», «(-1/4)F1» → «−¼F₁» y «(1)F2» → «F₂»: el paréntesis solo agrupaba el número."""
    salida = []
    for i, nodo in enumerate(nodos):
        if nodo[0] == "paren" and nodo[2] == "(" and i + 1 < len(nodos) and nodos[i + 1][0] in ("var", "sub"):
            dentro = nodo[1][1]
            if dentro and all(n[0] in ("num", "frac") or n == MENOS for n in dentro):
                if dentro != [("num", "1")]:
                    salida.extend(dentro)
                continue
        salida.append(nodo)
    return salida


def operacion_fila(texto):
    """«F2 = F2 - (3/2)F1» → F₂ ← F₂ − 3/2 F₁ (la flecha es la convención de los libros)."""
    partes = lineal(texto)[1]
    if len(partes) > 1 and partes[1] == ("op", "="):
        partes = [partes[0], ("op", "←"), *partes[2:]]
    return ("row", partes)


def numeral(texto):
    """«1101₂», «D₁₆» o «13.375₁₀»: los dígitos son símbolos rectos, no variables; el subíndice es la base."""
    texto = str(texto)
    cuerpo = texto.rstrip("₀₁₂₃₄₅₆₇₈₉")
    base = texto[len(cuerpo):].translate(_SUBINDICES)
    nodo = ("txt", cuerpo)
    return ("sub", nodo, ("num", base)) if base else nodo


# ---- Árbol validado de FuncionReal (el mismo que dibuja el MathML de la app) ----

def _funcion_real(texto):
    from backend.funciones_reales import FuncionReal

    return FuncionReal(texto)


def funcion(texto):
    """f(x) de una función o una igualdad guardadas; una igualdad se lee primer miembro − (segundo)."""
    real = _funcion_real(texto)
    if len(real.miembros) == 2:
        return M(_expresion(real.arbol.left), MENOS, _entre_parentesis(real.arbol.right))
    return _expresion(real.arbol)


def _entrada(texto):
    """La notación de lectura de una derivada guardada (``derivacion_real.natural``: «x/|x| − 2», «√x») como entrada
    de FuncionReal: |u| → abs(u) y √x → √(x). Una barra abre si no hay otra abierta o si la precede un operador o
    una apertura; si no, cierra. Lo que siga sin leerse lo decide FuncionReal (ValueError)."""
    salida, abiertas = "", 0
    for caracter in texto:
        if caracter == "|":
            abre = abiertas == 0 or salida.rstrip()[-1:] in ("", "(", "+", "−", "-", "*", "/", "·", "^", ",")
            salida += "abs(" if abre else ")"
            abiertas += 1 if abre else -1
        else:
            salida += caracter
    return re.sub(r"√(?!\()(\d+(?:\.\d+)?|[A-Za-zπ]+(?:\((?:[^()]|\([^()]*\))*\))?)", r"√(\1)", salida)


def derivada(texto):
    """f′(x) guardada como texto de lectura: el mismo árbol validado que una función, sin volver a derivar."""
    return funcion(_entrada(texto))


def ecuacion(texto):
    """La ecuación tal como se escribió («ln(x) + sen(x) = 1.2»); una expresión sola se iguala a cero."""
    real = _funcion_real(texto)
    if len(real.miembros) == 2:
        return M(_expresion(real.arbol.left), ("op", "="), _expresion(real.arbol.right))
    return M(_expresion(real.arbol), ("op", "="), ("num", "0"))


def _entre_parentesis(nodo):
    expresion = _expresion(nodo)
    agrupa = isinstance(nodo, ast.BinOp) and isinstance(nodo.op, (ast.Add, ast.Sub)) or isinstance(nodo, ast.UnaryOp)
    return ("paren", expresion, "(", ")") if agrupa else expresion


_LITERAL_CIENTIFICO = re.compile(r"(\d+(?:\.\d*)?|\.\d+)[eE]([+-]?\d+)")


def _constante(nodo):
    """El número tal como lo interpretó PyGebra: su literal original (#168), nunca el float redondeado.

    «x^2.0000000000000001» no es x²: con el float se perdería justo lo que decide el dominio de la potencia.
    «3.50» y «1e-3» se escriben como se escribieron; sin literal (un árbol antiguo), el valor exacto del float.
    """
    literal = getattr(nodo, "literal", None)
    if isinstance(literal, str) and literal:
        cientifico = _LITERAL_CIENTIFICO.fullmatch(literal)
        if cientifico:
            return ("sci", ("num", cientifico[1]), str(int(cientifico[2])))
        return ("num", literal)
    valor = nodo.value
    if isinstance(valor, float):
        return ("num", format(Decimal(repr(valor)).normalize(), "f"))
    return ("num", str(valor))


def _entero_positivo(nodo):
    """¿Un exponente escrito como entero positivo («2», no «2.0» ni «-1»)? Solo esos admiten cos²(x)."""
    if not isinstance(nodo, ast.Constant):
        return False
    escrito = _constante(nodo)
    return escrito[0] == "num" and re.fullmatch(r"[1-9]\d*", escrito[1]) is not None


def _depende_de_x(nodo):
    return any(isinstance(n, ast.Name) and n.id == "x" for n in ast.walk(nodo))


def _primero(nodo):
    """El nodo que se escribe primero (para no yuxtaponer dos números: 2·3x)."""
    while isinstance(nodo, ast.BinOp):
        nodo = nodo.left
    return nodo


def _expresion(nodo, precedencia=0):
    if isinstance(nodo, ast.Constant):
        return _constante(nodo)
    if isinstance(nodo, ast.Name):
        return ("var", "π" if nodo.id == "pi" else nodo.id, None)
    if isinstance(nodo, ast.Call):
        nombre = nodo.func.id
        argumento = _expresion(nodo.args[0])
        if nombre == "sqrt":
            return ("sqrt", argumento)
        if nombre == "abs":
            return ("abs", argumento)
        if nombre == "exp":
            return ("sup", ("var", "e", None), argumento)
        return ("fn", _NOMBRES.get(nombre, nombre), argumento)
    if isinstance(nodo, ast.UnaryOp):
        fila = M(MENOS if isinstance(nodo.op, ast.USub) else ("op", "+"), _expresion(nodo.operand, 3))
        return ("paren", fila, "(", ")") if precedencia > 3 else fila
    if isinstance(nodo.op, ast.Div):
        return ("frac", _expresion(nodo.left), _expresion(nodo.right))
    if isinstance(nodo.op, ast.Pow):
        base = nodo.left
        if isinstance(base, ast.Call) and base.func.id not in ("sqrt", "abs", "exp") and _entero_positivo(nodo.right):
            # cos(x)² se escribe cos²(x), como en los libros; cos(x)⁻¹ no (se leería arcocoseno): (cos(x))⁻¹.
            return ("fn", _NOMBRES.get(base.func.id, base.func.id), _expresion(base.args[0]), _expresion(nodo.right))
        # La escritura agrupa la base que no es un átomo: (eˣ)², (2 × 10⁻¹)², (cos(x))⁻¹.
        potencia = ("sup", _expresion(base, 5), _expresion(nodo.right))
        return ("paren", potencia, "(", ")") if precedencia > 4 else potencia
    nivel = 2 if isinstance(nodo.op, ast.Mult) else 1
    izquierda, derecha = _expresion(nodo.left, nivel), _expresion(nodo.right, nivel + 1)
    if isinstance(nodo.op, ast.Mult):
        # 2x, ½x, 10⁻³x y 3 sen(x): un factor numérico delante se yuxtapone; x·eˣ, e·x y 2·3 conservan el punto.
        numerico = not _depende_de_x(nodo.left) and not isinstance(nodo.left, ast.Name)
        yuxtapuesto = numerico and _depende_de_x(nodo.right) and not isinstance(_primero(nodo.right), ast.Constant)
        fila = M(izquierda, None if yuxtapuesto else ("op", "·"), derecha)
    else:
        fila = M(izquierda, ("op", "+") if isinstance(nodo.op, ast.Add) else MENOS, derecha)
    return ("paren", fila, "(", ")") if precedencia > nivel else fila


# ---- Números de máquina ----

def flotante(valor, decimales=8):
    """Un float con la presentación de la app: repr más corto, sin «−0», nunca 0 si no lo es."""
    from ..presentacion_numerica import representar_flotante

    if valor is None:
        return ("txt", "—")
    texto, variantes = representar_flotante(float(valor))
    if variantes:
        texto = variantes["decimales"].get(str(decimales), texto)
    if "×" not in texto and 0 < abs(float(valor)) < 1e-9:
        # 1e-300 no se escribe con trescientos ceros (no cabría en la línea): 1 × 10⁻³⁰⁰, con las mismas cifras.
        return _escrito(Decimal(texto))
    return numero(texto)


def _signo(valor):
    return (valor > 0) - (valor < 0)


# Sin redondeo: la expansión decimal de un float tiene a lo sumo 767 cifras significativas.
_EXACTO = Context(prec=800)


def _escrito(decimal):
    """Un Decimal exacto como nodo: llano entre 10⁻⁶ y 10¹⁵ y científico fuera (sin cientos de ceros)."""
    decimal = decimal.normalize(_EXACTO)
    if decimal == 0:
        return ("num", "0")
    exponente = decimal.adjusted()
    if -6 <= exponente < 15:
        return numero(format(decimal, "f"))
    return ("sci", numero(format(decimal.scaleb(-exponente, _EXACTO), "f")), str(exponente))


def exacto(valor, cifras=60):
    """El valor binario de un float, exacto, para lo que el PDF afirma con «=» (un cero verificado).

    El decimal corto que identifica al float (0.1) no es su valor (0.1000000000000000055511151231257827021181583404541015625):
    se escribe la expansión decimal finita si tiene a lo sumo ``cifras`` cifras y si no, m · 2ᵉ. Un float cuyo
    decimal corto ya es exacto (25, 1.5, 0) se escribe como siempre."""
    valor = float(valor)
    binario = Decimal(valor)
    if len(binario.normalize(_EXACTO).as_tuple().digits) <= cifras:
        return _escrito(binario)
    n, q = valor.as_integer_ratio()
    if q == 1:
        ceros = (n & -n).bit_length() - 1
        n, exponente = n >> ceros, ceros
    else:
        exponente = 1 - q.bit_length()
    return M(numero(str(n)), ("op", "·"), ("sup", ("num", "2"), numero(str(exponente))))


def extremo(valor, superior):
    """Un extremo de un intervalo certificado escrito hacia fuera. Devuelve (nodo, exacto).

    Es el decimal más corto que aún identifica al float y queda de su lado seguro (≤ el extremo inferior, ≥ el
    superior), así que el intervalo escrito contiene al archivado y a su raíz. Casi siempre es el decimal corto de
    siempre; cuando ese cae del lado equivocado (0.1 < 0.1000000000000000055…), gana una o dos cifras
    (0.10000000000000001). ``exacto`` dice si lo escrito es el valor archivado."""
    valor = float(valor)
    if valor == 0:
        return ("num", "0"), True
    binario = Decimal(valor)
    redondeo = ROUND_CEILING if superior else ROUND_FLOOR
    escrito = binario
    for cifras in range(len(Decimal(repr(valor)).as_tuple().digits), 19):
        candidato = Context(prec=cifras, rounding=redondeo).plus(binario)
        if float(candidato) == valor:
            escrito = candidato
            break
    return _escrito(escrito), escrito == binario


def valor_escrito(nodo):
    """El número exacto que escribe un nodo numérico (``num``, con signo, ``sci`` o m · 2ᵉ); None si no es uno.
    Sirve para saber, sin evaluar nada, si lo escrito es el valor archivado o solo lo representa."""
    tipo = nodo[0]
    try:
        if tipo == "num":
            return Fraction(Decimal(nodo[1].replace("−", "-")))
        if tipo == "sci":
            return valor_escrito(nodo[1]) * Fraction(10) ** int(nodo[2].replace("−", "-"))
    except (ArithmeticError, TypeError, ValueError):
        return None
    if tipo == "row":
        partes = nodo[1]
        if len(partes) == 2 and partes[0] == MENOS:
            valor = valor_escrito(partes[1])
            return None if valor is None else -valor
        if len(partes) == 3 and partes[1] == ("op", "·") and partes[2][0] == "sup":
            mantisa, exponente = valor_escrito(partes[0]), valor_escrito(partes[2][2])
            if mantisa is not None and exponente is not None and exponente.denominator == 1:
                return mantisa * Fraction(2) ** int(exponente)
    return None


def escrito_exacto(nodo, valor):
    """¿Lo que escribe ``nodo`` es exactamente el float archivado ``valor``?"""
    return valor_escrito(nodo) == Fraction(float(valor))


def abscisa(valor):
    """Una abscisa introducida (extremo inicial, aproximación inicial): (decimal más corto, valor de máquina o None).

    El decimal más corto (0.1) es lo que se introdujo y el que identifica al float, pero el motor evalúa f en el
    float (0.1000000000000000055511151231257827021181583404541015625). Si no coinciden, el segundo nodo es la
    abscisa exacta: la que hay que escribir junto a una evaluación para que su signo valga para lo escrito (R5-01)."""
    introducida = flotante(valor, 17)
    return introducida, None if escrito_exacto(introducida, valor) else exacto(valor)


def umbral(valor, escala=1):
    """El umbral de máquina con el que compara el motor: el decimal más corto que lo identifica (en la escala del
    criterio, × 100 en un porcentaje, en Decimal). La medida escrita guarda con él la relación de los floats."""
    return _escrito(Decimal(repr(float(valor))) * escala)


def tolerancia_es_umbral(texto, valor, criterio):
    """¿La tolerancia escrita vale exactamente lo que ``umbral`` escribe? Se lee como la lee la app (fracción exacta,
    el porcentaje como proporción), sin pasar por float: 0.000061035156250000000001 y 0.00006103515625 son el
    mismo float, pero solo el segundo es el umbral escrito (R5-02)."""
    from backend.tolerancias import leer_tolerancia

    if not (texto or "").strip() or valor is None:
        return False
    try:
        literal, _ = leer_tolerancia(texto, criterio, predeterminada=valor, admitir_fraccion=True)
    except ValueError:
        return False
    return literal == Fraction(Decimal(repr(float(valor))))


def _redondeada(decimal, precision, llano):
    if llano:
        return decimal.quantize(Decimal(1).scaleb(-precision), ROUND_HALF_EVEN)
    return Context(prec=precision, rounding=ROUND_HALF_EVEN).plus(decimal)


def magnitud(valor, cifras=3, frente_a=None, escala=1):
    """Cambios, errores, residuos y medidas: 6 decimales entre 10⁻³ y 10¹⁵ y fuera, notación científica (8.43 × 10⁻⁷).

    ``escala`` (100 en un porcentaje) se aplica en Decimal: una proporción finita enorme nunca desborda a infinito.
    Con ``frente_a`` (el umbral del criterio, en la escala de ``valor``), lo escrito gana cifras hasta guardar con el
    umbral escrito la relación de los floats archivados (<, = o >): 6.1035 × 10⁻⁵ frente a ε = 0.00006102, no
    6.10 × 10⁻⁵. La relación sale de los valores archivados; el redondeo solo decide cuántas cifras se escriben."""
    if valor is None:
        return ("txt", "—")
    valor = float(valor)
    if valor == 0:
        return ("num", "0")
    decimal = Decimal(repr(valor)) * escala
    llano = Decimal("1e-3") <= abs(decimal) < Decimal("1e15")
    precision = 6 if llano else cifras
    if frente_a is not None:
        umbral = float(frente_a)
        referencia, relacion = Decimal(repr(umbral)) * escala, (valor > umbral) - (valor < umbral)
        forma = decimal.normalize().as_tuple()
        maxima = -forma.exponent if llano else len(forma.digits)
        while precision < maxima and _signo(_redondeada(decimal, precision, llano) - referencia) != relacion:
            precision += 1
    escrito = _redondeada(decimal, precision, llano)
    if llano:
        return numero(format(escrito.normalize(), "f"))
    exponente = escrito.adjusted()
    return ("sci", numero(format(escrito.scaleb(-exponente), f".{precision - 1}f")), str(exponente))


def tolerancia(texto, normalizada=None):
    """La tolerancia como se escribió («10^-6», «1e-6», «0.01%»), en notación matemática."""
    texto = (texto or "").strip()
    potencia = re.fullmatch(r"10\s*\^\s*\(?\s*([−-]?\d+)\s*\)?|10([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)", texto)
    if potencia:
        exponente = potencia[1] or potencia[2].translate(_SUPERINDICES)
        return ("sup", ("num", "10"), ("num", exponente.replace("-", "−")))
    cientifica = re.fullmatch(r"(\d+(?:\.\d+)?)\s*[eE]\s*([−-]?\d+)", texto)
    if cientifica:
        return ("sci", ("num", cientifica[1]), str(int(cientifica[2].replace("−", "-"))))
    if re.fullmatch(r"\d+(?:[.,]\d+)?\s*%", texto):
        # Un número y « %», como la medida porcentual junto a la que se lee.
        return M(("num", texto.rstrip("%").strip()), ("txt", " %"))
    if re.fullmatch(r"\d+(?:\.\d+)?", texto):
        return ("num", texto)
    if texto:
        return ("txt", texto)
    return magnitud(normalizada) if normalizada is not None else ("txt", "predeterminada")


def prosa(texto, incognitas=True):
    """Un texto que guardó el motor («Las variables x7 y x8…», «0 = -20/7», «2^3 = 8») con la notación del resultado
    en la app: el menos de un número como signo y no como guion, potencias enteras como superíndice y, salvo
    ``incognitas=False`` (conjuntos, donde «x1» puede ser un nombre), las incógnitas con subíndice. Lo escrito entre
    comillas es un elemento de texto y no cambia."""
    from ..templatetags.numeros import incognitas as con_subindices

    partes = re.split(f"({_LITERAL})", str(texto))
    for i in range(0, len(partes), 2):  # los impares son los literales
        parte = re.sub(r"(?<![\w)\]])-(?=\d)", "−", partes[i])
        parte = re.sub(r"(?<=\d)\^(\d+)", lambda e: e[1].translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")), parte)
        partes[i] = con_subindices(parte) if incognitas else parte
    return "".join(partes)


def con_barras(texto):
    """«|A ∪ B| = |A| + |B| − |A ∩ B|»: cada par de barras es un cardinal, no dos operadores sueltos."""
    nodos = []
    for trozo in re.split(r"(\|[^|]+\|)", str(texto)):
        if trozo.startswith("|") and trozo.endswith("|") and len(trozo) > 2:
            nodos.append(("abs", lineal(trozo[1:-1].strip())))
        elif trozo.strip():
            nodos.append(lineal(trozo))
    return ("row", nodos)


def relacion(valor, decimales=8):
    """«=» si lo que se escribe (``flotante(valor, decimales)``) es el valor guardado; «≈» si se redondeó."""
    from ..presentacion_numerica import representar_flotante

    if valor is None:
        return ("op", "=")
    _, variantes = representar_flotante(float(valor))
    return ("op", "≈") if variantes and str(decimales) in variantes["aproximados"] else ("op", "=")


def cota(valor, cifras=3):
    """Una cota de distancia por exceso: se redondea hacia arriba, nunca promete menos de lo demostrado."""
    from decimal import Context, ROUND_CEILING

    if valor is None:
        return ("txt", "—")
    if float(valor) == 0:
        return ("num", "0")
    redondeada = Context(prec=cifras, rounding=ROUND_CEILING).create_decimal_from_float(float(valor))
    if abs(redondeada) >= Decimal("0.001"):
        return numero(format(redondeada, "f"))
    exponente = redondeada.adjusted()
    return ("sci", numero(format(redondeada.scaleb(-exponente), "f")), str(exponente))


def tabular(valor, decimales=8, cifras=6):
    """Un valor de tabla: ``decimales`` fijos (como la app) salvo que dejarían menos de ``cifras`` significativas;
    entonces notación científica. f′(xₙ) = −0.00000144 pierde cifras; −1.44236 × 10⁻⁶ no."""
    if valor is None:
        return ("txt", "—")
    valor = float(valor)
    if valor == 0 or abs(valor) >= 10 ** (cifras - decimales - 1):
        return flotante(valor, decimales)
    mantisa, exponente = f"{valor:.{cifras - 1}e}".split("e")
    return ("sci", numero(mantisa.rstrip("0").rstrip(".") if "." in mantisa else mantisa), str(int(exponente)))
