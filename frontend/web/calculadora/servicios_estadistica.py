"""Tabla de frecuencias: lectura de CSV y presentación de lo que cuenta ``backend.estadistica``.

Escribir los datos e importarlos termina en el mismo sitio: una lista de celdas de texto. Aquí no se
cuenta nada; el motor recibe esa lista y este módulo le pone rótulos, porcentajes y denominadores.
"""

import csv
import hashlib
import io
import re

from backend.estadistica import normalizar_etiqueta, tabla_frecuencias
from backend.redondeo import redondear_cociente
from backend.sistemas_numericos.conversion import escribir_decimal_exacto

MAX_OBSERVACIONES = 5000
MAX_ETIQUETA = 80
# El nombre identifica la pregunta, así que admite el encabezado entero; MAX_ETIQUETA es para los valores.
MAX_VARIABLE = 500
MAX_DISTINTOS = 60
MAX_CSV_KB = 512
MAX_COLUMNAS = 60
FILAS_PREVIAS = 8

TIPOS = {"nominal": "Nominal", "ordinal": "Ordinal", "numerico": "Numérica"}
NOMBRES_SEPARADOR = {",": "coma", ";": "punto y coma", "\t": "tabulador", "": "ninguno (una sola columna)"}
# Un carácter que ningún CSV usa: con él, csv entiende las comillas pero no parte la fila.
_SIN_SEPARADOR = "\x1f"
_COMA_ENTRE_CIFRAS = re.compile(r"(?<=\d),(?=\d)")


# ---- Celdas ----

def lineas_de(texto):
    """Las líneas tal como llegaron. El último salto termina la última línea; no añade otra en blanco."""
    lineas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lineas[-1] == "":
        lineas.pop()
    return lineas


def celdas_de(texto):
    """Una observación por línea. Una línea sin nada visible sigue siendo una observación."""
    return [normalizar_etiqueta(linea) for linea in lineas_de(texto)]


def _celda_csv(campo):
    """Un tabulador o un salto que quedaba dentro de la celda se conserva: recortar un invisible no puede esconderlo."""
    celda = campo.strip()
    return celda if any(c in celda for c in "\t\r\n") else normalizar_etiqueta(celda)


def nombre_de_columna(encabezado):
    """El encabezado completo, en una línea. Si ni así cabe, una huella lo distingue de otro que empiece igual."""
    nombre = re.sub(r"\s*[\r\n\t]+\s*", " ", encabezado).strip()
    if len(nombre) <= MAX_VARIABLE:
        return nombre
    huella = hashlib.sha256(nombre.encode("utf-8")).hexdigest()[:8]
    return f"{nombre[:MAX_VARIABLE - 11].rstrip()} [{huella}]"


def texto_de(celdas):
    """La inversa de ``celdas_de``: cada celda termina su línea, así las vacías finales no se pierden."""
    return "".join(f"{celda}\n" for celda in celdas)


def _porcentaje(fraccion):
    centesimas, inexacto = redondear_cociente(fraccion.numerator * 10_000, fraccion.denominator)
    return f"{centesimas // 100}.{centesimas % 100:02d}", inexacto


def rotulo_numero(valor):
    """El valor exacto: decimal si termina (5/2 → 2.5) y fracción si no (1/3)."""
    try:
        texto = escribir_decimal_exacto(valor)
    except ValueError:
        texto = str(valor)
    return texto.replace("-", "−")


def _contar(cantidad, singular, plural=None):
    return f"{cantidad} {singular if cantidad == 1 else plural or singular + 's'}"


