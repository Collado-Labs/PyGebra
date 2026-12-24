"""Gráficas del PDF en SVG, desde los datos guardados: nunca se vuelve a muestrear ni a calcular.

- Raíces: ``graficas_raices`` (una construcción por método).
- ``venn``: 1 a 3 conjuntos con las regiones del resultado sombreadas (rayado + tinte, legible en gris).
- ``barras``: frecuencias de una variable, una barra por valor.
- ``recta``: intervalos de la recta real, una fila por operando y el resultado.

Los textos usan las fuentes del documento (Typst compone el SVG con ellas). Todo texto que llega de la
persona se escapa como XML.
"""

import math
import textwrap
from xml.sax.saxutils import escape

TINTA, ACENTO, TENUE, TINTE = "#1b1f1e", "#1A6560", "#6b6b6b", "#d7e8e5"
FUENTE = "font-family=\"Source Sans 3\""


def _numero(valor):
    """Una marca de eje legible: 2.5, −0.25, 1e+06 → 1·10⁶ se evita con pasos «bonitos»."""
    texto = f"{valor:.6g}"
    if "e" in texto:
        mantisa, exponente = texto.split("e")
        texto = f"{mantisa}·10^{int(exponente)}"
    return texto.replace("-", "−")


def _marcas(inferior, superior, cuantas=6):
    if superior <= inferior:
        return [inferior]
    crudo = (superior - inferior) / cuantas
    potencia = 10 ** math.floor(math.log10(crudo))
    paso = min((p * potencia for p in (1, 2, 2.5, 5, 10)), key=lambda p: abs(p - crudo))
    inicio = math.ceil(inferior / paso) * paso
    return [round(inicio + i * paso, 12) for i in range(int((superior - inicio) / paso) + 1)]


# ---- Venn ----

_CENTROS = {1: [(200, 125)], 2: [(165, 125), (255, 125)], 3: [(170, 105), (250, 105), (210, 172)]}
_RADIO = {1: 78, 2: 78, 3: 70}
# Dónde escribir el contenido de cada región (máscara → punto), para 1, 2 y 3 conjuntos.
_ANCLAS = {
    1: {0: (52, 40), 1: (200, 125)},
    2: {0: (52, 40), 1: (130, 125), 2: (290, 125), 3: (210, 125)},
    3: {0: (52, 40), 1: (140, 90), 2: (280, 90), 4: (210, 205), 3: (210, 85), 5: (172, 150), 6: (248, 150), 7: (210, 128)},
}
_ROTULOS = {1: [(130, 50)], 2: [(105, 55), (315, 55)], 3: [(110, 38), (310, 38), (210, 254)]}


def venn(nombres, universo, regiones, contenido):
    """``regiones``: dicts con ``mascara`` y ``seleccionada``; ``contenido(region) -> str`` lo que se escribe dentro."""
    n = len(nombres)
    ancho, alto = 420, 262
    partes = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" width="{ancho}" height="{alto}">', "<defs>",
              f'<pattern id="rayado" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
              f'<rect width="6" height="6" fill="{TINTE}"/><line x1="0" y1="0" x2="0" y2="6" stroke="{ACENTO}" stroke-width="1.2" opacity="0.55"/></pattern>']
    for i, (cx, cy) in enumerate(_CENTROS[n]):
        partes.append(f'<clipPath id="dentro{i}"><circle cx="{cx}" cy="{cy}" r="{_RADIO[n]}"/></clipPath>')
        partes.append(f'<mask id="fuera{i}"><rect width="{ancho}" height="{alto}" fill="white"/>'
                      f'<circle cx="{cx}" cy="{cy}" r="{_RADIO[n]}" fill="black"/></mask>')
    partes.append("</defs>")
    partes.append(f'<rect x="4" y="4" width="{ancho - 8}" height="{alto - 8}" fill="white" stroke="{TINTA}" stroke-width="1"/>')
    for region in regiones:
        if not region.get("seleccionada"):
            continue
        mascara = region["mascara"]
        figura = f'<rect width="{ancho}" height="{alto}" fill="url(#rayado)"/>'
        for i in range(n):
            if mascara & (1 << i):
                figura = f'<g clip-path="url(#dentro{i})">{figura}</g>'
            else:
                figura = f'<g mask="url(#fuera{i})">{figura}</g>'
        partes.append(figura)
    for i, (cx, cy) in enumerate(_CENTROS[n]):
        partes.append(f'<circle cx="{cx}" cy="{cy}" r="{_RADIO[n]}" fill="none" stroke="{TINTA}" stroke-width="1.3"/>')
        x, y = _ROTULOS[n][i]
        partes.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-size="15" font-weight="600" fill="{TINTA}" {FUENTE}>{escape(str(nombres[i]))}</text>')
    partes.append(f'<text x="14" y="22" font-size="13" font-style="italic" fill="{TENUE}" {FUENTE}>{escape(str(universo or "U"))}</text>')
    for region in regiones:
        texto = contenido(region)
        if not texto:
            continue
        x, y = _ANCLAS[n].get(region["mascara"], (52, 40))
        # SVG junta los espacios seguidos: «"a  b"» se pintaría como «"a b"», que es otro elemento.
        espacios = ' xml:space="preserve"' if "  " in texto else ""
        partes.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-size="11" fill="{TINTA}" {FUENTE}{espacios}>{escape(texto)}</text>')
    partes.append("</svg>")
    return "\n".join(partes)


