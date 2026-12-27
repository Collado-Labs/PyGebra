"""Escribe el modelo editorial como fuente Typst para ``recursos/plantilla.typ``.

Separación entre datos y código: todo texto que procede de la persona o de un documento guardado
(títulos, enunciados, nombres, mensajes, expresiones originales) se escribe como literal de cadena:
``#"…";`` en el texto y ``"…"`` dentro de la matemática. Typst nunca lo interpreta como marcado ni como
código. Los identificadores matemáticos que se escriben tal cual son solo una letra de una lista cerrada;
los números, solo cifras. Los símbolos se escriben como caracteres Unicode o nombres fijos de esta tabla.
"""

import re

from .modelo import ANCHO_UTIL, RELACIONES, ancho, cm

_ESCAPES = {"−": "-", "+": "+", "=": "=", "·": "dot.op", "×": "times", "≈": "approx", "←": "arrow.l", "→": "arrow.r",
            "|": "bar.v", ",": "\\,", ";": "\\;", "/": "slash", "<": "<", ">": ">", "≤": "<=", "≥": ">=", ":": "\\:",
            "(": "\\(", ")": "\\)", "[": "\\[", "]": "\\]", "{": "\\{", "}": "\\}", "−1": "-1"}
# Símbolos seguros como un solo carácter dentro de la matemática de Typst.
_SIMBOLOS = frozenset("∪∩∖△∈∉⊆⊂⊄⊈≠∁…∅∞↔")
_LETRA = re.compile(r"^[A-Za-zα-ωΑ-Ωε𝛂𝟎]$")
_CIFRAS = re.compile(r"^\d+(?:\.\d+)?$")


def cadena(texto):
    """Literal de cadena Typst: barras, comillas y saltos de línea escapados."""
    return '"' + str(texto).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "") + '"'


# Una palabra así de larga sin espacios (una expresión escrita sin ellos, como la que se repite en el
# planteamiento) no tendría dónde partirse y saldría del papel sin que Typst lo señale.
_PALABRA_LARGA = re.compile(r"\S{40,}")
_TRAS_OPERADOR = re.compile(r"([+*/^=;,·])(?=\S)")
_MENOS = re.compile(r"(?<=\S)([-−])(?=\S)")


def _partible(palabra):
    # Se puede partir tras un operador o antes de un signo menos (U+200B, sin ancho), nunca tras el menos (U+2060):
    # en español Typst repetiría al principio de la línea siguiente el guion en que parte, y «2-» seguido de
    # «-(x-1)» se leería como dos signos.
    return _MENOS.sub("\u200b\\1\u2060", _TRAS_OPERADOR.sub("\\1\u200b", palabra.group()))


def texto(valor):
    """Un texto como literal; sus palabras muy largas (sin espacios) se parten como una fórmula, en sus
    operadores, sin cambiar ningún carácter visible."""
    return f"#{cadena(_PALABRA_LARGA.sub(_partible, str(valor)))};"