def presentar_frecuencias(datos):
    """El resultado que muestra la hoja y archiva el cuaderno; las proporciones siguen siendo Fraction."""
    tipo, escala = datos["tipo"], datos["escala"]
    tabla = tabla_frecuencias(datos["celdas"], tipo=tipo, orden=escala if tipo == "ordinal" else None)
    if not tabla["validos"]:
        raise ValueError("Todas las observaciones están en blanco: no hay nada que contar.")
    if len(tabla["filas"]) > MAX_DISTINTOS:
        raise ValueError(
            f"Hay {len(tabla['filas'])} valores distintos y la tabla admite hasta {MAX_DISTINTOS}. "
            "Esta herramienta cuenta valores sin agruparlos en intervalos; comprueba también que la columna no sea un identificador.")
    redondeado, filas = False, []
    for fila in tabla["filas"]:
        fila = dict(fila)
        fila["rotulo"] = rotulo_numero(fila["valor"]) if tipo == "numerico" else fila["valor"]
        fila["porcentaje"], inexacto = _porcentaje(fila["relativa"])
        redondeado |= inexacto
        if "relativa_acumulada" in fila:
            fila["porcentaje_acumulado"], inexacto = _porcentaje(fila["relativa_acumulada"])
            redondeado |= inexacto
        filas.append(fila)
    observados = {fila["valor"] for fila in filas}
    maximo = max(fila["absoluta"] for fila in filas)
    mayores = [fila["rotulo"] for fila in filas if fila["absoluta"] == maximo]
    mayor = (f"La barra más larga es la de {mayores[0]}, con {maximo} de {tabla['validos']}." if len(mayores) == 1
             else f"{len(mayores)} barras comparten la mayor longitud, con {maximo} de {tabla['validos']} cada una.")
    return tabla | {
        "variable": datos["variable"], "definicion": datos["definicion"], "tipo_nombre": TIPOS[tipo],
        "escala": escala if tipo == "ordinal" else [], "filas": filas, "maximo": maximo, "redondeado": redondeado,
        "sin_observaciones": [nivel for nivel in escala if nivel not in observados] if tipo == "ordinal" else [],
        "descripcion_grafica": f"Gráfica de barras de {datos['variable']} con {_contar(len(filas), 'valor', 'valores')}. {mayor} "
                               "Los valores completos están en la tabla.",
    }


# ---- CSV ----

class CsvInvalido(ValueError):
    """Un archivo que no se puede leer, con lo que hay que corregir."""


class CsvAmbiguo(CsvInvalido):
    """Admite más de una lectura razonable: decide la persona, no el programa."""


def decodificar_csv(contenido):
    """(texto, aviso). Solo se afirma una codificación con BOM o UTF-8 válido; la otra se avisa."""
    if len(contenido) > MAX_CSV_KB * 1024:
        raise CsvInvalido(f"El archivo supera {MAX_CSV_KB} KB. Deja solo las columnas que necesitas.")
    if contenido.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        raise CsvInvalido("Es un libro de cálculo, no un CSV. Ábrelo y usa «Guardar como» → CSV UTF-8.")
    aviso = ""
    try:
        if contenido.startswith((b"\xff\xfe", b"\xfe\xff")):
            texto = contenido.decode("utf-16")
        else:
            try:
                texto = contenido.decode("utf-8-sig")
            except UnicodeDecodeError:
                texto = contenido.decode("cp1252")
                aviso = ("El archivo no está en UTF-8. Se leyó como Windows-1252: revisa que las tildes y la ñ se vean bien; "
                         "si no, guárdalo como CSV UTF-8.")
    except UnicodeDecodeError as error:
        raise CsvInvalido("No se reconoce la codificación del archivo. Guárdalo como CSV UTF-8.") from error
    if "\x00" in texto:
        raise CsvInvalido("El archivo no es texto. Guárdalo como CSV UTF-8.")
    if not texto.strip():
        raise CsvInvalido("El archivo está vacío.")
    return texto.replace("\r\n", "\n").replace("\r", "\n"), aviso


def _filas(texto, separador):
    """[(línea donde empieza, campos)] con el lector estándar en modo estricto."""
    lector = csv.reader(io.StringIO(texto, newline=""), delimiter=separador or _SIN_SEPARADOR, strict=True)
    filas, desde = [], 1
    try:
        for fila in lector:
            filas.append((desde, fila))
            desde = lector.line_num + 1
    except csv.Error as error:
        raise CsvInvalido(f"Revisa las comillas a partir de la línea {desde}: se abren y no se cierran, "
                          "o hay texto pegado a ellas.") from error
    return filas


