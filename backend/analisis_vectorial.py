"""Cálculo diferencial e integral exacto para polinomios en espacios reales."""

from fractions import Fraction
from math import isqrt

from .polinomios import Polinomio, leer_polinomio
from .vectores import convertir_vector_a_fracciones, multiplicar_escalar, validar_misma_dimension

COORDENADAS = ("x", "y", "z")


def _numero(n):
    return str(n).replace("-", "−")


def _tupla(valores):
    return "(" + ", ".join(map(_numero, valores)) + ")"


def _agrupado(n):
    """Como factor o término de un cociente: con paréntesis si lleva signo o su propia barra."""
    texto = _numero(n)
    return f"({texto})" if n < 0 or n.denominator != 1 else texto


def _paso(titulo, formula, detalle=""):
    return {"titulo": titulo, "formula": formula, "detalle": detalle}


def _resultado(titulo, respuestas, pasos, restricciones, visual=None):
    return {"titulo": titulo, "respuestas": respuestas, "pasos": pasos, "restricciones": restricciones,
            "estado": "exacto", "visual": visual}


def _evaluar(funciones, punto):
    return tuple(f.evaluar(**dict(zip(f.variables, punto))) for f in funciones)


def _producto(a, b):
    return sum(x * y for x, y in zip(a, b))


def _raiz(radicando):
    q = Fraction(radicando)
    a, b = isqrt(q.numerator), isqrt(q.denominator)
    return Fraction(a, b) if a * a == q.numerator and b * b == q.denominator else None


def _normalizado(valores, radicando):
    raiz = _raiz(radicando)
    return tuple(n / raiz for n in valores) if raiz is not None else tuple(
        f"{_agrupado(n)}/√({radicando})" if n else 0 for n in valores)


def _radical(radicando):
    raiz = _raiz(radicando)
    return f"√({radicando})" if raiz is None else _numero(raiz)


def _extremos(intervalo):
    return tuple(map(Fraction, intervalo))


def _jacobiano(funciones, variables):
    return tuple(tuple(f.derivar(v) for v in variables) for f in funciones)


def _parciales(jacobiano, variables, funciones):
    return [_paso(f"Deriva {nombre}", "; ".join(f"∂{nombre}/∂{v} = {p}" for v, p in zip(variables, fila)))
            for nombre, fila in zip(funciones, jacobiano)]


def _punto(datos, dimension, nombre="punto"):
    valores = tuple(map(Fraction, datos.get(nombre, ())))
    if valores and len(valores) != dimension:
        raise ValueError(f"El campo {nombre} necesita {dimension} coordenadas.")
    return valores


def campos(datos):
    """Divergencia, rotacional y potencial de un campo polinómico en R² o R³."""
    dimension = 3 if datos.get("r") else 2
    variables = COORDENADAS[:dimension]
    funciones = tuple(leer_polinomio(datos[c], variables) for c in "pqr"[:dimension])
    punto = _punto(datos, dimension)
    jac = _jacobiano(funciones, variables)
    cero = Polinomio.constante(variables)
    divergencia = sum((jac[i][i] for i in range(dimension)), cero)
    rot = (jac[1][0] - jac[0][1],)
    if dimension == 3:
        rot = (jac[2][1] - jac[1][2], jac[0][2] - jac[2][0], *rot)
    rotulo = "Rotacional" if dimension == 3 else "Rotacional (componente z)"
    valor_rot = _tupla(rot) if dimension == 3 else str(rot[0])
    respuestas = {"Divergencia": str(divergencia), rotulo: valor_rot}
    pasos = _parciales(jac, variables, "PQR")
    pasos += [_paso("Suma las parciales de la diagonal", f"∇ · F = {' + '.join(f'({jac[i][i]})' for i in range(dimension))} = {divergencia}"),
              _paso("Resta las parciales cruzadas", f"∇ × F = {valor_rot}",
                    "En el plano se usa ∂Q/∂x − ∂P/∂y." if dimension == 2 else
                    "Las componentes siguen el orden (∂R/∂y − ∂Q/∂z, ∂P/∂z − ∂R/∂x, ∂Q/∂x − ∂P/∂y).")]
    espacio = "ℝ³" if dimension == 3 else "ℝ²"
    if any(rot):
        restricciones = [f"El campo no es conservativo en {espacio}: el rotacional no es idénticamente cero."]
    else:
        restricciones = [f"El campo es conservativo en {espacio}: es de clase C¹ y el dominio es simplemente conexo."]
        potencial = cero
        for variable, componente in zip(variables, funciones):
            faltante = componente - potencial.derivar(variable)
            if faltante:
                correccion = faltante.integrar(variable)
                pasos.append(_paso(f"Integra lo que falta respecto de {variable}", f"∫ ({faltante}) d{variable} = {correccion}"))
                potencial += correccion
        respuestas["Potencial"] = f"{potencial} + C" if potencial else "C"
        residuo = [potencial.derivar(v) - f for v, f in zip(variables, funciones)]
        pasos.append(_paso("Comprueba el potencial", f"∇Φ − F = {_tupla(residuo)}"))
    if punto:
        respuestas["Campo en el punto"] = _tupla(_evaluar(funciones, punto))
        respuestas["Divergencia en el punto"] = _numero(_evaluar((divergencia,), punto)[0])
        evaluado = _evaluar(rot, punto)
        respuestas["Rotacional en el punto"] = _tupla(evaluado) if dimension == 3 else _numero(evaluado[0])
    return _resultado("Divergencia y rotacional", respuestas, pasos, restricciones,
                      {"tipo": "campo", "funciones": funciones, "punto": punto or (0,) * dimension})


