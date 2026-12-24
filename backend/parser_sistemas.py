"""Conversion de sistemas escritos como texto en matrices aumentadas.

Este modulo es logica pura: recibe texto y devuelve una matriz, o lanza
ValueError. No imprime, no pide datos y no conoce ninguna interfaz.

Cada ecuacion pasa por tres etapas: se parsea cada miembro en terminos (lo
unico propio de esta sintaxis), se representa como expresion lineal y se
normaliza la igualdad (backend.expresiones). Por eso x1 + x2 = 6, x1 - 6 = -x2,
6 = x1 + x2 y x2 = 6 - x1 producen la misma fila [1, 1 | 6].
"""

import re
from fractions import Fraction
from functools import cache, partial
from itertools import chain, count, islice, pairwise

from backend.expresiones import (
    crear_expresion,
    expresion_desde_terminos,
    formatear_ecuacion,
    normalizar_igualdad,
)
from backend.funciones_reales import SIGNOS_MATEMATICOS
from backend.presupuesto_sistemas import (
    MENSAJE_NOTACION_CIENTIFICA,
    validar_dimensiones,
    validar_longitud_sistema,
    validar_valor_agrupado,
)
from backend.seguridad_numerica import restar_exacto, validar_espacios_numericos, validar_literal_numerico

SEPARADOR_ECUACIONES = ";"

_PREFIJO_ERROR = "Formato de sistema inválido"
# Caracteres de una línea que cita un aviso.
_CITA_MAXIMA = 60
# Sumas que se hacen, como mucho, para saber si una entrada completa admite otra división.
_RELECTURA_MAXIMA = 25_000

# Un literal es un entero, una fraccion o un decimal. Un termino es un signo y
# un literal, o un signo, un coeficiente opcional y una variable xN con N desde 1.
_LITERAL = r"\d+(?:/\d+)?|\d*\.\d+"
_TERMINO = re.compile(rf"([+-])({_LITERAL})?x([1-9]\d*)")
_CONSTANTE = re.compile(rf"[+-](?:{_LITERAL})")
_TERMINOS_CON_SIGNO = re.compile(r"[+-][^+-]+")
_ESPACIOS = re.compile(r"\s+")
_SALTO_DE_LINEA = re.compile(r"\r\n?|[\n\u2028\u2029]")  # los dos últimos llegan al pegar
_SIGNO = re.compile(r"[+=-]")
_LETRA = re.compile(r"[A-Za-z]")
_VARIABLE = re.compile(r"x\d+")
_FUNCION = re.compile(r"[A-Za-z]{2,}(?=\()")
# «0,5» o «-3,14»: una sola coma entre cifras y sin espacios. «1,000» también puede
# separar miles, así que con tres cifras tras una parte entera no se sugiere nada.
_SUBINDICES = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_NOMBRES = {"x": "x1", "y": "x2", "z": "x3", "w": "x4"}
_VARIABLE_NOMBRADA = re.compile(
    r"(?<![A-Za-z_])[xyzw](?![A-Za-z_0-9₀₁₂₃₄₅₆₇₈₉])")
_VARIABLE_INDEXADA = re.compile(r"(?<![A-Za-z_])x[0-9₀₁₂₃₄₅₆₇₈₉]+")
_INDICE_SEPARADO = re.compile(r"(?<![A-Za-z_])[xyzw][\d₀₁₂₃₄₅₆₇₈₉]*\s+[\d₀₁₂₃₄₅₆₇₈₉]")
_AGRUPACION_SEPARADA = re.compile(r"[\d_]\s+_|_\s+\d")
_EXPONENTE_SEPARADO = re.compile(r"[\d.]\s+e|[\d.]e(?:\s|[+-]\s)")
_FRACCION_AGRUPADA = re.compile(r"([+-])(?:\(([0-9]+/[0-9]+)\)|\(([0-9]+)\)/\(([0-9]+)\))(?=x[0-9]+|[+-]|$)")
_COMA_DECIMAL = re.compile(r"[+-]?([0-9]*),([0-9]+)")


def _simplificar(numero):
    # Un racional con denominador 1 se guarda como entero, igual que el resto
    # del proyecto.
    if numero.denominator == 1:
        return numero.numerator

    return numero


