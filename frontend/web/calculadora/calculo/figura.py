"""Representación de las muestras archivadas para la hoja y el PDF."""

import math
import re


def _eje(valor, cifras):
    """Rótulo de eje con signo menos tipográfico (−), como el resto de la notación."""
    return f"{float(valor):.{cifras}g}".replace("-", "−")


def geometria(datos):
    a, b, inferior, superior = map(float, datos["ventana"])
    if not all(map(math.isfinite, (a, b, inferior, superior))) or not (a < b and inferior < superior):
        raise ValueError("Encuadre no válido.")

    def cx(x):
        return 42 + (float(x) - a) / (b - a) * 520

    def cy(y):
        return 253 - (float(y) - inferior) / (superior - inferior) * 234

    def n(valor):
        if not math.isfinite(valor):
            raise ValueError("Coordenada no finita.")
        # SVG recibe exclusivamente números acotados. El recorte establece el área de dibujo.
        return f"{max(-5000, min(5000, valor)):.3f}"

    def trazar(xs, ys):
        piezas = []
        comando = "M"
        for x, y in zip(xs, ys, strict=True):
            if y is None:
                comando = "M"
                continue
            piezas.append(f"{comando}{n(cx(x))},{n(cy(y))}")
            comando = "L"
        return " ".join(piezas)

    lineas = [trazar(t["x"], t["y"]) for t in datos["tramos"]]
    marcas = [(n(cx(m["x"])), n(cy(m["y"])), m["tipo"] == "abierto") for m in datos["marcas"]]
    polos = [n(cx(x)) for x in datos["polos"]]
    tangente = ""
    if datos["pendiente"] is not None:
        p, y, m = (datos[k] for k in ("punto", "imagen", "pendiente"))
        extremos = (y + m * (a - p), y + m * (b - p))
        if all(map(math.isfinite, extremos)):
            tangente = trazar((a, b), extremos)
    vertical = cx(0) if a <= 0 <= b else 42
    horizontal = cy(0) if inferior <= 0 <= superior else 253
    regiones = []
    for region in datos.get("regiones", ()):
        xs, ys = region["x"], region["y"]
        d = trazar([xs[0], *xs, xs[-1]], [0, *ys, 0]) + "Z"
        regiones.append((d, region["signo"] > 0))
    referencia = datos.get("referencia")
    guia = n(cy(referencia)) if referencia is not None else None
    return lineas, marcas, polos, tangente, n(vertical), n(horizontal), regiones, guia


def svg(datos, *, papel=False):
    lineas, marcas, polos, tangente, vertical, horizontal, regiones, guia = geometria(datos)
    estilo = ('style="--calculo-fondo:#fff;--calculo-curva:#145f58;--calculo-tinta:#252827;'
              '--calculo-rejilla:#dddddd;--calculo-guia:#835119" ' if papel else "")
    elementos = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 590 285" width="590" height="285" {estilo}'
        'class="calculo-svg" aria-hidden="true" focusable="false">',
        '<defs><clipPath id="calculo-recorte"><rect x="42" y="19" width="520" height="234"/></clipPath></defs>',
        '<rect x="42" y="19" width="520" height="234" fill="var(--calculo-fondo,white)"/>',
    ]
    for i in range(1, 6):
        x, y = 42 + i * 520 / 6, 19 + i * 234 / 6
        elementos.append(f'<path d="M{x},19V253 M42,{y}H562" stroke="var(--calculo-rejilla,#dddddd)"/>')
    elementos += [

        '<g font-size="12" font-family="Source Sans 3, sans-serif" fill="var(--calculo-tinta,#252827)">',
        '<text x="568" y="253">x</text><text x="46" y="14">f(x)</text>',
    ]
    for i, x in enumerate((42, 562)):
        elementos.append(f'<text x="{x}" y="272" text-anchor="middle" data-calculo-eje="{i}">{_eje(datos["ventana"][i], 5)}</text>')
    for i, y in ((2, 253), (3, 34)):
        elementos.append(f'<text x="36" y="{y}" text-anchor="end" data-calculo-eje="{i}">{_eje(datos["ventana"][i], 4)}</text>')
    elementos.append('</g><g clip-path="url(#calculo-recorte)" fill="none"><g data-calculo-capa="">')
    elementos.append(f'<path d="M{vertical},19V253 M42,{horizontal}H562" stroke="var(--calculo-tinta,#252827)"/>')
    if guia is not None:
        elementos.append(f'<path d="M42,{guia}H562" stroke="var(--calculo-guia,#835119)" stroke-dasharray="6 5"/>')
    elementos.append('<defs><pattern id="calculo-rayado" width="6" height="6" patternUnits="userSpaceOnUse">'
                      '<path d="M0,6L6,0" stroke="var(--calculo-guia,#835119)" stroke-width="1.3"/></pattern></defs>')
    for d, positiva in regiones:
        relleno = "var(--calculo-curva,#145f58)" if positiva else "url(#calculo-rayado)"
        opacidad = ".22" if positiva else ".65"
        elementos.append(f'<path d="{d}" fill="{relleno}" opacity="{opacidad}"/>')
    for x in polos:
        elementos.append(f'<path d="M{x},19V253" stroke="var(--calculo-tinta,#252827)" stroke-dasharray="3 4"/>')
    elementos.extend(f'<path d="{d}" stroke="var(--calculo-curva,#145f58)" stroke-width="2.6"/>' for d in lineas if d)
    if tangente:
        elementos.append(f'<path d="{tangente}" stroke="var(--calculo-guia,#835119)" stroke-width="2" stroke-dasharray="8 4"/>')
    for x, y, abierto in marcas:
        relleno = "var(--calculo-fondo,white)" if abierto else "var(--calculo-tinta,#252827)"
        elementos.append(f'<circle cx="{x}" cy="{y}" r="4.2" stroke="var(--calculo-tinta,#252827)" '
                         f'stroke-width="1.7" fill="{relleno}" data-marca="{"abierta" if abierto else "cerrada"}"/>')
    if not papel:
        elementos.append('<path data-secante stroke="var(--calculo-guia)" stroke-width="2"/>'
                         '<circle data-sonda r="5" fill="var(--calculo-guia)" visibility="hidden"/>')
    elementos.append("</g></g></svg>")
    salida = "".join(elementos)
    return re.sub(r"var\(--[a-z-]+,([^()]+)\)", r"\1", salida) if papel else salida