def curvas(datos):
    """Velocidad, aceleración, rapidez, tangente, desplazamiento e integral de R(t)."""
    funciones = tuple(leer_polinomio(datos[c], ("t",)) for c in ("pqr" if datos.get("r") else "pq"))
    parametro = Fraction(datos["parametro"])
    a, b = _extremos(datos["intervalo"])
    if a >= b:
        raise ValueError("La trayectoria requiere un inicio menor que el final.")
    primera = tuple(f.derivar("t") for f in funciones)
    segunda = tuple(f.derivar("t") for f in primera)
    posicion, velocidad, aceleracion = (_evaluar(fs, (parametro,)) for fs in (funciones, primera, segunda))
    norma2 = _producto(velocidad, velocidad)
    respuestas = {"Posición": _tupla(posicion), "Velocidad": _tupla(velocidad), "Aceleración": _tupla(aceleracion),
                  "Rapidez": _radical(norma2)}
    respuestas["Tangente unitaria"] = (_tupla(_normalizado(velocidad, norma2)) if norma2 else
                                      "Indeterminada por la fórmula R′/‖R′‖")
    desplazamiento = tuple(v - u for u, v in zip(_evaluar(funciones, (a,)), _evaluar(funciones, (b,))))
    primitivas = tuple(f.integrar("t") for f in funciones)
    integral = tuple(v - u for u, v in zip(_evaluar(primitivas, (a,)), _evaluar(primitivas, (b,))))
    respuestas |= {"Desplazamiento": _tupla(desplazamiento), "Integral vectorial": _tupla(integral)}
    parametros = ("t",)
    rapidez2 = sum((f * f for f in primera), Polinomio.constante(parametros))
    constante = rapidez2.constante_si_existe
    cota = f"[{_numero(a)}, {_numero(b)}]"
    if constante is None:
        longitud = f"∫{cota} √({rapidez2}) dt"
    elif (raiz := _raiz(constante)) is not None:
        longitud = _numero((b - a) * raiz)
    else:
        longitud = f"{b - a} √({constante})"
    respuestas["Longitud de arco"] = longitud
    pasos = [_paso("Deriva cada componente", f"R′(t) = {_tupla(primera)}"),
             _paso("Deriva de nuevo para hallar la aceleración", f"R″(t) = {_tupla(segunda)}"),
             _paso("Normaliza la velocidad si su norma es positiva", f"‖R′({_numero(parametro)})‖ = {_radical(norma2)}"),
             _paso("Integra cada componente", f"Primitiva = {_tupla(primitivas)}"),
             _paso("Mide la longitud con la norma de la velocidad", f"L = {longitud}",
                   "La raíz queda bajo una integral definida cuando la rapidez no es constante.")]
    restricciones = ["Las funciones polinómicas son derivables para todo t real."]
    if not a <= parametro <= b:
        restricciones.append("El parámetro evaluado queda fuera del tramo dibujado.")
    return _resultado("Trayectoria y movimiento", respuestas, pasos, restricciones,
                      {"tipo": "curva", "funciones": funciones, "intervalo": (a, b), "parametro": parametro,
                       "posicion": posicion, "tangente": velocidad})