def _sugerir_punto(texto):
    coma = _COMA_DECIMAL.fullmatch(texto)
    if not coma or (coma[1].strip("0") and len(coma[2]) == 3):
        return ""
    return f" Usa punto para los decimales, por ejemplo {texto.replace(',', '.')}."


def convertir_a_numero(texto, *, limitar_entrada=False):
    """Convierte a un valor exacto; la web activa la inspección previa de literales.

    No reinterpreta la coma: si parece decimal, el error sugiere el punto.
    """
    if limitar_entrada:
        validar_literal_numerico(texto)
    try:
        numero = Fraction(_ESPACIOS.sub("", texto))
    except (ValueError, ZeroDivisionError):
        limpio = texto.strip()
        raise ValueError(f"'{limpio}' no es un número válido.{_sugerir_punto(limpio)}") from None

    return _simplificar(numero)


def _separar_terminos(expresion):
    # Separación de los términos: cada uno arrastra su propio signo.
    if not expresion.startswith(("+", "-")):
        expresion = "+" + expresion

    expresion = _FRACCION_AGRUPADA.sub(
        lambda m: m[1] + (m[2] or f"{m[3]}/{m[4]}"), expresion)
    terminos = _TERMINOS_CON_SIGNO.findall(expresion)
    if not terminos or "".join(terminos) != expresion:
        raise ValueError("cada + o - debe ir seguido de un número o de una variable xN")

    return terminos


def _validar_termino(termino):
    """Presupuesto web: ningun literal del termino llega a Fraction o int si es caro."""
    validar_literal_numerico(termino)
    coeficiente, variable, indice = termino[1:].partition("x")
    if variable:
        validar_literal_numerico(coeficiente)
        validar_literal_numerico(indice)


def _explicar_termino(termino):
    """Por que un termino no es un numero, xN ni un coeficiente seguido de xN."""
    cuerpo = termino[1:]
    funcion = _FUNCION.search(cuerpo)
    if funcion:
        return (
            f"{funcion.group()}(…) no forma parte de una ecuación lineal, "
            "que solo admite números y variables xN"
        )
    base, potencia, _ = cuerpo.partition("^")
    if potencia:
        if _VARIABLE.search(base):
            return "la ecuación deja de ser lineal porque eleva una variable a una potencia"
        return "las potencias no forman parte de esta sintaxis"
    if len(_VARIABLE.findall(cuerpo)) > 1:
        return "la ecuación deja de ser lineal porque multiplica dos variables"
    if re.search(r"/\(?x", cuerpo):
        return "la ecuación deja de ser lineal porque divide por una variable"
    if re.search(r"x\d+/", cuerpo):
        return "escribe la fracción antes de la variable, como 1/2x1"
    if "*" in cuerpo:
        return "escribe el coeficiente junto a la variable, sin *, como 2x1"
    if "(" in cuerpo or ")" in cuerpo:
        return "escribe cada término sin paréntesis, salvo fracciones como (1/2)x1"
    if "x" in cuerpo:
        return "solo se admiten variables x1, x2, ... con coeficientes numéricos"
    return f"«{cuerpo}» no es un número ni una variable xN"


def _leer_termino(termino):
    """(indice, coeficiente) de un termino con signo; el indice es None en un numero."""
    variable = _TERMINO.fullmatch(termino)
    if variable is None:
        if not _CONSTANTE.fullmatch(termino):
            raise ValueError(_explicar_termino(termino))
        try:
            return None, Fraction(termino)
        except ZeroDivisionError:
            raise ValueError("un número no puede tener denominador cero") from None

    signo, texto_coeficiente, texto_indice = variable.groups()
    coeficiente = Fraction(1)
    if texto_coeficiente is not None:
        try:
            coeficiente = Fraction(texto_coeficiente)
        except ZeroDivisionError:
            raise ValueError("un coeficiente no puede tener denominador cero") from None

    if signo == "-":
        coeficiente = -coeficiente

    return int(texto_indice), coeficiente


