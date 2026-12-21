"""Colores de las barras de frecuencias: la única regla que usan la hoja y el PDF.

La apariencia es presentación: se guarda aparte de lo calculado y no cuenta en la huella. Vacía ({})
es la original, que sigue el acento del estilo y del tema en pantalla y el verde de la marca en el PDF.
"""

import re

# Tonos medios a propósito: se distinguen sobre el papel, la hoja clara y la oscura. El primero de cada
# paleta es el que se usa con «Un solo color».
PALETAS = {
    "pygebra": ("PyGebra", "Los de la aplicación.",
                ("#2a8c83", "#c2703d", "#5b7fc0", "#a8618f", "#7e8f3a", "#b0831c", "#8570b8", "#c25b5b")),
    "informe": ("Informe", "Sobrios, para un trabajo escrito.",
                ("#4478a8", "#a66a2c", "#3f8a68", "#8f639a", "#b35c5c", "#6f7f8c", "#7a8a30", "#2f8c96")),
    "presentacion": ("Presentación", "Vivos, para proyectar.",
                     ("#1f78e0", "#e8590c", "#0c9d61", "#ae47c9", "#d6336c", "#0b93b0", "#c27c0e", "#7950f2")),
    # Vecinas con distinta claridad, para que sigan separadas al fotocopiar.
    "impresion": ("Impresión", "Grises, para blanco y negro.", ("#555555", "#a3a3a3", "#777777", "#bdbdbd")),
    # Okabe-Ito sin el amarillo ni el negro, que desaparecen en uno de los dos fondos.
    "accesible": ("Daltonismo", "Se distinguen con daltonismo.",
                  ("#0072b2", "#e69f00", "#009e73", "#cc79a7", "#56b4e9", "#d55e00")),
}
MODOS = {"unico": "Un solo color", "categorias": "Un color por categoría"}
# El verde de la marca sobre papel: es lo que muestra el selector cuando la barra sigue al tema.
COLOR_ORIGINAL = "#1a6560"
MAX_CATEGORIAS = 60  # el mismo tope que las filas de la tabla
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


def _color(valor):
    return valor.lower() if isinstance(valor, str) and _HEX.fullmatch(valor) else ""


def normalizar(valor):
    """Lo guardado (o ausente, en fichas anteriores) con todas sus claves y solo valores válidos.
    Nada que venga de un documento o de un envío llega crudo a un ``style`` ni a un SVG."""
    valor = valor if isinstance(valor, dict) else {}
    paleta = valor.get("paleta")
    propios = valor.get("propios") if isinstance(valor.get("propios"), dict) else {}
    return {
        "modo": "categorias" if valor.get("modo") == "categorias" else "unico",
        "paleta": paleta if isinstance(paleta, str) and paleta in PALETAS else "pygebra",
        "color": _color(valor.get("color")),
        "propios": {str(i): c for i in range(MAX_CATEGORIAS) if (c := _color(propios.get(str(i))))},
    }


def colores(valor, cuantas):
    """Un color por categoría, en el orden de la tabla; None es el original (el del tema)."""
    a = normalizar(valor)
    secuencia = PALETAS[a["paleta"]][2]
    base = a["color"] or (None if a["paleta"] == "pygebra" else secuencia[0])
    return [a["propios"].get(str(i)) or (secuencia[i % len(secuencia)] if a["modo"] == "categorias" else base)
            for i in range(cuantas)]


def desde_formulario(datos):
    """La apariencia que describe el envío de la hoja; {} si queda igual que la original.

    Un selector de color siempre envía algo, así que solo cuenta como elegido si cambió respecto de lo
    que se pintó (``antes_…``); si no, vale lo que ya se había elegido (``propio_…``).
    """
    if "restaurar" in datos:
        return {}
    quitar = datos.get("quitar")

    def elegido(nombre, vigente=True):
        if quitar == nombre:
            return ""
        nuevo = _color(datos.get(f"color_{nombre}"))
        if nuevo and nuevo != _color(datos.get(f"antes_{nombre}")):
            return nuevo
        return datos.get(f"propio_{nombre}", "") if vigente else ""

    a = normalizar({
        "modo": datos.get("modo"), "paleta": datos.get("paleta"),
        # Elegir otra paleta reemplaza el color único; los de categorías concretas se quedan.
        "color": elegido("unico", vigente=datos.get("paleta") == datos.get("antes_paleta")),
        "propios": {str(i): elegido(str(i)) for i in range(MAX_CATEGORIAS)},
    })
    return {} if a == normalizar({}) else a


def para_la_hoja(valor, filas):
    """Lo que pinta la plantilla: estado, paletas y, por categoría, su fila y su color."""
    a = normalizar(valor)
    paletas = [{"clave": clave, "nombre": nombre, "uso": uso, "colores": secuencia, "muestras": " ".join(secuencia)}
               for clave, (nombre, uso, secuencia) in PALETAS.items()]
    categorias = [{"fila": fila, "color": color, "selector": color or COLOR_ORIGINAL, "propio": a["propios"].get(str(i), "")}
                  for i, (fila, color) in enumerate(zip(filas, colores(a, len(filas))))]
    unico = a["color"] or (PALETAS[a["paleta"]][2][0] if a["paleta"] != "pygebra" else "")
    return a | {"paletas": paletas, "modos": MODOS.items(), "categorias": categorias,
                "unico": unico or COLOR_ORIGINAL}