def mat(nodo):
    """Un nodo de ``matematica`` como matemática de Typst."""
    tipo = nodo[0]
    if tipo == "row":
        hijos = [n for n in nodo[1] if n is not None]
        return mat(hijos[0]) if len(hijos) == 1 else " ".join(mat(n) for n in hijos)
    if tipo == "num":
        return nodo[1] if _CIFRAS.match(nodo[1]) else cadena(nodo[1])
    if tipo == "var":
        nombre, indice = nodo[1], nodo[2]
        base = nombre if _LETRA.match(nombre) else ("f'" if nombre == "f′" else (nombre if nombre in _SIMBOLOS else cadena(nombre)))
        return f"{base}_({indice if _CIFRAS.match(indice) else cadena(indice)})" if indice else base
    if tipo == "op":
        simbolo = nodo[1]
        if simbolo in _ESCAPES:
            return _ESCAPES[simbolo]
        return simbolo if simbolo in _SIMBOLOS else cadena(simbolo)
    if tipo == "frac":
        return f"frac({mat(nodo[1])}, {mat(nodo[2])})"
    if tipo in ("sup", "sub"):
        if tipo == "sup" and nodo[2] in (("txt", "′"), ("txt", "″")):
            return mat(nodo[1]) + ("'" if nodo[2][1] == "′" else "''")
        base, otro = _sin_fila(nodo[1]), mat(nodo[2])
        clave = "t" if tipo == "sup" else "b"
        if tipo == "sup" and base[0] in ("row", "frac", "sup", "sci", "fn"):
            # Una base que no es un átomo se agrupa: «e^(x)^(2)» se leería eˣ con un 2 suelto y «2 times
            # 10^(-1)^(2)» elevaría solo el 10 (RPDF-02). Lo decide el nodo, no el texto original.
            return f"lr(\\( {mat(base)} \\))^({otro})"
        if base[0] in ("row", "frac"):
            return f"attach({mat(base)}, {clave}: {otro})"
        return f"{mat(base)}{'^' if tipo == 'sup' else '_'}({otro})"
    if tipo == "sqrt":
        return f"sqrt({mat(nodo[1])})"
    if tipo == "fn":
        nombre = f"op({cadena(nodo[1])})"
        if len(nodo) > 3:
            nombre += f"^({mat(nodo[3])})"
        return f"{nombre}({mat(nodo[2])})"
    if tipo == "fnombre":
        return f"op({cadena(nodo[1])})"
    if tipo == "paren":
        return f"lr({_ESCAPES.get(nodo[2], cadena(nodo[2]))} {mat(nodo[1])} {_ESCAPES.get(nodo[3], cadena(nodo[3]))})"
    if tipo == "txt":
        return cadena(nodo[1])
    if tipo == "abs":
        return f"abs({mat(nodo[1])})"
    if tipo == "norma":
        return f"norm({mat(nodo[1])})_oo"
    if tipo == "sci":
        return f"{mat(nodo[1])} times 10^({nodo[2].replace('−', '-')})"
    if tipo == "mat":
        filas, barra = nodo[1], nodo[2]
        cuerpo = "; ".join(", ".join(mat(c) for c in fila) for fila in filas)
        aumento = f"augment: #{barra}, " if barra else ""
        return f'mat(delim: "[", row-gap: #0.5em, column-gap: #0.75em, {aumento}{cuerpo})'
    raise ValueError(f"Nodo matemático desconocido: {tipo}")


def _sin_fila(nodo):
    while nodo[0] == "row" and len([n for n in nodo[1] if n is not None]) == 1:
        nodo = [n for n in nodo[1] if n is not None][0]
    return nodo


def _partes_de_relacion(nodo):
    """Corta una fila antes de cada relación de primer nivel: «A + B», «= […]», «= […]»."""
    nodo = _sin_fila(nodo)
    if nodo[0] != "row":
        return [nodo]
    partes, actual = [], []
    for hijo in nodo[1]:
        if hijo is not None and hijo[0] == "op" and hijo[1] in RELACIONES and actual:
            partes.append(("row", actual))
            actual = []
        if hijo is not None:
            actual.append(hijo)
    partes.append(("row", actual))
    return partes


_SIGNOS = frozenset({"+", "−"})
# Un grupo entre delimitadores se abre (se puede partir dentro) si estimado ocupa más que esta fracción del
# ancho útil: los pequeños, como (t) o [998, 1002], siguen enteros.
ABRIR = 0.3


def _hijos(nodo):
    nodo = _sin_fila(nodo)
    return [n for n in nodo[1] if n is not None] if nodo[0] == "row" else [nodo]


def _abre(nodo):
    """Un grupo entre delimitadores ancho y con dónde cortar en su propio nivel: «(t + 1, …)», no «(t)»."""
    return (nodo[0] == "paren" and cm(nodo) > ABRIR * ANCHO_UTIL
            and any(n[0] == "op" and n[1] in RELACIONES | _SIGNOS | {","} for n in _hijos(nodo[1])[1:]))