def _leer_miembro(miembro, *, limitar_entrada=False):
    """Terminos (indice, coeficiente) de un lado de la ecuacion, en el orden escrito.

    Con limitar_entrada, cada literal pasa por el presupuesto antes de convertirse.
    """
    compacto = _ESPACIOS.sub("", miembro)
    if "x" not in compacto:
        # Un lado que es un solo número conserva el contrato de siempre del
        # término independiente: 5., 1_000 y, en consola, 1e2.
        if limitar_entrada:
            validar_literal_numerico(compacto)
        try:
            return [(None, Fraction(compacto))]
        except (ValueError, ZeroDivisionError):
            pass

    return _leer_terminos(compacto, limitar_entrada)


def _leer_terminos(compacto, limitar_entrada):
    terminos = _separar_terminos(compacto)
    if limitar_entrada:
        for termino in terminos:
            _validar_termino(termino)

    return [_leer_termino(termino) for termino in terminos]


def _normalizar_variables(texto, *, limitar_entrada):
    # Las filas pueden omitir incógnitas. El nombre mantiene la misma columna en todo el sistema.
    texto = texto.translate(SIGNOS_MATEMATICOS).lower()
    if _INDICE_SEPARADO.search(texto):
        raise ValueError("escribe el índice completo junto a la variable, sin espacios, como x12 o x₁₂")
    validar_espacios_numericos(texto)
    if _EXPONENTE_SEPARADO.search(texto):
        if limitar_entrada:
            raise ValueError(MENSAJE_NOTACION_CIENTIFICA)
        raise ValueError("escribe cada número sin espacios dentro del literal")
    if _AGRUPACION_SEPARADA.search(texto):
        raise ValueError("escribe cada número sin espacios dentro del literal")
    compacto = _ESPACIOS.sub("", texto)
    if _VARIABLE_NOMBRADA.search(compacto) and _VARIABLE_INDEXADA.search(compacto):
        raise ValueError("usa x, y, z, w o bien x1, x2, … en todo el sistema, sin mezclar ambas notaciones")
    compacto = _VARIABLE_NOMBRADA.sub(lambda m: _NOMBRES[m[0]], compacto)
    return _VARIABLE_INDEXADA.sub(lambda m: m[0].translate(_SUBINDICES), compacto)


def _leer_ecuacion(ecuacion, *, limitar_entrada=False):
    """(coeficientes, termino independiente, ya estaba en forma estandar).

    Parsear cada lado, representarlo y normalizar la igualdad. Una variable
    escrita que se cancela conserva su columna con coeficiente 0.
    """
    lados = ecuacion.split("=")
    if len(lados) != 2:
        raise ValueError("cada ecuación debe contener un único signo '='")

    if not lados[0].strip() or not lados[1].strip():
        raise ValueError("cada ecuación necesita términos a ambos lados del '='")

    izquierda = _leer_miembro(lados[0], limitar_entrada=limitar_entrada)
    derecha = _leer_miembro(lados[1], limitar_entrada=limitar_entrada)
    escritas = sorted({indice for indice, _ in izquierda + derecha if indice is not None})
    if not escritas:
        raise ValueError("cada ecuación necesita al menos una variable xN")

    expresion, termino_independiente = normalizar_igualdad(
        expresion_desde_terminos(izquierda), expresion_desde_terminos(derecha)
    )
    coeficientes = {
        indice: expresion["coeficientes"].get(indice, Fraction(0)) for indice in escritas
    }
    if limitar_entrada:
        for valor in (*coeficientes.values(), termino_independiente):
            validar_valor_agrupado(valor)
    # Solo variables a la izquierda y un número a la derecha: nada que reescribir.
    estandar = (
        all(indice is not None for indice, _ in izquierda)
        and len(derecha) == 1
        and derecha[0][0] is None
    )

    return coeficientes, termino_independiente, estandar


def parsear_ecuacion(ecuacion, *, limitar_entrada=False):
    """Devuelve ({indice: coeficiente}, termino independiente) de una ecuacion.

    Los terminos pueden estar en ambos lados: x1 - 6 = -x2 da ({1: 1, 2: 1}, 6).
    """
    coeficientes, termino_independiente, _ = _leer_ecuacion(
        _normalizar_variables(ecuacion, limitar_entrada=limitar_entrada), limitar_entrada=limitar_entrada
    )
    return coeficientes, termino_independiente


