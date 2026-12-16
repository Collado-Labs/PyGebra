"""Compone los datos de Cálculo guardados, sin importar el motor simbólico."""

from ...calculo.figura import svg
from ..modelo import COMPLETO, RESPUESTAS, etiqueta, grafica, p, resultado


def _conclusion(r, simbolo=None):
    exacto = (r.get("valor") or {}).get("exacto")
    if exacto is None:
        return p(simbolo, " · " if simbolo else None, r["titulo"], " · ", r.get("razon"))
    nombre = simbolo or r.get("simbolo")
    return p(nombre or r["titulo"], " = " if nombre else " · ", exacto, " + C" if r.get("constante") else None)


def presentar(datos, doc, ctx):
    r = datos["resultado"]
    entrada = {campo: valores[0] for campo, valores in doc["entrada"].items() if valores}
    bloques = [p(f"f(x) = {entrada['funcion']}")]
    if entrada.get("punto"):
        bloques.append(p("Punto solicitado · ", entrada["punto"]))
    if r.get("lado"):
        lado = {"ambos": "Ambos lados", "izquierda": "Por la izquierda", "derecha": "Por la derecha"}
        bloques.append(p("Acercamiento · ", lado[r["lado"]]))
    if entrada.get("inferior") and entrada.get("superior"):
        bloques.append(p("Extremos · ", entrada["inferior"], " → ", entrada["superior"]))
    evaluacion = r.get("evaluacion")
    respuesta = []
    if evaluacion:
        respuesta.append(_conclusion(evaluacion, f"f′({evaluacion['punto']['exacto']})"))
    if r.get("valor") or not evaluacion:
        respuesta.append(_conclusion(r))
    if r.get("constante"):
        respuesta.append(p("C es independiente en cada componente del dominio."))
    if r.get("orientacion"):
        respuesta.append(p("Orientación · ", r["orientacion"]))
    if r.get("area"):
        respuesta.append(p("Área geométrica · ", r["area"]["exacto"]))
    if r.get("dominio"):
        respuesta.append(p("Dominio de f · ", r["dominio"]))
    if r.get("validez"):
        respuesta.append(p("Validez demostrada de f′ · ", r["validez"]))
    if evaluacion:
        for lado in evaluacion.get("laterales", ()):
            respuesta.append(p("Pendiente · ", lado["lado"], " · ",
                               (lado["valor"] or {}).get("exacto") or lado["titulo"]))
    if r.get("tangente"):
        respuesta.append(p("Tangente · y = ", r["tangente"]["exacto"]))
    if r.get("laterales"):
        for lado in r["laterales"]:
            respuesta.append(p(lado["lado"], " · ", (lado["valor"] or {}).get("exacto") or lado["titulo"]))
        if r.get("imagen"):
            respuesta.append(p("Valor de f en el punto · ", r["imagen"]["exacto"]))
        elif r.get("estado_imagen") == "no_definida":
            respuesta.append(p("La función no está definida en el punto."))
    bloques.append(resultado(*respuesta, estado="sin_certificar" if r["estado"] in (
        "fuera_de_alcance", "no_determinado") else "exacto"))
    if ctx.nivel != RESPUESTAS and r.get("pasos"):
        bloques.append(etiqueta("Procedimiento"))
        bloques.extend(p(paso["regla"], " · ", paso["razon"]) for paso in r["pasos"])
    if ctx.nivel == COMPLETO and ctx.graficas and r.get("grafica"):
        archivo = ctx.recurso(svg(r["grafica"], papel=True))
        pie = "Curva muestreada en el encuadre guardado."
        if r["grafica"].get("regiones"):
            pie += " Relleno liso: f positiva. Relleno rayado: f negativa."
        if r["grafica"].get("sondeo_infinito") and r["grafica"].get("referencia") is not None:
            pie += " Trazo horizontal: límite demostrado."
        if r.get("tangente"):
            pie += " Trazo discontinuo: tangente."
        if any(m["tipo"] == "abierto" for m in r["grafica"]["marcas"]):
            pie += " Círculo abierto: punto excluido."
        bloques.append(grafica(archivo, pie))
    return bloques