def _segmentos(nodo):
    """Los cortes seguros de una fórmula larga, según su estructura: ``(cabeza, segmentos)`` o None.

    Se corta antes de una relación o de un signo binario (no del signo de un término que abre la fórmula o un
    grupo) y después de la coma que separa las componentes de un grupo abierto. Fracciones, radicales,
    potencias, funciones, matrices y grupos pequeños son indivisibles: nunca se corta dentro de ellos. Cada
    segmento es ``(forzado, clase, elementos)``; un elemento es matemática de Typst o ``("a"|"c", delimitador)``
    de un grupo abierto. La ``cabeza`` (lo que precede a la primera relación, si es corto) queda alineada a la
    izquierda de las líneas.
    """
    hijos = _hijos(nodo)
    cabeza = None
    primera = next((i for i, n in enumerate(hijos) if n[0] == "op" and n[1] in RELACIONES), None)
    if primera and cm(("row", hijos[:primera])) <= ABRIR * ANCHO_UTIL:
        cabeza, hijos = mat(("row", hijos[:primera])), hijos[primera:]
    segmentos = [[False, None, []]]
    operando = False  # si lo anterior es un operando: entonces un signo es binario y se puede cortar ante él

    def recorrer(lista, abierto):
        nonlocal operando
        for hijo in lista:
            if hijo[0] == "op" and operando and hijo[1] in RELACIONES | _SIGNOS:
                segmentos.append([False, "relation" if hijo[1] in RELACIONES else "binary", [mat(hijo)]])
                operando = False
            elif hijo[0] == "op" and hijo[1] == "," and abierto:
                segmentos[-1][2].append(mat(hijo))
                segmentos.append([True, None, []])
                operando = False
            elif _abre(hijo):
                segmentos[-1][2].append(("a", _ESCAPES.get(hijo[2], cadena(hijo[2]))))
                operando = False
                recorrer(_hijos(hijo[1]), True)
                segmentos[-1][2].append(("c", _ESCAPES.get(hijo[3], cadena(hijo[3]))))
                operando = True
            else:
                segmentos[-1][2].append(mat(hijo))
                operando = hijo[0] != "op"

    recorrer(hijos, False)
    segmentos = [s for s in segmentos if s[2]]
    if len(segmentos) < 2:
        return None
    return cabeza, segmentos


def _elementos(elementos):
    """Los elementos de un segmento en Typst: la matemática seguida se une; el signo inicial va aparte."""
    salida, texto_actual = [], []
    for i, e in enumerate(elementos):
        if isinstance(e, tuple):
            if texto_actual:
                salida.append(f"$ {' '.join(texto_actual)} $")
                texto_actual = []
            salida.append(f"({e[0]}: ${e[1]}$)")
        else:
            texto_actual.append(e)
            if i == 0:
                salida.append(f"$ {e} $")
                texto_actual = []
    if texto_actual:
        salida.append(f"$ {' '.join(texto_actual)} $")
    return "(" + ", ".join(salida) + ",)"


def _tiene_relacion(ecuacion):
    ecuacion = _sin_fila(ecuacion)
    return ecuacion[0] == "row" and any(n is not None and n[0] == "op" and n[1] in RELACIONES for n in ecuacion[1])


def _alineada(ecuacion):
    """Una línea de un sistema, alineada en su primera relación."""
    ecuacion = _sin_fila(ecuacion)
    if ecuacion[0] == "row":
        hijos = [n for n in ecuacion[1] if n is not None]
        for i, n in enumerate(hijos):
            if n[0] == "op" and n[1] in RELACIONES:
                return f"{mat(('row', hijos[:i]))} &{mat(n)} {mat(('row', hijos[i + 1:]))}"
    return mat(ecuacion)


def partes(lista):
    return "".join(texto(x) if isinstance(x, str) else f"${mat(x)}$" for x in lista)


def celda(valor):
    return cadena(valor) if isinstance(valor, str) else f"${mat(valor)}$"