def _aviso_linea_ambigua(anteriores, linea):
    def citar(texto):
        texto = " ".join(texto.split())
        return texto if len(texto) <= _CITA_MAXIMA else texto[:_CITA_MAXIMA - 1] + "…"

    return ValueError(
        f"{_PREFIJO_ERROR}: no queda claro si «{citar(linea)}» continúa «{citar(' '.join(anteriores))}» "
        "o empieza otra ecuación. Si empieza otra, pon ; al final de la anterior. "
        "Si continúa, escríbela en la misma línea. Ejemplo: 4x + y = 6; x + 3y = 7."
    )


def _exigir_una_lectura(lineas, actuales, inicios, dudas, relectura, limitar_entrada):
    """Lanza ValueError si las líneas también forman un sistema con otra división.

    La ecuación n empieza en inicios[n] y acaba donde empieza la siguiente; también
    podría acabar en dudas[n]. Una división vale si cada ecuación se puede leer, tiene
    una incógnita y, agrupada, cabe en el presupuesto. Los términos se leen una vez, con
    la gramática del lector, y se suman línea a línea: comparar dos cortes es restar dos
    sumas. Si relectura se agota no se afirma nada: _leer_sistema avisa de lo que falta.
    """
    fines = [*inicios[1:], len(lineas)]
    # Cada ecuación: su primer miembro, el segundo hasta la primera duda y un trozo por duda.
    escritas = []
    for inicio, fin, cortes in zip(inicios, fines, [*dudas, ()]):
        igual = next(i for i in range(inicio, fin) if "=" in actuales[i])
        primero, _, segundo = actuales[igual].partition("=")
        escritas.append([
            "\n".join([*actuales[inicio:igual], primero]),
            "\n".join([segundo, *actuales[igual + 1:(*cortes, fin)[0]]]),
            *("\n".join(actuales[desde:hasta]) for desde, hasta in pairwise([*cortes, fin])),
        ])

    def normalizar(trozos):
        texto = SEPARADOR_ECUACIONES.join(trozos)
        return _normalizar_variables(texto, limitar_entrada=limitar_entrada).split(SEPARADOR_ECUACIONES)

    leer = cache(partial(_leer_terminos, limitar_entrada=limitar_entrada))

    def sumar(bordes, trozos):
        """{borde: {índice: coeficiente}} de un miembro que crece hasta el primer trozo ilegible."""
        sumas, total = {}, {}
        try:
            for borde, trozo in zip(bordes, trozos):
                if len(sumas) == 1:
                    leer(trozos[0])  # «2.» y «1_000» solo valen como miembro completo.
                terminos = leer(trozo) if sumas else _leer_miembro(trozo, limitar_entrada=limitar_entrada)
                total = dict(total)
                for indice, coeficiente in terminos:
                    total[indice] = total.get(indice, 0) + coeficiente
                if limitar_entrada:
                    validar_dimensiones(1, max(filter(None, total), default=1))
                sumas[borde] = total
        except ValueError:
            pass
        return sumas

    try:
        normalizados = iter(normalizar(chain.from_iterable(escritas)))
    except ValueError:
        return  # Ninguna división se puede leer; el motivo lo da la lectura habitual.
    trozos = [list(islice(normalizados, len(escrita))) for escrita in escritas]
    izquierdas = [sumar([inicio], miembros[:1]) for inicio, miembros in zip(inicios, trozos)]
    derechas = [sumar([*cortes, fin], miembros[1:]) for cortes, fin, miembros in zip([*dudas, ()], fines, trozos)]
    for n, cortes in enumerate(dudas):
        if cortes:
            # La última línea dudosa se une al primer miembro siguiente: «- 2» y «x» serían «- 2x».
            union = "\n".join([*actuales[cortes[-1]:fines[n]], escritas[n + 1][0]])
            try:
                izquierdas[n + 1] |= sumar(cortes[::-1], [*normalizar([union]), *trozos[n][-2:1:-1]])
            except ValueError:
                pass

    def es_ecuacion(n, inicio, fin):
        izquierda, derecha = izquierdas[n].get(inicio), derechas[n].get(fin)
        if izquierda is None or derecha is None:
            return False
        indices = izquierda.keys() | derecha.keys()
        for indice in indices:
            a, b = izquierda.get(indice, Fraction(0)), derecha.get(indice, Fraction(0))
            # Restar dos fracciones de miles de cifras cuesta como cientos de restas corrientes.
            coste = 1 + (a.denominator.bit_length() * b.denominator.bit_length() >> 18)
            if next(islice(relectura, coste - 1, None), None) is None:
                return True  # Agotada: se deja de buscar.
            try:
                valor = restar_exacto(a, b)
                if limitar_entrada:
                    validar_valor_agrupado(valor)
            except ValueError:
                return False
        return any(indices)

    @cache
    def se_completa(n, inicio):
        # De vuelta en la división habitual, el resto se lee después como siempre.
        return inicio == inicios[n] or inicio in izquierdas[n] and any(
            es_ecuacion(n, inicio, fin) and (fin == len(lineas) or se_completa(n + 1, fin))
            for fin in reversed(derechas[n])
        )

    for n, inicio in enumerate(inicios[:-1]):
        for fin in dudas[n]:
            if fin in izquierdas[n + 1] and es_ecuacion(n, inicio, fin) and se_completa(n + 1, fin):
                if next(relectura, None) is None:
                    return
                raise _aviso_linea_ambigua(lineas[inicio:fin], lineas[fin])