def diferencial(datos):
    """Gradiente, derivada direccional, linealización y criterio del Hessiano."""
    punto = tuple(map(Fraction, datos["punto"]))
    dimension = len(punto)
    if dimension not in (2, 3):
        raise ValueError("El punto debe tener dos o tres coordenadas.")
    variables = COORDENADAS[:dimension]
    f = leer_polinomio(datos["expresion"], variables)
    gradiente = tuple(f.derivar(v) for v in variables)
    valor_gradiente = _evaluar(gradiente, punto)
    f0 = _evaluar((f,), punto)[0]
    respuestas = {"Gradiente": _tupla(gradiente), "Gradiente en el punto": _tupla(valor_gradiente), "Valor en el punto": _numero(f0)}
    pasos = [_paso("Deriva manteniendo fijas las otras variables", f"∇f = {_tupla(gradiente)}"),
             _paso("Sustituye las coordenadas del punto", f"∇f{_tupla(punto)} = {_tupla(valor_gradiente)}")]
    direccion = _punto(datos, dimension, "direccion")
    if direccion:
        norma2 = _producto(direccion, direccion)
        if not norma2:
            raise ValueError("El vector nulo no determina una dirección.")
        u = _normalizado(direccion, norma2)
        direccional = _normalizado((_producto(valor_gradiente, direccion),), norma2)[0]
        respuestas["Derivada direccional"] = _numero(direccional)
        pasos.append(_paso("Normaliza la dirección y toma el producto punto", f"u = {_tupla(u)}; Dᵤf = {_numero(direccional)}"))
    aproximacion = Polinomio.constante(variables, f0)
    for v, p, g in zip(variables, punto, valor_gradiente):
        aproximacion += (Polinomio.variable(variables, v) - Polinomio.constante(variables, p)).escalar(g)
    nombre = "Plano tangente" if dimension == 2 else "Linealización"
    respuestas[nombre] = f"{'z' if dimension == 2 else 'L(x,y,z)'} = {aproximacion}"
    pasos.append(_paso("Construye la linealización", f"L = f(P) + ∇f(P) · (X − P) = {aproximacion}"))
    if dimension == 2 and not any(valor_gradiente):
        (xx, xy), (_, yy) = (_evaluar(fila, punto) for fila in _jacobiano(gradiente, variables))
        discriminante = xx * yy - xy * xy
        if discriminante < 0:
            tipo = "Punto de silla"
        elif discriminante > 0:
            tipo = "Mínimo local estricto" if xx > 0 else "Máximo local estricto"
        else:
            tipo = "El criterio de segundo orden es inconcluso"
        respuestas["Clasificación"] = tipo
        pasos.append(_paso("Aplica el criterio de segundo orden en el punto crítico",
                           f"fₓₓ = {_numero(xx)}; fₓᵧ = {_numero(xy)}; fᵧᵧ = {_numero(yy)}; det(H) = {_numero(discriminante)}"))
    return _resultado("Gradiente y linealización", respuestas, pasos, ["El dominio de la función polinómica es todo el espacio real indicado."])


def _integrar_definida(polinomio, variable, a, b):
    primitiva = polinomio.integrar(variable)
    extremos = tuple(primitiva.sustituir(**{variable: Polinomio.constante(polinomio.variables, x)}) for x in (a, b))
    return primitiva, extremos[1] - extremos[0]