def bloque(b, compacto=False):
    tipo = b["tipo"]
    if tipo == "seccion":
        return f"#seccion({cadena(b['titulo'])})"
    if tipo == "ejercicio":
        return f"#ejercicio({cadena(b['numero'] or '')}, {cadena(b['titulo'])}, {cadena(b['enunciado'])})"
    if tipo == "resolucion":
        return f"#resolucion({cadena(b['herramienta'])}, {cadena(b['detalle'])})"
    if tipo == "parrafo":
        cuerpo = partes(b["partes"])
        ultimo = b["partes"][-1] if b["partes"] else ""
        # Un párrafo que presenta lo que sigue nunca queda solo al pie de una página.
        return f"#presenta[{cuerpo}]" if isinstance(ultimo, str) and ultimo.rstrip().endswith(":") else cuerpo
    if tipo == "etiqueta":
        if not isinstance(b["texto"], str):
            return f"#etiqueta[${mat(b['texto'])}$]"
        return f"#etiqueta({cadena(b['texto'])})"
    if tipo == "formula":
        # Lo que claramente cabe se escribe directo; solo lo que se acerca al límite se mide en Typst.
        if cm(b["math"]) <= HOLGADO * ANCHO_UTIL:
            return f"$ {mat(b['math'])} $"
        trozos = _partes_de_relacion(b["math"])
        apilada = ""
        if len(trozos) > 1:
            lineas = [f"{mat(trozos[0])} & {mat(trozos[1])}"] + [f"& {mat(trozo)}" for trozo in trozos[2:]]
            apilada = ", apilada: $ " + " \\\n  ".join(lineas) + " $"
        # Solo se usa si ni apilada cabe al mínimo legible: lo que ya cabía no cambia.
        partida = ""
        if cortes := _segmentos(b["math"]):
            cabeza, segmentos = cortes
            partida = (f", cabeza: {'none' if cabeza is None else f'$ {cabeza} $'}, segmentos: ("
                       + ", ".join(f"({_logico(forzado)}, {'none' if clase is None else cadena(clase)}, {_elementos(elementos)})"
                                   for forzado, clase, elementos in segmentos) + ",)")
        return f"#formula($ {mat(b['math'])} $" + apilada + partida + ")"
    if tipo == "sistema":
        # «x₅ es libre» no tiene relación en la que alinearse: va debajo del sistema, no colgada a su izquierda.
        ecuaciones = [e for e in b["ecuaciones"] if _tiene_relacion(e)]
        sueltas = [e for e in b["ecuaciones"] if not _tiene_relacion(e)]
        partes_sistema = []
        if ecuaciones and max((cm(e) for e in ecuaciones), default=0) <= HOLGADO * ANCHO_UTIL:
            partes_sistema.append("$ " + " \\\n  ".join(_alineada(e) for e in ecuaciones) + " $")
        elif ecuaciones:
            partes_sistema.append("#sistema(" + ", ".join(f"${_alineada(e)}$" for e in ecuaciones) + ")")
        if sueltas:
            partes_sistema.append("$ " + " \\\n  ".join(mat(e) for e in sueltas) + " $")
        return "\n\n".join(partes_sistema)
    if tipo == "operaciones":
        return "#operaciones(" + ", ".join(f"${mat(o)}$" for o in b["lista"]) + ")"
    if tipo == "pasos":
        columnas = columnas_de_pasos(b["ancho"], compacto)
        celda_cm = (ANCHO_UTIL - 0.5 * (columnas - 1)) / columnas
        celdas = ", ".join(f"paso({paso['numero']}, ${mat(paso['operacion'])}$, $ {mat(paso['matriz'])} $, "
                           f"ajustar: {_logico(cm(paso['matriz']) > HOLGADO * celda_cm)})" for paso in b["pasos"])
        return f"#pasos({columnas}, {celdas})"
    if tipo == "tabla":
        encabezado = ", ".join(celda(c) for c in b["encabezado"])
        filas = ", ".join(celda(c) for fila in b["filas"] for c in fila)
        partir = "true" if len(b["filas"]) > 12 else "false"
        ajustar = b.get("ancha", True)
        muestra = ""
        if ajustar and len(b["filas"]) > FILAS_SIN_SONDA:
            muestra = ", muestra: (" + ", ".join(celda(c) for c in _muestra(b["filas"], len(b["encabezado"]))) + ",)"
        grupos = ""
        if b.get("partes"):
            # Grupos de respaldo: solo se usan si Typst mide que la tabla entera no cabe al mínimo legible.
            grupos = ", partes: (" + ", ".join("(" + ", ".join(map(str, g)) + ",)" for g in b["partes"]) + ",)"
        return (f"#tabla({len(b['encabezado'])}, ({encabezado},), ({filas},), partir: {partir}, compacto: {_logico(compacto)}, "
                f"ajustar: {_logico(ajustar)}{muestra}{grupos})")
    if tipo == "grafica":
        return f"#grafica({cadena(b['archivo'])}, {cadena(b['pie'])}, ancho: {int(b.get('ancho', 86))}%, compacto: {_logico(compacto)})"
    if tipo == "resultado":
        partir = "true" if b.get("partir") or len(b["bloques"]) > 8 else "false"
        return (f"#resultado(partir: {partir}, compacto: {_logico(compacto)}, estado: {cadena(b.get('estado', 'exacto'))}, "
                f"rotulo: {cadena(b.get('rotulo', 'Resultado'))})[\n" + "\n\n".join(bloque(x, compacto) for x in b["bloques"]) + "\n]")
    if tipo == "anidado":
        return "#anidado[\n" + "\n\n".join(bloque(x, compacto) for x in b["bloques"]) + "\n]"
    if tipo == "nota":
        return f"#nota({cadena(b['nivel'])})[{partes(b['partes'])}]"
    if tipo == "aviso":
        return f"#aviso({cadena(b['nivel'])}, {cadena(b['texto'])})"
    raise ValueError(f"Bloque desconocido: {tipo}")