def _separar_lineas(tramo, relectura, *, limitar_entrada=False):
    """Las ecuaciones de un tramo entre ';': una por línea, sin las líneas vacías.

    Una línea continúa la anterior si un operador las une: 'x1 + x2' y '= 6', o
    'x1 = 6' y '- x2'. Lanza ValueError si las líneas se pueden repartir de otra
    forma en ecuaciones válidas ('4x+y=6', '-x', '+3y=5') o si unirlas convirtiera
    el salto de línea en un producto ('6' y 'x' no son '6x').
    """
    lineas = [linea for linea in _SALTO_DE_LINEA.split(tramo) if linea.strip()]
    # Solo para reconocer los operadores; la ecuación conserva el texto escrito.
    actuales = [linea.translate(SIGNOS_MATEMATICOS).strip() for linea in lineas]
    inicios, dudas, posibles = [0], [], []
    con_igual = "=" in actuales[0]
    for i in range(1, len(lineas)):
        previa, actual = actuales[i - 1], actuales[i]
        pendiente = previa[-1] in "+-*/(="
        unidas = pendiente or actual[0] in "+-*/)="
        producto = not unidas and actual[0].isalpha() and not _LETRA.search(_SIGNO.split(previa)[-1])
        if con_igual and "=" in actual:
            inicios.append(i)
            dudas.append(posibles)
            posibles = []
        elif producto or con_igual and not unidas:
            raise _aviso_linea_ambigua(lineas[inicios[-1]:i], lineas[i])
        elif con_igual and not pendiente and actual[0] in "+-":
            posibles.append(i)
        con_igual = con_igual or "=" in actual

    if any(dudas):
        if limitar_entrada:
            validar_dimensiones(len(inicios), 1)
        _exigir_una_lectura(lineas, actuales, inicios, dudas, relectura, limitar_entrada)
    return ["\n".join(lineas[inicio:fin]).strip() for inicio, fin in pairwise([*inicios, len(lineas)])]