def integracion(datos):
    """Integral doble o triple iterada sobre intervalos cartesianos constantes."""
    dimension = 3 if datos.get("limite_z") else 2
    variables = COORDENADAS[:dimension]
    integrando = leer_polinomio(datos["expresion"], variables)
    medida = Fraction(1)
    pasos = []
    for v in reversed(variables):
        a, b = _extremos(datos[f"limite_{v}"])
        if a > b:
            raise ValueError(f"El límite inferior de {v} debe ser menor o igual al superior.")
        medida *= b - a
        primitiva, integrando = _integrar_definida(integrando, v, a, b)
        pasos.append(_paso(f"Integra respecto de {v} y evalúa los límites",
                           f"[{primitiva}][{_numero(a)}, {_numero(b)}] = {integrando}"))
    rotulo = "Integral doble" if dimension == 2 else "Integral triple"
    return _resultado(rotulo, {rotulo: str(integrando), "Medida de la región": _numero(medida)}, pasos,
                      ["El integrando es continuo en toda la región cartesiana. Se usan cotas constantes."])


def trabajo(datos):
    """Integral de línea de F·dR en la orientación de los límites indicados."""
    if bool(datos.get("r")) != bool(datos.get("w")):
        raise ValueError("El campo y la trayectoria deben tener la misma dimensión.")
    dimension = 3 if datos.get("r") else 2
    espaciales = COORDENADAS[:dimension]
    variables = (*espaciales, "t")
    campo = tuple(leer_polinomio(datos[n], variables) for n in "pqr"[:dimension])
    trayectoria = tuple(leer_polinomio(datos[n], variables) for n in "uvw"[:dimension])
    if any(f.depende_de("t") for f in campo) or any(f.depende_de(v) for f in trayectoria for v in espaciales):
        raise ValueError("Escribe el campo con coordenadas espaciales y la trayectoria solo con t.")
    compuesto = tuple(f.sustituir(**dict(zip(espaciales, trayectoria))) for f in campo)
    velocidad = tuple(f.derivar("t") for f in trayectoria)
    integrando = sum((p * q for p, q in zip(compuesto, velocidad)), Polinomio.constante(variables))
    a, b = _extremos(datos["intervalo"])
    primitiva, valor = _integrar_definida(integrando, "t", a, b)
    pasos = [_paso("Evalúa el campo a lo largo de la trayectoria", f"F(R(t)) = {_tupla(compuesto)}"),
             _paso("Deriva la trayectoria y calcula el producto punto", f"R′(t) = {_tupla(velocidad)}; F(R(t)) · R′(t) = {integrando}"),
             _paso("Integra en el orden dado", f"[{primitiva}][{_numero(a)}, {_numero(b)}] = {valor}")]
    return _resultado("Integral de línea de un campo", {"Trabajo o circulación": str(valor)}, pasos,
                      ["El campo y la trayectoria son polinómicos. Intercambiar las cotas invierte la orientación y el signo."],
                      {"tipo": "curva", "funciones": trayectoria, "intervalo": (a, b)})


def geometria(datos):
    """Productos, proyección y áreas de dos vectores racionales de dimensión dos o tres."""
    a, b = (convertir_vector_a_fracciones(datos[n]) for n in ("u", "v"))
    valida, mensaje = validar_misma_dimension((a, b), ("A", "B"))
    if not valida:
        raise ValueError(mensaje)
    if len(a) not in (2, 3):
        raise ValueError("Usa vectores de dos o tres componentes.")
    aa, ab, bb = _producto(a, a), _producto(a, b), _producto(b, b)
    respuestas = {"Producto punto": _numero(ab), "Norma de A": _radical(aa), "Norma de B": _radical(bb)}
    pasos = [_paso("Multiplica componentes correspondientes y suma", f"A · B = {_numero(ab)}"),
             _paso("Calcula la norma de cada vector", f"‖A‖² = {_numero(aa)}; ‖B‖² = {_numero(bb)}")]
    if bb:
        proyeccion = multiplicar_escalar(ab / bb, b)
        componente = _normalizado((ab,), bb)[0]
        respuestas |= {"Proyección de A sobre B": _tupla(proyeccion), "Componente escalar sobre B": _numero(componente)}
        pasos.append(_paso("Escala el vector de referencia",
                           f"proyᵦ(A) = ((A · B)/(B · B)) B = ({_agrupado(ab)}/{_agrupado(bb)}) B = "
                           f"{_agrupado(ab / bb)} B = {_tupla(proyeccion)}",
                           "El cociente divide A · B entre B · B = ‖B‖² y multiplica a B."))
    else:
        respuestas["Proyección de A sobre B"] = "Indeterminada para B nulo"
    if len(a) == 3:
        cruz = tuple(a[i] * b[j] - a[j] * b[i] for i, j in ((1, 2), (2, 0), (0, 1)))
        cuadrado = _producto(cruz, cruz)
        respuestas["Producto cruz"] = _tupla(cruz)
        respuestas["Área del paralelogramo"] = _radical(cuadrado)
        respuestas["Área del triángulo"] = _radical(cuadrado * Fraction(1, 4))
        pasos.append(_paso("Resta los productos cruzados de cada componente", f"A × B = {_tupla(cruz)}",
                           "La norma del producto cruz es el área del paralelogramo y la mitad es el área del triángulo."))
    elif aa and bb:
        determinante = a[0] * b[1] - a[1] * b[0]
        respuestas["Determinante orientado"] = _numero(determinante)
        respuestas["Área del paralelogramo"] = _numero(abs(determinante))
        pasos.append(_paso("Calcula el área por determinante", f"Aₓ Bᵧ − Aᵧ Bₓ = {_numero(determinante)}"))
    return _resultado("Productos y proyección", respuestas, pasos, [])


