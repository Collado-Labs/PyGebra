"""Presenta ejercicios de análisis desde sus pasos y muestras guardados."""

import math

from .. import matematica as m
from ..graficas_raices import Lienzo
from ..modelo import COMPLETO, RESPUESTAS, etiqueta, formula, grafica, nota, p, resultado, tabla

# El mismo aviso que la herramienta da al reabrir una resolución de ED del esquema 1 (registro._edo_v1, #184).
LECTURA_EDO_ANTERIOR = ("Se guardó con una revisión anterior, que podía interpretar evaluaciones de y o de sus "
                        "derivadas como productos. Se conserva sin recalcular; revisa la ecuación antes de usar el "
                        "resultado.")


def _coordenada(valor):
    return type(valor) in (int, float) and -1e12 < valor < 1e12 and math.isfinite(valor)


def _centrar(limites, amplitud):
    centro = sum(limites) / 2
    return centro - amplitud / 2, centro + amplitud / 2


def _plano(datos):
    xs, ys = datos["x"], datos["y"]
    if len(xs) != 2 or len(ys) != 2 or not all(map(_coordenada, (*xs, *ys))) or xs[0] >= xs[1] or ys[0] >= ys[1]:
        return None
    lienzo = Lienzo(xs, ys, alto=290)
    ancho = lienzo.ancho - lienzo.izq - lienzo.der
    alto = lienzo.alto - lienzo.arriba - lienzo.abajo
    unidad = max((xs[1] - xs[0]) / ancho, (ys[1] - ys[0]) / alto)
    # Una unidad ocupa lo mismo en ambos ejes para conservar las direcciones y pendientes.
    lienzo = Lienzo(_centrar(xs, ancho * unidad), _centrar(ys, alto * unidad), alto=lienzo.alto)
    lienzo.ejes("area")
    lienzo.partes.append('<g clip-path="url(#area)">')
    for serie in datos["series"]:
        anterior = None
        color = "#555555" if serie["tipo"] == "campo" else "#1d426b"
        for punto in serie["puntos"]:
            if punto is None or len(punto) != 2 or not all(map(_coordenada, punto)):
                anterior = None
                continue
            x, y = punto
            if serie["tipo"] == "puntos":
                lienzo.punto_curva(x, y)
            elif anterior:
                lienzo.linea(*anterior, x, y, color=color, ancho=1 if serie["tipo"] == "campo" else 2, guiones="")
            anterior = punto
    lienzo.partes.append('</g>')
    etiquetas = '<text x="546" y="285" text-anchor="end" font-size="12">x</text><text x="8" y="14" font-size="12">y</text>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {lienzo.ancho} {lienzo.alto}">'
            + "".join(lienzo.partes) + etiquetas + '</svg>')


def presentar(datos, documento, ctx):
    r = datos["resultado"]
    bloques = [p(r["enunciado"])]
    if ctx.nivel != RESPUESTAS:
        for paso in r["pasos"]:
            bloques.append(etiqueta(paso["titulo"]))
            if paso.get("detalle"):
                bloques.append(p(paso["detalle"]))
            if paso.get("formula"):
                bloques.append(formula(m.lineal(paso["formula"])))
    if ctx.nivel == COMPLETO and ctx.graficas and r.get("grafica"):
        datos_grafica = r["grafica"]
        if svg := _plano(datos_grafica):
            pie = datos_grafica["descripcion"] + " " + " · ".join(s["nombre"] for s in datos_grafica["series"])
            bloques.append(grafica(ctx.recurso(svg), pie))
    if ctx.nivel == COMPLETO and r.get("tabla"):
        modelo = r["tabla"]
        bloques.extend(tabla(modelo["encabezado"], [[m.numero(c) for c in fila] for fila in modelo["filas"]]))
    if r.get("respuestas"):
        respuesta = [p(f"{fila['rotulo']} · ", m.lineal(fila["valor"])) for fila in r["respuestas"]]
    else:
        respuesta = [formula(m.lineal(r["respuesta"]))] if r.get("formula_resultado", True) else [p(r["respuesta"])]
    historica = None
    if datos.get("lectura_edo_anterior"):
        historica = nota("historico", LECTURA_EDO_ANTERIOR)
        ctx.avisar("una resolución de ecuaciones diferenciales es de una revisión anterior y se conserva sin recalcular")
    muestreo = nota("historico", datos["muestreo_anterior"]) if datos.get("muestreo_anterior") else None
    # Solo acompaña a los niveles que imprimen el procedimiento del que habla.
    notacion = None
    if ctx.nivel != RESPUESTAS and datos.get("procedimiento_anterior"):
        notacion = nota("historico", datos["procedimiento_anterior"])
    bloques.append(resultado(*respuesta, *(p(aviso) for aviso in r["restricciones"]), historica, muestreo, notacion,
                             estado=r["estado"], rotulo=r["titulo"]))
    return bloques
