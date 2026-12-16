"""Resultados de Cálculo independientes de Django, para mostrar y archivar."""

import sympy as sp

from . import derivadas, integrales, limites
from .grafica import dibujar, hacia_infinito
from .simbolico import FueraDeAlcance, VACIO, X, adaptar_funcion, leer, numero, punto, reducir, texto

ESTADOS = {
    "exacto": "Resultado exacto",
    "infinito_positivo": "Infinito positivo",
    "infinito_negativo": "Infinito negativo",
    "inexistente": "Inexistencia demostrada",
    "sin_acercamiento": "Sin acercamiento desde el lado solicitado",
    "no_definida": "Función no definida en el punto",
    "no_derivable": "Sin derivada bilateral finita",
    "fuera_de_alcance": "Método fuera de alcance",
    "no_determinado": "Resultado no determinado",
    "presupuesto": "Presupuesto computacional agotado",
}


def presentar(c):
    return {"estado": c.estado, "titulo": ESTADOS[c.estado],
            "valor": numero(c.valor) if c.valor is not None else None,
            "regla": c.regla, "razon": c.razon}


def _pasos(pasos):
    return [{"regla": regla, "razon": razon} for regla, razon in pasos]


def resolver(modo, datos):
    try:
        f = adaptar_funcion(leer(datos["funcion"]))
        destino = datos.get("punto")
        a = ({"+∞": sp.oo, "−∞": -sp.oo}.get(destino) if modo == "limite" else None)
        if a is None and destino:
            a = punto(destino)
        if modo == "primitiva":
            return _integral(f)
        if modo == "definida":
            extremos = [datos[k] for k in ("inferior", "superior")]
            if any(e in ("+∞", "−∞") for e in extremos):
                raise FueraDeAlcance("Un extremo infinito requiere una integral impropia.")
            return _integral(f, *(punto(e) for e in extremos))
        if modo == "derivada":
            return _derivada(f, a)
        if modo == "limite":
            return _limite(f, a, datos["lado"])
        raise ValueError("Operación desconocida.")
    except FueraDeAlcance as error:
        return presentar(limites.Conclusion("fuera_de_alcance", razon=str(error)))


def _integral(f, a=None, b=None):
    base = {"dominio": f.dominio.descripcion()}
    if a is None:
        F, pasos = integrales.primitiva(f)
        base.update(simbolo="F(x)", constante=True, grafica=dibujar(f))
        pasos.append(("Constante de integración",
                      "C es arbitraria e independiente en cada componente del dominio."))
        return presentar(limites.valor(F)) | base | {"pasos": _pasos(pasos)}

    lo, hi = integrales.continuidad(f, a, b)
    F, pasos = integrales.primitiva(f) if a != b else (None, [])
    base.update(simbolo="Integral firmada", extremos=[numero(a), numero(b)],
                orientacion="De mayor a menor" if a > b else "De menor a mayor" if a < b else "Extremos iguales")
    pasos.insert(0, ("Continuidad", f"f es continua en [{texto(lo)}, {texto(hi)}] dentro del dominio original."))
    if F is None:
        valor = area = sp.S.Zero
        regiones = []
        pasos.append(("Intervalo degenerado", "La función está definida en el extremo. La integral vale cero."))
    else:
        Fa, Fb = F.subs(X, a), F.subs(X, b)
        if not all(v.is_real and v.is_finite for v in (Fa, Fb)):
            raise FueraDeAlcance("La primitiva admitida no se pudo evaluar en ambos extremos.")
        valor = reducir(Fb - Fa)
        pasos.append(("Teorema fundamental",
                      f"F(b) − F(a) = ({texto(Fb)}) − ({texto(Fa)}) = {texto(valor)}."))
        regiones, area = integrales.regiones(f, F, lo, hi)
        if area is not None:
            pasos.append(("Área geométrica", "Suma la magnitud de las contribuciones de signo constante. "
                          "Al invertir los extremos, las regiones y sus áreas geométricas se conservan."))
    margen = (hi - lo) / 4 if hi > lo else sp.S.One
    grafica = dibujar(f, ventana=(lo - margen, hi + margen))
    if grafica is not None:
        grafica["regiones"] = integrales.sombreado(grafica, regiones, f)
    base.update(grafica=grafica, area=numero(area) if area is not None else None)
    return presentar(limites.valor(valor)) | base | {"pasos": _pasos(pasos)}