# ---- Recta real ----

def recta(filas):
    """``filas``: (rótulo, tramos guardados con x1/x2 en 0–100, extremos y cierres)."""
    ancho, fila_alto, izq, der = 560, 46, 70, 16
    alto = fila_alto * len(filas) + 12
    sx = lambda x: izq + float(x) / 100 * (ancho - izq - der)  # noqa: E731
    partes = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" width="{ancho}" height="{alto}">']
    for i, (rotulo, tramos, resaltar) in enumerate(filas):
        y = 22 + i * fila_alto
        color = ACENTO if resaltar else TINTA
        partes.append(f'<text x="{izq - 12}" y="{y + 4}" text-anchor="end" font-size="12" font-weight="{600 if resaltar else 400}" fill="{TINTA}" {FUENTE}>{escape(rotulo)}</text>')
        partes.append(f'<line x1="{izq}" y1="{y}" x2="{ancho - der}" y2="{y}" stroke="{TENUE}" stroke-width="0.8"/>')
        partes.append(f'<path d="M{ancho - der} {y} l-6 -3.5 v7 z" fill="{TENUE}"/>')
        for tramo in tramos:
            x1, x2 = sx(tramo["x1"]), sx(tramo["x2"])
            partes.append(f'<line x1="{x1:.2f}" y1="{y}" x2="{x2:.2f}" y2="{y}" stroke="{color}" stroke-width="3.2"/>')
            for x, valor, cerrado in ((x1, tramo.get("inferior"), tramo.get("cerrado_inferior")),
                                      (x2, tramo.get("superior"), tramo.get("cerrado_superior"))):
                if valor is None:
                    continue
                relleno = color if cerrado else "white"
                partes.append(f'<circle cx="{x:.2f}" cy="{y}" r="4" fill="{relleno}" stroke="{color}" stroke-width="1.4"/>')
                partes.append(f'<text x="{x:.2f}" y="{y + 17}" text-anchor="middle" font-size="10" fill="{TENUE}" {FUENTE}>{escape(str(valor).replace("-", "−"))}</text>')
    partes.append("</svg>")
    return "\n".join(partes)


# ---- Barras de frecuencias ----

def barras(filas, maximo, colores=None, alto_maximo=620):
    """Barras horizontales desde cero: ``filas`` son (rótulo, frecuencia, porcentaje) y ``maximo`` fija la escala.

    ``colores`` va en el orden de ``filas``; None deja el acento. Un color elegido lleva borde para que
    uno claro no desaparezca en el papel. Devuelve un SVG o varios si no cabrían en una página; todos
    comparten la escala."""
    ancho, caracteres = 560, 28
    colores = colores or [None] * len(filas)
    preparadas = [(textwrap.wrap(str(rotulo), caracteres) or [""], f, pct, color)
                  for (rotulo, f, pct), color in zip(filas, colores)]
    izq = min(190, 24 + 6.2 * max(len(linea) for lineas, *_ in preparadas for linea in lineas))
    disponible = ancho - izq - 104
    grupos, actual, suma = [], [], 0
    for lineas, f, pct, color in preparadas:
        alto = max(26, 14 * len(lineas) + 12)
        if actual and suma + alto > alto_maximo:
            grupos.append((actual, suma))
            actual, suma = [], 0
        actual.append((lineas, f, pct, color, suma, alto))
        suma += alto
    grupos.append((actual, suma))
    figuras, borde = [], f' stroke="{TINTA}" stroke-width="0.6" stroke-opacity="0.55"'
    for grupo, total in grupos:
        partes = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {total + 8}" width="{ancho}" height="{total + 8}">']
        for lineas, f, pct, color, y, alto in grupo:
            centro = y + 4 + alto / 2
            for i, linea in enumerate(lineas):
                partes.append(f'<text x="{izq - 8:.1f}" y="{centro + 4 + 14 * (i - (len(lineas) - 1) / 2):.1f}" text-anchor="end" font-size="12" fill="{TINTA}" {FUENTE}>{escape(linea)}</text>')
            largo = disponible * f / maximo
            partes.append(f'<rect x="{izq:.1f}" y="{centro - 8:.1f}" width="{largo:.2f}" height="16" fill="{color or ACENTO}"{borde if color else ""}/>')
            partes.append(f'<text x="{izq + largo + 7:.1f}" y="{centro + 4:.1f}" font-size="12" fill="{TINTA}" {FUENTE}>{f} ({escape(pct)} %)</text>')
        partes.append(f'<line x1="{izq:.1f}" y1="2" x2="{izq:.1f}" y2="{total + 6}" stroke="{TINTA}" stroke-width="0.9"/>')
        partes.append("</svg>")
        figuras.append("\n".join(partes))
    return figuras