def _integrar_region(polinomio, limites):
    for v, (a, b) in reversed(tuple(limites.items())):
        _, polinomio = _integrar_definida(polinomio, v, a, b)
    return polinomio.constante_si_existe


def teoremas(datos):
    """Compara Green (circulación) en un rectángulo o Gauss (flujo) en una caja."""
    dimension = 3 if datos.get("r") else 2
    if bool(datos.get("limite_z")) != (dimension == 3):
        raise ValueError("Incluye la tercera componente y sus cotas juntas para aplicar Gauss en una caja.")
    variables = COORDENADAS[:dimension]
    campo = tuple(leer_polinomio(datos[n], variables) for n in "pqr"[:dimension])
    limites = {v: _extremos(datos[f"limite_{v}"]) for v in variables}
    if any(a >= b for a, b in limites.values()):
        raise ValueError("El rectángulo o la caja requiere cotas estrictamente crecientes en cada eje.")
    if dimension == 2:
        operador = campo[1].derivar("x") - campo[0].derivar("y")
        formula = f"∂Q/∂x − ∂P/∂y = {operador}"
        titulo, rotulo = "Teorema de Green", "Circulación por el borde"
        orientacion = "Recorre el rectángulo en sentido antihorario."
        izquierda, derecha = limites["x"]
        abajo, arriba = limites["y"]
        lados = [(0, "y", abajo, 1), (1, "x", derecha, 1), (0, "y", arriba, -1), (1, "x", izquierda, -1)]
    else:
        operador = sum((f.derivar(v) for f, v in zip(campo, variables)), Polinomio.constante(variables))
        formula = f"∇ · F = {operador}"
        titulo, rotulo = "Teorema de Gauss", "Flujo exterior por la frontera"
        orientacion = "La normal exterior apunta en dirección negativa sobre la cara inferior y positiva sobre la superior de cada eje."
        lados = [(i, v, c, signo) for i, v in enumerate(variables) for signo, c in zip((-1, 1), limites[v])]
    interior = _integrar_region(operador, limites)
    pasos = [_paso("Integra el operador sobre la región", f"{formula}; integral interior = {_numero(interior)}")]
    frontera = Fraction(0)
    for indice, fijo, constante, signo in lados:
        componente = campo[indice].sustituir(**{fijo: Polinomio.constante(variables, constante)}).escalar(signo)
        libres = {v: cotas for v, cotas in limites.items() if v != fijo}
        parcial = _integrar_region(componente, libres)
        frontera += parcial
        pasos.append(_paso(f"Integra sobre {fijo} = {_numero(constante)}", f"Integrando orientado = {componente}; aporte = {_numero(parcial)}"))
    respuestas = {"Integral interior": _numero(interior), rotulo: _numero(frontera), "Diferencia": _numero(frontera - interior)}
    return _resultado(titulo, respuestas, pasos, [orientacion, "Las componentes son de clase C¹ en toda la región y su frontera."])