def _derivada(f, punto):
    formula, dominio, pasos = derivadas.derivar(f)
    base = {"dominio": f.dominio.descripcion(), "validez": dominio.descripcion(), "simbolo": "f′(x)"}
    valor = None
    imagen = None
    laterales = ()
    if formula is not None:
        resultado = limites.valor(formula)
    elif f.dominio.conjunto == VACIO:
        if f.bases_variables:
            resultado = limites.Conclusion("fuera_de_alcance",
                                           razon="No hay una rama certificada con base estrictamente positiva.")
        else:
            resultado = limites.Conclusion("no_definida", razon="El dominio original está vacío.")
    elif f.dominio.conjunto.interior == VACIO:
        resultado = limites.Conclusion("no_derivable", razon="El dominio original carece de intervalos abiertos.")
    else:
        resultado = limites.Conclusion("no_determinado", razon="Las reglas no cubren un intervalo del dominio.")
    if punto is not None and f.dominio.conjunto != VACIO:
        valor, imagen, laterales = derivadas.evaluar(f, formula, dominio, punto)
        pasos.append((valor.regla, valor.razon))
        pasos.extend((f"Cociente por la {lado} · {l.regla}", l.razon)
                     for lado, l in zip(("izquierda", "derecha"), laterales))
        base["evaluacion"] = presentar(valor) | {"punto": numero(punto)}
        if laterales:
            base["evaluacion"]["laterales"] = [{"lado": s} | presentar(l)
                for s, l in zip(("Izquierda", "Derecha"), laterales)]
        if valor.estado == "exacto":
            tangente = sp.expand(imagen + valor.valor * (X - punto))
            base["tangente"] = numero(tangente)
            pasos.append(("Recta tangente", f"y = {texto(imagen)} + ({texto(valor.valor)})·(x − ({texto(punto)}))."))
            if dominio.contiene(punto) is not True:
                base["validez"] += f" ∪ {{{texto(punto)}}} por cociente incremental"
    pendiente = valor.valor if valor and valor.estado == "exacto" else None
    base["grafica"] = dibujar(f, punto, imagen, pendiente)
    return presentar(resultado) | base | {"pasos": _pasos(pasos)}


def _limite(f, punto, lado):
    if punto.is_infinite:
        c = limites.infinito(f, punto)
        return presentar(c) | {"dominio": f.dominio.descripcion(), "destino": numero(punto),
                               "simbolo": "Límite", "grafica": hacia_infinito(f, punto, c.valor) if c.valor is not None else None,
                               "pasos": _pasos([(c.regla, c.razon)])}
    izquierda, derecha = (limites.lateral(f.expresion, f.dominio, punto, s) for s in (-1, 1))
    c = {"izquierda": izquierda, "derecha": derecha, "ambos": limites.combinar(izquierda, derecha)}[lado]
    definido = f.dominio.contiene(punto)
    imagen = f.expresion.subs(X, punto) if definido else None
    pasos = [(f"Por la izquierda · {izquierda.regla}", izquierda.razon),
             (f"Por la derecha · {derecha.regla}", derecha.razon)]
    if lado == "ambos":
        pasos.append((c.regla, c.razon))
    return presentar(c) | {"dominio": f.dominio.descripcion(), "destino": numero(punto),
                           "simbolo": "Límite", "lado": lado,
                           "imagen": numero(imagen) if imagen is not None else None,
                           "estado_imagen": "exacto" if definido else "no_definida" if definido is False else "no_determinado",
                           "laterales": [{"lado": s.capitalize()} | presentar(l)
                                         for s, l in (("izquierda", izquierda), ("derecha", derecha))],
                           "pasos": _pasos(pasos), "grafica": dibujar(f, punto, imagen)}