def _leer_sistema(texto, limitar_entrada):
    """Las ecuaciones escritas, su lectura y la matriz aumentada que producen.

    Las ecuaciones se separan con ';' o con saltos de línea y la
    cantidad de variables la marca el mayor indice que aparece en todo el sistema.
    La entrada web activa el presupuesto antes de dividir texto, reservar filas
    o convertir literales. Los consumidores de consola conservan su contrato.
    """
    if limitar_entrada and isinstance(texto, str):
        validar_longitud_sistema(texto)
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError(f"{_PREFIJO_ERROR}: el sistema no puede estar vacío.")

    if limitar_entrada:
        validar_dimensiones(texto.count(SEPARADOR_ECUACIONES) + 1, 1)

    # Separación de las ecuaciones: ';' y, dentro de cada tramo, los saltos de línea.
    tramos = [parte.strip() for parte in texto.split(SEPARADOR_ECUACIONES)]
    if any(not tramo for tramo in tramos):
        raise ValueError(
            f"{_PREFIJO_ERROR}: las ecuaciones se separan con un único ';' y "
            "ninguna puede quedar vacía."
        )
    # Un solo presupuesto para toda la entrada, aunque tenga muchos tramos.
    relectura = iter(range(_RELECTURA_MAXIMA)) if limitar_entrada else count()
    ecuaciones = [
        ecuacion for tramo in tramos
        for ecuacion in _separar_lineas(tramo, relectura, limitar_entrada=limitar_entrada)
    ]
    if limitar_entrada:
        # También cuentan las ecuaciones que solo separa un salto de línea.
        validar_dimensiones(len(ecuaciones), 1)

    try:
        normalizadas = _normalizar_variables(
            SEPARADOR_ECUACIONES.join(ecuaciones), limitar_entrada=limitar_entrada,
        ).split(SEPARADOR_ECUACIONES)
        analizadas = [
            _leer_ecuacion(ecuacion, limitar_entrada=limitar_entrada)
            for ecuacion in normalizadas
        ]
    except ValueError as error:
        raise ValueError(f"{_PREFIJO_ERROR}: {str(error).rstrip('.')}.") from None

    # Conversión a matriz aumentada: las variables ausentes valen cero.
    cantidad_variables = max(max(coeficientes) for coeficientes, _, _ in analizadas)
    if limitar_entrada:
        validar_dimensiones(len(analizadas), cantidad_variables)
    if next(relectura, None) is None:
        raise ValueError(
            f"{_PREFIJO_ERROR}: hay demasiadas líneas que empiezan por + o - para comprobar "
            "dónde acaba cada ecuación. Separa las ecuaciones con ;. Ejemplo: 4x + y = 6; x + 3y = 7."
        )
    matriz = []
    for coeficientes, termino_independiente, _ in analizadas:
        fila = [0] * cantidad_variables
        for indice, coeficiente in coeficientes.items():
            fila[indice - 1] = _simplificar(coeficiente)
        fila.append(_simplificar(termino_independiente))
        matriz.append(fila)

    return ecuaciones, analizadas, matriz


def analizar_sistema(texto, *, limitar_entrada=False):
    """Devuelve (matriz aumentada, ecuaciones reescritas) de un sistema escrito.

    Cada reescrita es un dict con su numero, el texto original y su forma
    estandar, para que una interfaz explique el paso. Las ecuaciones que ya
    tenian solo variables a la izquierda y un numero a la derecha no aparecen.
    """
    ecuaciones, analizadas, matriz = _leer_sistema(texto, limitar_entrada)
    reescritas = [
        {
            "numero": numero,
            "original": " ".join(ecuacion.split()),
            "estandar": formatear_ecuacion(crear_expresion(0, coeficientes), termino_independiente),
        }
        for numero, (ecuacion, (coeficientes, termino_independiente, estandar)) in enumerate(
            zip(ecuaciones, analizadas), start=1
        )
        if not estandar or _VARIABLE_NOMBRADA.search(_ESPACIOS.sub("", ecuacion).lower())
    ]
    return matriz, reescritas


def parsear_sistema(texto, *, limitar_entrada=False):
    """Convierte un sistema escrito como texto en su matriz aumentada.

    Solo la matriz: el backend matematico no necesita saber como se escribio
    cada ecuacion (analizar_sistema da tambien las reescritas).
    """
    _, _, matriz = _leer_sistema(texto, limitar_entrada)
    return matriz


def construir_matriz_aumentada(coeficientes, terminos_independientes):
    """Une los coeficientes de cada ecuacion con su termino independiente.

    Produce la misma estructura que `parsear_sistema`, para que el ingreso
    manual y el textual sean intercambiables.
    """
    if not coeficientes:
        raise ValueError("Un sistema necesita al menos una ecuación.")

    if len(coeficientes) != len(terminos_independientes):
        raise ValueError("Cada ecuación necesita un término independiente.")

    matriz = []
    for fila, termino_independiente in zip(coeficientes, terminos_independientes):
        if not fila:
            raise ValueError("Cada ecuación necesita al menos una variable.")
        matriz.append(list(fila) + [termino_independiente])

    return matriz