def _leer(texto, separador):
    """Las filas si todas tienen los mismos campos; si no, el error que dice cuál se sale."""
    filas = _filas(texto, separador)
    llenas = [(linea, fila) for linea, fila in filas if fila]
    ancho = len(llenas[0][1])
    for linea, fila in llenas:
        if len(fila) != ancho:
            raise CsvInvalido(
                f"Con separador {NOMBRES_SEPARADOR[separador]}, la línea {llenas[0][0]} tiene {_contar(ancho, 'campo')} y la línea "
                f"{linea} tiene {len(fila)}. Corrige esa fila, o elige otro separador si no es ese.")
    if ancho > MAX_COLUMNAS:
        raise CsvInvalido(f"El archivo tiene {ancho} columnas y se admiten hasta {MAX_COLUMNAS}.")
    return filas, ancho


def detectar_separador(texto):
    """El único separador con el que el archivo se lee sin excepciones; si hay varios o ninguno, se pregunta."""
    posibles, error = [], None
    for separador in (";", "\t", ","):
        if separador not in texto:
            continue
        try:
            _, ancho = _leer(texto, separador)
        except CsvInvalido as motivo:
            error = error or motivo
        else:
            # Un solo campo por fila: ese signo solo aparece entre comillas y no separa nada.
            posibles.append(separador if ancho > 1 else "")
    comas_decimales = "," in texto and ";" not in texto and "\t" not in texto and "," not in _COMA_ENTRE_CIFRAS.sub("", texto)
    if comas_decimales or not (posibles or error):
        posibles.append("")
    posibles = list(dict.fromkeys(posibles))
    if len(posibles) == 1:
        return posibles[0]
    if posibles:
        lecturas = " o ".join(NOMBRES_SEPARADOR[s] for s in posibles)
        ayuda = " Las comas pueden separar columnas o ser decimales." if "," in posibles else ""
        raise CsvAmbiguo(f"Este archivo se puede leer de más de una forma: con separador {lecturas}.{ayuda} "
                         "Elige el separador correcto y vuelve a previsualizar.")
    raise CsvInvalido(f"{error} Si es una sola columna con ese signo dentro del texto, elige «Una sola columna».")


def leer_csv(texto, separador=None, con_encabezado=True):
    """Columnas del CSV con su nombre y sus celdas. ``separador`` None: detectarlo si no hay duda."""
    detectado = separador is None
    if detectado:
        separador = detectar_separador(texto)
    filas, ancho = _leer(texto, separador)
    # Con varias columnas, una línea vacía no es una fila; con una sola, es una observación en blanco.
    omitidas = sum(1 for _, fila in filas if not fila) if ancho > 1 else 0
    filas = [fila or [""] for _, fila in filas if fila or ancho == 1]
    encabezado = [nombre_de_columna(nombre) for nombre in filas.pop(0)] if con_encabezado else [""] * ancho
    if not filas:
        raise CsvInvalido("Solo hay una fila. Si no es un encabezado, indica que la primera fila ya son datos.")
    if len(filas) > MAX_OBSERVACIONES:
        raise CsvInvalido(f"El archivo tiene {len(filas)} filas de datos y se admiten hasta {MAX_OBSERVACIONES}.")
    columnas = []
    for i in range(ancho):
        celdas = [_celda_csv(fila[i]) for fila in filas]
        nombre = encabezado[i]
        repetido = nombre and encabezado.count(nombre) > 1
        columnas.append({
            "indice": i, "nombre": nombre, "celdas": celdas, "blancos": celdas.count(""), "distintos": len(set(celdas) - {""}),
            "rotulo": f"{nombre} (columna {i + 1})" if repetido else nombre or f"Columna {i + 1}",
        })
    return {"separador": NOMBRES_SEPARADOR[separador], "detectado": detectado, "columnas": columnas, "total": len(filas),
            "previas": [[_celda_csv(celda)[:MAX_ETIQUETA] for celda in fila] for fila in filas[:FILAS_PREVIAS]],
            "resto": max(0, len(filas) - FILAS_PREVIAS), "omitidas": omitidas}


def columna_de(lectura, indice):
    """Las celdas de la columna elegida, listas para el mismo cuadro donde se escriben a mano."""
    columna = lectura["columnas"][indice]
    for fila, celda in enumerate(columna["celdas"], 1):
        if "\n" in celda:
            raise CsvInvalido(f"En «{columna['rotulo']}», la fila de datos {fila} contiene un salto de línea dentro de la celda.")
    return columna