# Una tabla con más filas no se mide entera en Typst: su ancho lo deciden sus celdas más anchas (_muestra).
FILAS_SIN_SONDA = 8


def _muestra(filas, columnas):
    """Dos filas sintéticas con las dos celdas más anchas (estimadas) de cada columna.

    Una tabla toma el ancho de su celda más ancha en cada columna: medir esta muestra con el encabezado da
    el ancho de la tabla entera sin componer sus cientos de filas dos veces. Se toman dos candidatas por
    columna porque la estimación de ``ancho`` es aproximada.
    """
    def estimado(c):
        return len(c) * 0.9 if isinstance(c, str) else ancho(c)

    candidatas = [sorted((f[j] for f in filas), key=estimado, reverse=True)[:2] for j in range(columnas)]
    return [candidatas[j][min(k, len(candidatas[j]) - 1)] for k in range(2) for j in range(columnas)]


PAPELES = {"carta": "us-letter", "a4": "a4"}
# Por debajo de esta fracción del ancho útil (estimado) no hace falta medir en Typst.
HOLGADO = 0.7


def columnas_de_pasos(ancho, compacto):
    """Tantas columnas como quepan con holgura, hasta 4: una matriz pequeña no ocupa una fila entera."""
    for columnas in (4, 3, 2):
        if (ANCHO_UTIL - 0.5 * (columnas - 1)) / columnas >= ancho * 1.08:
            return columnas
    return 1


def _logico(valor):
    return "true" if valor else "false"


def _creado(fecha):
    """La fecha del PDF (metadatos) sin hora: el mismo contenido el mismo día da los mismos bytes."""
    partes = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", fecha)
    if not partes:
        return "none"
    dia, mes, ano = (int(x) for x in partes.groups())
    return f"datetime(year: {ano}, month: {mes}, day: {dia})"


def fuente(modelo, opciones):
    """La fuente ``documento.typ`` completa: la cabecera con los metadatos y un bloque por línea."""
    meta = modelo["meta"]
    # El índice lista secciones y ejercicios (niveles 1 y 2 de la plantilla): sin ninguno, ni rótulo ni salto.
    hay_entradas = any(b["tipo"] in ("seccion", "ejercicio") for b in modelo["bloques"])
    argumentos = {
        "titulo": cadena(meta["titulo"]), "autor": cadena(meta.get("autor") or ""),
        "institucion": cadena(meta.get("institucion") or ""), "fecha": cadena(meta.get("fecha") or ""),
        "ejercicios": str(int(meta["ejercicios"])), "resoluciones": str(int(meta["resoluciones"])),
        "papel": cadena(PAPELES[opciones.papel]), "diseno": cadena(opciones.diseno), "nivel": cadena(opciones.nivel),
        "portada": "true" if opciones.portada else "false", "indice": _logico(opciones.indice and hay_entradas),
        "creado": _creado(meta.get("fecha") or ""),
    }
    cabecera = ('#import "plantilla.typ": *\n#show: documento.with('
                + ", ".join(f"{clave}: {valor}" for clave, valor in argumentos.items()) + ")\n\n")
    return cabecera + "\n\n".join(bloque(b, opciones.diseno == "compacto") for b in modelo["bloques"]) + "\n"
