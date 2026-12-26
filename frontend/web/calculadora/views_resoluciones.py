"""Cuaderno de resoluciones: proyectos, ejercicios y resoluciones; buscar, ordenar y elegir qué exportar.

Solo lee metadatos y el resumen de cada documento; abrir una resolución es ir a su herramienta
con ?resolucion=<id> (el middleware la repone sin recalcular). Todo funciona con formularios;
resoluciones.js los envía sin recargar la página y conserva el desplazamiento, el foco, lo
desplegado y la selección; añade arrastrar para ordenar y la vista previa de los rangos.

Las acciones llegan por POST a cualquiera de las dos páginas y vuelven (PRG) a ``volver`` si es
una ruta local, o a la página que corresponda, con un mensaje breve en ``?hecho=``. Una
resolución puede estar en varios ejercicios: cada lugar es una *referencia* con su orden y su
inclusión en el documento; desvincular quita un lugar, eliminar quita la resolución de todos.

Una página puede llevar abierta más que lo que muestra. Por eso cada resolución, lugar, ejercicio, proyecto y
sección viaja con su identidad, no solo con su número, y cada POST es una transacción que primero comprueba todo
lo que nombra: si algo ya no es lo que era, no cambia nada y la página lo dice (docs/resoluciones.md).
"""

from collections import OrderedDict
from datetime import date, datetime, timedelta
from functools import partial
from urllib.parse import urlencode

from django.http import Http404, HttpResponseRedirect, JsonResponse, QueryDict
from django.template.response import TemplateResponse
from django.urls import Resolver404, resolve, reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods

from . import catalogo
from .resoluciones import organizacion
from .resoluciones.almacen import (
    MAX_NOMBRE, AlmacenExplicado, AlmacenNoDisponible, Conflicto, OtraApertura, SinIdentidad, almacen)
from .resoluciones.servicio import NO_DISPONIBLE, url_reabrir
from .templatetags.componentes import notacion_texto


FILTROS = ("q", "herramienta", "desde", "hasta")
VISTAS = (("todos", "Todos"), ("sin", "Sin resolución"), ("con", "Con resolución"))
MAX_ENUNCIADO = 2000
# Herramientas desde las que empezar cuando el cuaderno está en blanco: una por área.
SUGERIDAS = ("determinantes", "matriz-inversa", "metodos-cerrados", "relaciones-conjuntos")
# Acciones por lote sobre ejercicios de un proyecto (elegidos por número o marcados).
LOTE = {
    "mover": "Mover a…",
    "independiente": "Quitar del proyecto", "incluir": "Incluir en el documento",
    "excluir": "Excluir del documento", "eliminar": "Eliminar ejercicios",
}
# Acciones que reciben resoluciones, con el verbo que explica por qué no se aplicaron (ver _fichas).
SOBRE_FICHAS = {
    "anadir": "añadió", "eliminar": "eliminó", "eliminar_confirmado": "eliminó", "renombrar": "cambió",
    "elegir_anadir": "añadió", "elegir_mover": "movió", "mover_referencia": "movió", "desvincular": "quitó",
}
LUGAR_CADUCADO = ("No cambió nada: la página estaba desactualizada y alguna de esas resoluciones se eliminó o cambió de "
                  "lugar. Revisa la lista y vuelve a elegir.")
CADUCADO, OTRA_APERTURA, SIN_IDENTIDAD = "caducado", "otra_apertura", "sin_identidad"
HECHOS = {
    CADUCADO: "No cambió nada: la página estaba desactualizada y algo de lo que elegiste se eliminó, se sustituyó o cambió "
              "de lugar. Revisa la lista y vuelve a elegir.",
    OTRA_APERTURA: "No cambió nada: el cuaderno se volvió a abrir después de que cargaras esa página, así que ya no se "
                   "puede confiar en lo que mostraba. Ahora ves lo actual: revisa y vuelve a elegir.",
    SIN_IDENTIDAD: "No cambió nada: el cuaderno no tiene el registro que distingue ese ejercicio, proyecto o sección de "
                   "otro, así que no se puede cambiar sin riesgo de confundirlos. Sus datos siguen ahí.",
    "ficha_reemplazada": "No se {e} nada: la página estaba desactualizada y alguna de las resoluciones elegidas "
                         "se eliminó o no se pudo confirmar. Revisa la lista y vuelve a elegir.",
    "anadidas": "Añadiste {n} a «{ejercicio}».",
    "ya_estaban": "«{ejercicio}» ya tenía {n}; no se repite.",
    "movida": "Moviste la resolución a «{ejercicio}».",
    "unida": "«{ejercicio}» ya tenía esa resolución: quedó una sola.",
    "desvinculada": "Quitaste la resolución de este ejercicio; sigue en el cuaderno.",
    "eliminadas": "Eliminaste {n} del cuaderno.",
    "renombrada": "Cambiaste el nombre de la resolución.",
    "ejercicio_editado": "Guardaste los cambios del ejercicio.",
    "proyecto_creado": "Creaste el proyecto. Los nuevos cálculos podrán añadirse a él.",
    "proyecto_editado": "Guardaste los cambios del proyecto.",
    "proyecto_eliminado": "Eliminaste el proyecto; sus ejercicios y resoluciones siguen en el cuaderno.",
    "activado": "Ahora trabajas en «{ejercicio}».",
    "cerrado": "Cerraste «{ejercicio}»; sigue en tu cuaderno.",
    "ejercicio_creado": "Creaste «{ejercicio}».",
    "ejercicios_creados": "Creaste {e}.",
    "ningun_ejercicio_nuevo": "Esos números ya existían; no se creó ninguno.",
    "ordenados": "Ordenaste los ejercicios por número.",
    "seccion_creada": "Creaste la sección «{ejercicio}».",
    "seccion_eliminada": "Quitaste la sección; sus ejercicios siguen en el proyecto.",
    "documento": "El borrador lleva {e}.",
    "lote_mover": "Moviste {e} a «{ejercicio}».",
    "lote_independiente": "Quitaste {e} del proyecto; siguen en el cuaderno como independientes.",
    "lote_incluir": "Incluiste {e} en el documento.",
    "lote_excluir": "Dejaste {e} fuera del documento; no se borró nada.",
    "lote_eliminar": "Eliminaste {e}; sus resoluciones siguen en el cuaderno.",
    "sin_cambios": "No había nada que cambiar.",
    "sin_seleccion": "Primero marca al menos una resolución.",
    "sin_nombre": "Escribe un nombre de al menos un carácter.",
    "conflicto": "No se pudo: alguno de esos elementos ya no existe o ya estaba allí. No cambió nada.",
    "motivo": "{e}",
}


def _dia(texto):
    try:
        return date.fromisoformat(texto) if texto else None
    except ValueError:
        return None


def _rotulo_dia(dia, hoy):
    if dia == hoy:
        return "Hoy"
    if dia == hoy - timedelta(days=1):
        return "Ayer"
    return None


def _entero(valor, minimo=None):
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return None
    return numero if minimo is None or numero >= minimo else None


def _texto(valor, maximo=MAX_NOMBRE):
    return " ".join((valor or "").split())[:maximo]


def _cantidad(n):
    return "1 resolución" if n == 1 else f"{n} resoluciones"


def _ejercicios(n):
    return "1 ejercicio" if n == 1 else f"{n} ejercicios"


# ---- Filtros y búsqueda ----

def _filtros(datos):
    return {clave: datos.get(clave, "").strip()[:MAX_NOMBRE] for clave in FILTROS}


def _coincide(fila, consulta, contexto):
    if not consulta:
        return True
    resumen = fila.get("resumen") or ""
    textos = (fila["nombre"], resumen, fila.get("respuesta_general", ""), fila["herramienta_nombre"], *contexto)
    if fila["notacion"]:
        textos += (notacion_texto(resumen),)
    return all(any(termino in catalogo.normalizar(texto) for texto in textos) for termino in consulta)


def _filtrar(filas, filtros, contexto_de):
    consulta = catalogo.normalizar(filtros["q"]).split()
    desde, hasta = _dia(filtros["desde"]), _dia(filtros["hasta"])
    for fila in filas:
        dia = fila["fecha"].date() if fila["fecha"] else None
        if filtros["herramienta"] and fila["herramienta"] != filtros["herramienta"]:
            continue
        if (desde and (dia is None or dia < desde)) or (hasta and (dia is None or dia > hasta)):
            continue
        if _coincide(fila, consulta, contexto_de(fila)):
            yield fila


# ---- Páginas ----

def _cuaderno(filtros):
    """Proyectos, ejercicios independientes y resoluciones sueltas; con filtros, la lista de coincidencias."""
    cuaderno = almacen()
    filas = organizacion.preparar_resoluciones(cuaderno.listar())
    referencias = organizacion.preparar_resoluciones(cuaderno.referencias())
    ejercicios = cuaderno.ejercicios()
    proyectos = cuaderno.proyectos()
    nombres_proyecto = {p["id"]: p["nombre"] for p in proyectos}
    por_id = {e["id"]: e for e in ejercicios}
    for ejercicio in ejercicios:
        ejercicio["etiqueta"] = organizacion.etiqueta(ejercicio)
        ejercicio["proyecto_nombre"] = nombres_proyecto.get(ejercicio["proyecto"])
    lugares = {}
    for referencia in referencias:
        ejercicio = por_id[referencia["ejercicio"]]
        lugares.setdefault(referencia["id"], []).append(
            f"{ejercicio['proyecto_nombre']} › {ejercicio['etiqueta']}" if ejercicio["proyecto_nombre"] else ejercicio["etiqueta"])
    for fila in filas:
        fila["lugares"] = lugares.get(fila["id"], [])
        fila["ubicacion"] = " · ".join(fila["lugares"])

    activo = any(filtros.values())
    contexto = {"total": len(filas), "filtrando": activo, "apartado": cuaderno.apartado, "sin_identidad": cuaderno.sin_identidad,
                "herramientas": sorted({(f["herramienta"], f["herramienta_nombre"]) for f in filas}, key=lambda h: h[1]),
                "proyectos": proyectos,
                "total_ejercicios": len(ejercicios)}
    if activo:
        coincidencias = list(_filtrar(filas, filtros, lambda fila: fila["lugares"]))
        consulta = catalogo.normalizar(filtros["q"]).split()
        return contexto | {"coincidencias": coincidencias, "visibles": len(coincidencias), "proyectos": [
            p for p in proyectos if consulta and all(t in catalogo.normalizar(p["nombre"]) for t in consulta)]}

    pasos = {}
    for referencia in sorted(referencias, key=lambda r: (r["posicion"], r["ref"])):
        pasos.setdefault(referencia["ejercicio"], []).append(referencia | {"otras": len(lugares[referencia["id"]]) - 1})
    independientes = []
    for ejercicio in ejercicios:
        if ejercicio["proyecto"] is None:
            propias = pasos.get(ejercicio["id"], [])
            fechas = [f["fecha"] for f in propias if f["fecha"]]
            independientes.append(ejercicio | {"pasos": propias, "total": len(propias),
                                               "ultima": max(fechas) if fechas else organizacion.fecha(ejercicio["creado"])})
    independientes.sort(key=lambda h: h["ultima"] or datetime.min.replace(tzinfo=timezone.get_current_timezone()),
                        reverse=True)
    hoy = timezone.localdate()
    dias = OrderedDict()
    for fila in filas:
        if not fila["lugares"]:
            dias.setdefault(fila["fecha"].date() if fila["fecha"] else None, []).append(fila)
    activo_id, _ = cuaderno.activo()
    for proyecto in proyectos:
        proyecto["progreso"] = organizacion.progreso(
            [{"resuelto": i < proyecto["resueltos"]} for i in range(proyecto["ejercicios"])], proyecto["objetivo"])
        proyecto["activo"] = proyecto["id"] == activo_id
        proyecto["fecha"] = organizacion.fecha(proyecto["ultima"])
    return contexto | {
        "ejercicios": independientes, "visibles": len(filas),
        "sueltas": [{"dia": d, "rotulo": _rotulo_dia(d, hoy), "resoluciones": g} for d, g in dias.items()],
    }


MENSAJE = ("hecho", "n", "ejercicio", "e")


def _base(request, filtros):
    # Volver aquí tras una acción, sin repetir el mensaje de la anterior.
    consulta = request.GET.copy()
    for clave in MENSAJE:
        consulta.pop(clave, None)
    volver = f"{request.path}?{consulta.urlencode()}" if consulta else request.path
    return {"filtros": filtros, "consulta_filtros": urlencode({k: v for k, v in filtros.items() if v}),
            "hecho": _hecho(request.GET), "max_nombre": MAX_NOMBRE, "pagina_resoluciones": True,
            "volver": volver, "pagina": request.path}


@require_http_methods(["GET", "POST"])
def resoluciones(request):
    # Los filtros viajan en la URL; en un POST, en un campo oculto con la consulta de la página.
    filtros = _filtros(request.GET if request.method == "GET" else QueryDict(request.POST.get("filtros", "")))
    contexto = _base(request, filtros) | {
        "sugeridas": [h for h in map(catalogo.herramienta_por_id, SUGERIDAS) if h and h.disponible],
        "migas": (catalogo.Miga("Inicio", reverse("calculadora:inicio")), catalogo.Miga("Resoluciones", actual=True)),
    }
    return _responder(request, contexto, "calculadora/pages/resoluciones.html", lambda: _cuaderno(filtros))


def _datos_proyecto(cuaderno, identificador):
    proyecto = next((p for p in cuaderno.proyectos() if p["id"] == identificador), None)
    if proyecto is None:
        raise Http404("No existe ese proyecto.")
    return proyecto, cuaderno.ejercicios(identificador), cuaderno.secciones(identificador)


def _en_orden(proyecto, ejercicios, secciones):
    """Los ejercicios del proyecto en el orden del documento (secciones incluidas)."""
    return [e for g in organizacion.arbol(proyecto, ejercicios, secciones, []) for e in g["ejercicios"]]


def _proyecto(identificador, vista):
    cuaderno = almacen()
    proyecto, ejercicios, secciones = _datos_proyecto(cuaderno, identificador)
    referencias = organizacion.preparar_resoluciones(cuaderno.referencias(proyecto=identificador))
    # Cuántos otros lugares usan cada resolución: reutilizarla nunca la copia.
    usos = {}
    for r in cuaderno.referencias(resoluciones=sorted({r["id"] for r in referencias})) if referencias else ():
        usos[r["id"]] = usos.get(r["id"], 0) + 1
    for r in referencias:
        r["otras"] = usos.get(r["id"], 1) - 1
    grupos = organizacion.arbol(proyecto, ejercicios, secciones, referencias)
    todos = [e for g in grupos for e in g["ejercicios"]]
    for ejercicio in todos:  # «Subir» y «Bajar» dicen junto a qué vecino, no solo en qué sentido
        for previa, siguiente in zip(ejercicio["resoluciones"], ejercicio["resoluciones"][1:]):
            previa["siguiente"], siguiente["anterior"] = siguiente["lugar"], previa["lugar"]
    activo_proyecto, activo_ejercicio = cuaderno.activo()
    progreso = organizacion.progreso(todos, proyecto["objetivo"])
    documento = organizacion.documento(proyecto, ejercicios, secciones, referencias)
    en_documento = {e["id"] for g in documento for e in g["ejercicios"]}
    # El mapa sigue el orden del documento; las casillas que faltan hasta el objetivo, al final.
    mapa = [{"id": e["id"], "ident": e["ident"], "corta": e["numero"] or "·", "etiqueta": e["etiqueta"], "incluir": e["id"] in en_documento,
             "estado": "resuelto" if e["resuelto"] else "pendiente"} for e in todos]
    for grupo in grupos:
        # Inclusión efectiva: la preferencia propia se conserva, pero una sección (o un ejercicio)
        # fuera deja fuera su contenido; la página dice por qué, sin tocar las preferencias.
        seccion_fuera = bool(grupo["seccion"]) and not grupo["seccion"]["incluir"]
        grupo["total"] = len(grupo["ejercicios"])
        grupo["resueltos"] = sum(1 for e in grupo["ejercicios"] if e["resuelto"])
        for posicion, ejercicio in enumerate(grupo["ejercicios"], 1):
            ejercicio["posicion_seccion"], ejercicio["en_documento"] = posicion, ejercicio["id"] in en_documento
            ejercicio["hermanos"] = len(grupo["ejercicios"])
            ejercicio["fuera_por"] = (None if not ejercicio["incluir"] or ejercicio["en_documento"]
                                      else "seccion" if seccion_fuera else "sin_resoluciones")
            for referencia in ejercicio["resoluciones"]:
                referencia["fuera_por"] = (None if not referencia["incluir"] else "seccion" if seccion_fuera
                                           else "ejercicio" if not ejercicio["incluir"] else None)
        if vista != "todos":
            grupo["ejercicios"] = [e for e in grupo["ejercicios"] if e["resuelto"] == (vista == "con")]
    proyectos = cuaderno.proyectos()
    return {
        "proyecto": proyecto | {"activo": activo_proyecto == identificador}, "grupos": grupos,
        "secciones": secciones, "progreso": progreso, "mapa": mapa, "vista": vista,
        "huecos": range(progreso["pendientes_por_crear"]), "vistas": VISTAS, "operaciones": LOTE,
        "borrador": organizacion.borrador(documento), "indice": documento,
        "ejercicio_activo": activo_ejercicio if activo_proyecto == identificador else None,
        "ejercicios_proyecto": todos, "proyectos": proyectos, "total": len(referencias),
        "otros_proyectos": [p for p in proyectos if p["id"] != identificador],
        "visibles": sum(1 for g in grupos for _ in g["ejercicios"]), "sin_identidad": cuaderno.sin_identidad,
    }


@require_http_methods(["GET", "POST"])
def proyecto(request, identificador):
    vista = request.GET.get("ver") if request.GET.get("ver") in dict(VISTAS) else "todos"
    contexto = _base(request, _filtros({})) | {"vista": vista, "preparar_en": _entero(request.GET.get("preparar"))}
    respuesta = _responder(request, contexto, "calculadora/pages/proyecto.html", lambda: _proyecto(identificador, vista))
    if isinstance(respuesta, TemplateResponse) and "proyecto" in respuesta.context_data:
        nombre = respuesta.context_data["proyecto"]["nombre"]
        respuesta.context_data["migas"] = (
            catalogo.Miga("Inicio", reverse("calculadora:inicio")),
            catalogo.Miga("Resoluciones", reverse("calculadora:resoluciones")), catalogo.Miga(nombre, actual=True))
    return respuesta


@require_GET
def seleccion(request, identificador):
    """Vista previa de una selección por números (la usa resoluciones.js mientras se escribe)."""
    try:
        cuaderno = almacen()
        orden = _en_orden(*_datos_proyecto(cuaderno, identificador))
    except AlmacenNoDisponible:
        return JsonResponse({"error": NO_DISPONIBLE}, status=503)
    resultado = organizacion.seleccionar(request.GET.get("numeros", ""), orden)
    por_id = {e["id"]: e for e in orden}
    elegidos = [por_id[i] for i in resultado["ids"]]
    return JsonResponse(resultado | {"ids": [e["ident"] for e in elegidos], "etiquetas": [e["corta"] for e in elegidos]})


def _responder(request, contexto, plantilla, cargar):
    try:
        if request.method == "POST":
            resultado = _accion(request)
            if not isinstance(resultado, dict):
                return resultado
            contexto.update(resultado)
        contexto.update(cargar())
    except AlmacenNoDisponible as error:
        contexto["no_disponible"] = str(error) if isinstance(error, AlmacenExplicado) else NO_DISPONIBLE
    return TemplateResponse(request, plantilla, contexto, status=503 if "no_disponible" in contexto else 200)


# ---- Acciones ----

def _destino(request, por_defecto, **hecho):
    """Vuelve a la página de origen si es local; si no, a la que corresponda. Con el mensaje en ?hecho=.
    Si era la de un proyecto que ya no existe, al cuaderno: allí se lee el mensaje y no un error 404."""
    volver = request.POST.get("volver", "")
    seguro = volver.startswith("/") and not volver.startswith("//") and url_has_allowed_host_and_scheme(
        volver, allowed_hosts={request.get_host()})
    destino, _, ancla = (volver if seguro else por_defecto).partition("#")
    try:
        ruta = resolve(destino.partition("?")[0])
    except Resolver404:
        pass
    else:
        if ruta.url_name == "proyecto" and not _hay_proyecto(ruta.kwargs["identificador"]):
            destino, ancla = reverse("calculadora:resoluciones"), ""
    if hecho:
        consulta = QueryDict(destino.partition("?")[2], mutable=True)
        for clave in MENSAJE:
            consulta.pop(clave, None)
        consulta.update({clave: str(valor) for clave, valor in hecho.items()})
        destino = f"{destino.partition('?')[0]}?{consulta.urlencode()}"
    return HttpResponseRedirect(f"{destino}#{ancla}" if ancla else destino)


def _cuaderno_url(filtros):
    consulta = urlencode({k: v for k, v in filtros.items() if v})
    destino = reverse("calculadora:resoluciones")
    return f"{destino}?{consulta}" if consulta else destino


def _proyecto_url(identificador, ancla=""):
    return reverse("calculadora:proyecto", args=[identificador]) + (f"#{ancla}" if ancla else "")


def _hay_proyecto(numero):
    return any(p["id"] == numero for p in almacen().proyectos())


def _fichas(datos):
    """{número: marca} de las resoluciones de un POST, o None si alguna no dice qué ficha espera.

    Cada una llega como «número:marca» en un solo campo, desde la primera casilla hasta la confirmación:
    el número solo no basta, porque SQLite da el de la última ficha borrada a la siguiente.
    """
    fichas = {}
    for valor in datos.getlist("ids"):
        numero, _, marca = valor.partition(":")
        # SQLite guarda enteros de 64 bits: un número más largo no es de ninguna resolución.
        if not (marca and numero.isdecimal() and len(numero) <= 18) or fichas.setdefault(int(numero), marca) != marca:
            return None
    return fichas


def _vigente(identidad, actual, motivo):
    """El número de «número:…» si ``actual(número)`` da hoy esa misma identidad. Basta una que no para no cambiar
    nada: Conflicto, dentro de la transacción que escribe."""
    numero = (identidad or "").partition(":")[0]
    # SQLite guarda enteros de 64 bits: uno mayor no es de nada.
    if not (numero.isdecimal() and len(numero) <= 19 and int(numero) < 2 ** 63) or actual(int(numero)) != identidad:
        raise Conflicto(motivo)
    return int(numero)


def _lugares(cuaderno, lugares):
    """Las referencias de esos «referencia:ejercicio:ficha:marca» (Almacen.lugar), si siguen como en la página."""
    return [_vigente(lugar, cuaderno.lugar, LUGAR_CADUCADO) for lugar in lugares]


def _numero(cuaderno, tabla, identidad):
    """El de un ejercicio, un proyecto o una sección (``ident`` en las plantillas) si sigue siendo el de la página.

    Un formulario que solo dice el número no basta, aunque exista: no dice cuál esperaba.
    """
    return _vigente(identidad, partial(cuaderno.identidad, tabla), CADUCADO)


def _seccion(cuaderno, proyecto, valor):
    """La sección elegida de ese proyecto; «» es sin sección. Una que ya no está es un Conflicto, no «sin sección»."""
    if not valor:
        return None
    seccion = _numero(cuaderno, "secciones", valor)
    if not any(s["id"] == seccion for s in cuaderno.secciones(proyecto)):
        raise Conflicto(CADUCADO)
    return seccion


def _lugar(cuaderno, valor):
    """«p:<proyecto>:s:<sección|nueva|>» (components/destino.html), con sus identidades → (proyecto, sección).

    (None, None) es un ejercicio independiente; la sección «nueva» se crea al aplicar. None si no se eligió
    ninguno; Conflicto si el proyecto o la sección ya no son los de la página: nunca se adivina un destino.
    """
    proyecto, separador, seccion = (valor or "").removeprefix("p:").partition(":s:")
    if not separador:
        return None
    if not proyecto:
        return None if seccion else (None, None)
    proyecto = _numero(cuaderno, "proyectos", proyecto)
    return proyecto, seccion if seccion == "nueva" else _seccion(cuaderno, proyecto, seccion)


def _en_su_lista(cuaderno, ejercicio, datos):
    """Ordenar depende de la lista en que la página mostraba el ejercicio: «lista» dice cuál era, con las identidades de
    su proyecto y su sección (o ninguna). Si otra ventana lo llevó a otra, una posición elegida allí no vale aquí."""
    actual = next((e["proyecto"], e["seccion"]) for e in cuaderno.ejercicios() if e["id"] == ejercicio)
    if _lugar(cuaderno, datos.get("lista")) != actual:
        raise Conflicto(CADUCADO)


def _en_la_pagina(cuaderno, pagina, ejercicios):
    """Esos ejercicios siguen en el proyecto de la página o, en la del cuaderno, siguen siendo independientes."""
    if not set(ejercicios) <= {e["id"] for e in cuaderno.ejercicios(pagina)}:
        raise Conflicto(CADUCADO)


def _nombre_lugar(cuaderno, proyecto, seccion, nueva=""):
    """«Práctica › Sección 2» para los mensajes y las confirmaciones."""
    if proyecto is None:
        return "Ejercicios independientes"
    nombre = next((p["nombre"] for p in cuaderno.proyectos() if p["id"] == proyecto), "")
    titulo = nueva if seccion == "nueva" else next((s["titulo"] for s in cuaderno.secciones(proyecto) if s["id"] == seccion), "")
    return f"{nombre} › {titulo}" if titulo else nombre


def _ejercicio_destino(cuaderno, datos):
    """El ejercicio elegido (por su identidad: los números visibles se repiten entre proyectos) o uno nuevo.

    Uno nuevo se crea donde indique «destino_nuevo» (proyecto y sección), con su número y título;
    sin ese campo (formularios anteriores), en el proyecto indicado o como independiente.
    """
    valor = datos.get("ejercicio")
    if not valor:
        raise Conflicto("No hay ningún ejercicio elegido: elige uno o crea uno nuevo.")
    if valor != "nuevo":
        return _numero(cuaderno, "ejercicios", valor)
    if "destino_nuevo" in datos:
        lugar = _lugar(cuaderno, datos["destino_nuevo"])
    else:
        lugar = (_numero(cuaderno, "proyectos", datos["proyecto"]) if datos.get("proyecto") else None), None
    if lugar is None:
        raise Conflicto("No hay ese proyecto o sección: elige dónde crear el ejercicio.")
    proyecto, seccion = lugar
    numero = _texto(datos.get("numero"), 20) or None
    nombre = _texto(datos.get("nombre_ejercicio"))
    if not nombre and not numero:
        nombre = f"Ejercicio {len(cuaderno.ejercicios(proyecto)) + 1}"
    return cuaderno.crear_ejercicio(nombre, proyecto=proyecto, seccion=seccion, numero=numero)


def _nombre_de(cuaderno, ejercicio):
    return next((organizacion.etiqueta(e) for e in cuaderno.ejercicios() if e["id"] == ejercicio), "")


def _accion(request):
    """Aplica la acción del POST; devuelve la respuesta o el contexto de una confirmación.

    Lo primero es que la página sea de esta apertura del cuaderno, también si no nombra nada que ya exista.
    Comprobar lo que nombra el formulario y cambiarlo es una sola escritura: ninguna otra ventana entra en
    medio y un Conflicto deshace lo que ya se hubiera hecho.
    """
    cuaderno, pagina = almacen(), request.resolver_match.kwargs.get("identificador")
    try:
        with cuaderno.transaccion():
            cuaderno.exigir_apertura(request.POST.get("apertura"))
            if pagina is not None and not _hay_proyecto(pagina):
                raise Conflicto(CADUCADO)
            return _aplicar(request, cuaderno, pagina)
    except OtraApertura:
        return _destino(request, reverse("calculadora:resoluciones"), hecho=OTRA_APERTURA)
    except SinIdentidad:
        return _destino(request, reverse("calculadora:resoluciones"), hecho=SIN_IDENTIDAD)
    except Conflicto as error:
        motivo = str(error)
        hecho = {"hecho": "conflicto"}
        if motivo == CADUCADO:
            hecho = {"hecho": CADUCADO}
        elif motivo.startswith(("No hay", "Un ejercicio", LUGAR_CADUCADO)):
            hecho = {"hecho": "motivo", "e": motivo}
        return _destino(request, reverse("calculadora:resoluciones"), **hecho)


def _aplicar(request, cuaderno, pagina):
    """``pagina``: el proyecto de la página que envía, o None si es la del cuaderno."""
    datos = request.POST
    filtros = _filtros(QueryDict(datos.get("filtros", "")))
    # «accion:proyecto» deja que un botón lleve su proyecto (cambiar a otro abierto o cerrarlo).
    accion, _, objetivo = datos.get("accion", "").partition(":")
    volver_cuaderno = _cuaderno_url(filtros)
    # Botones compactos de una sola acción: op = «mover:tabla:id:±1» o «incluir:tabla:id:0|1». El id de una
    # referencia es su lugar; para ordenarla hace falta también el del vecino (_ordenar_referencia).
    if datos.get("op"):
        operacion, tabla, resto = (datos["op"].split(":", 2) + ["", ""])[:3]
        objetivo, _, valor = resto.rpartition(":")
        valor = _entero(valor)
        if tabla == "referencias" and valor is not None:
            cuaderno.incluir(tabla, _lugares(cuaderno, [objetivo if operacion == "incluir" else None]), valor)
        elif tabla in ("ejercicios", "secciones") and valor is not None:
            numero = _numero(cuaderno, tabla, objetivo)
            if tabla == "ejercicios":
                _en_la_pagina(cuaderno, pagina, [numero])
                if operacion == "mover":
                    _en_su_lista(cuaderno, numero, datos)
            if operacion == "mover":
                cuaderno.mover(tabla, numero, -1 if valor < 0 else 1)
            elif operacion == "incluir":
                cuaderno.incluir(tabla, [numero], valor)
        return _destino(request, volver_cuaderno)

    if accion in SOBRE_FICHAS:
        if "ids" not in datos and accion in ("anadir", "eliminar", "eliminar_confirmado"):
            return _destino(request, volver_cuaderno, hecho="sin_seleccion")
        fichas = _fichas(datos)
        # Con una caducada no se aplica nada: una página vieja no alcanza a la que heredó su número ni deja un
        # lote o un ejercicio nuevo a medias.
        if not fichas or any(cuaderno.marca(i) != marca for i, marca in fichas.items()):
            return _destino(request, volver_cuaderno, hecho="ficha_reemplazada", e=SOBRE_FICHAS[accion])
        return _sobre_fichas(request, cuaderno, datos, accion, list(fichas), volver_cuaderno)
    if accion == "colocar":
        return _colocar(request, cuaderno, datos, volver_cuaderno)
    if accion in ("antes", "despues"):  # sin JavaScript: el botón lleva el vecino y su formulario, el lugar propio
        return _ordenar_referencia(request, cuaderno, datos.get("ref"), accion, objetivo, volver_cuaderno)

    nombre = _texto(datos.get("nombre"))
    proyecto = objetivo or datos.get("proyecto")
    proyecto = _numero(cuaderno, "proyectos", proyecto) if proyecto else None
    marcados = {_numero(cuaderno, "ejercicios", valor) for valor in datos.getlist("sel")}
    if accion in ("eliminar_ejercicios", "eliminar_ejercicios_confirmado"):
        _en_la_pagina(cuaderno, pagina, marcados)
    if accion == "eliminar_ejercicios" and marcados:
        return {"confirmar_ejercicios": [e | {"etiqueta": organizacion.etiqueta(e)} for e in cuaderno.ejercicios() if e["id"] in marcados]}
    if accion == "eliminar_ejercicios_confirmado" and marcados:
        cuaderno.eliminar_ejercicios(marcados)
        return _destino(request, volver_cuaderno, hecho="lote_eliminar", e=_ejercicios(len(marcados)))
    if accion == "editar_ejercicio":
        return _editar_ejercicio(request, cuaderno, datos, nombre, volver_cuaderno)

    # Proyectos
    if accion == "crear_proyecto":
        if not nombre:
            return _destino(request, volver_cuaderno, hecho="sin_nombre")
        nuevo = cuaderno.crear_proyecto(nombre, _entero(datos.get("objetivo"), 1))
        cuaderno.activar(nuevo)
        return HttpResponseRedirect(_proyecto_url(nuevo) + "?hecho=proyecto_creado")
    if accion == "editar_proyecto" and proyecto is not None:
        if not nombre:
            return _destino(request, _proyecto_url(proyecto), hecho="sin_nombre")
        cuaderno.editar_proyecto(proyecto, nombre, _entero(datos.get("objetivo"), 1))
        return _destino(request, _proyecto_url(proyecto), hecho="proyecto_editado")  # «volver» manda si es local
    if accion == "eliminar_proyecto" and proyecto is not None:
        return {"confirmar_proyecto": next(p for p in cuaderno.proyectos() if p["id"] == proyecto) | {
            "secciones": len(cuaderno.secciones(proyecto)), "referencias": len(cuaderno.referencias(proyecto=proyecto))}}
    if accion == "eliminar_proyecto_confirmado" and proyecto is not None:
        cuaderno.eliminar_proyecto(proyecto)
        return HttpResponseRedirect(reverse("calculadora:resoluciones") + "?hecho=proyecto_eliminado")
    if accion == "activar" and datos.get("ejercicio"):
        # Un ejercicio elegido (o creado) decide su proyecto: el destino es inequívoco. «Trabajar aquí» dice además en
        # cuál lo mostraba la página: si ya no está en él, no se cambia el destino a otro.
        elegido = _ejercicio_destino(cuaderno, datos)
        if proyecto is not None:
            _en_la_pagina(cuaderno, proyecto, [elegido])
        proyecto = next((e["proyecto"] for e in cuaderno.ejercicios() if e["id"] == elegido), None)
        if proyecto is None:
            raise Conflicto("Un ejercicio independiente no puede ser el destino: elige uno de un proyecto.")
        cuaderno.activar(proyecto, elegido)
        return _destino(request, _proyecto_url(proyecto), hecho="activado", ejercicio=_nombre_de(cuaderno, elegido))
    if accion == "activar" and proyecto is not None:
        # Sin «ejercicio» en el POST se recupera el último en el que se trabajó en ese proyecto.
        cuaderno.activar(proyecto, None if "ejercicio" in datos else ...)
        _, actual = cuaderno.activo()
        etiqueta = _nombre_de(cuaderno, actual) if actual else next(
            (p["nombre"] for p in cuaderno.proyectos() if p["id"] == proyecto), "")
        return _destino(request, _proyecto_url(proyecto), hecho="activado", ejercicio=etiqueta)
    if accion == "cerrar" and proyecto is not None:
        cuaderno.cerrar(proyecto)
        nombre_proyecto = next((p["nombre"] for p in cuaderno.proyectos() if p["id"] == proyecto), "")
        return _destino(request, volver_cuaderno, hecho="cerrado", ejercicio=nombre_proyecto)
    if accion == "preferir_documento" and proyecto is not None:
        solo = datos.get("contenido") == "con_resolucion"
        cuaderno.preferir_documento(proyecto, solo)
        return _destino(request, _proyecto_url(proyecto), hecho="documento",
                        e="solo los ejercicios con resoluciones incluidas" if solo else "todos los ejercicios incluidos")

    # Ejercicios y secciones de un proyecto
    if accion == "crear_ejercicio":
        numero = _texto(datos.get("numero"), 20) or None
        if not nombre and not numero:
            return _destino(request, _proyecto_url(proyecto) if proyecto else volver_cuaderno, hecho="sin_nombre")
        enunciado = (datos.get("enunciado") or "").strip()[:MAX_ENUNCIADO] or None
        seccion = _seccion(cuaderno, proyecto, datos.get("seccion"))
        nuevo = cuaderno.crear_ejercicio(nombre, proyecto=proyecto, seccion=seccion, numero=numero, enunciado=enunciado)
        if proyecto is not None and datos.get("activar"):
            cuaderno.activar(proyecto, nuevo)
        etiqueta = organizacion.etiqueta({"numero": numero, "nombre": nombre})
        return _destino(request, _proyecto_url(proyecto, f"ejercicio-{nuevo}") if proyecto else volver_cuaderno,
                        hecho="ejercicio_creado", ejercicio=etiqueta)
    if accion == "crear_ejercicios" and proyecto is not None:
        numeros, error = organizacion.numeros_para_preparar(datos.get("numeros", ""))
        if error:
            return _destino(request, _proyecto_url(proyecto), hecho="motivo", e=error)
        seccion = _seccion_elegida(cuaderno, proyecto, datos)
        creados = cuaderno.crear_ejercicios(proyecto, numeros, seccion)
        if not creados:
            return _destino(request, _proyecto_url(proyecto), hecho="ningun_ejercicio_nuevo")
        return _destino(request, _proyecto_url(proyecto, f"seccion-{seccion}" if seccion else ""),
                        hecho="ejercicios_creados", e=_ejercicios(creados))
    if accion == "lote" and proyecto is not None:
        return _lote(request, cuaderno, datos, proyecto, marcados)
    if accion == "ordenar" and proyecto is not None:
        cuaderno.ordenar_por_numero(proyecto)
        return _destino(request, _proyecto_url(proyecto), hecho="ordenados")
    if accion == "crear_seccion" and proyecto is not None:
        if not nombre:
            return _destino(request, _proyecto_url(proyecto), hecho="sin_nombre")
        nueva = cuaderno.crear_seccion(proyecto, nombre)
        return _destino(request, _proyecto_url(proyecto, f"seccion-{nueva}"), hecho="seccion_creada", ejercicio=nombre)
    if accion == "editar_seccion" and nombre:
        cuaderno.editar_seccion(_numero(cuaderno, "secciones", datos.get("id")), nombre)
        return _destino(request, volver_cuaderno)
    if accion == "eliminar_seccion":
        cuaderno.eliminar_seccion(_numero(cuaderno, "secciones", datos.get("id")))
        return _destino(request, volver_cuaderno, hecho="seccion_eliminada")
    return _destino(request, volver_cuaderno)


def _sobre_fichas(request, cuaderno, datos, accion, ids, volver):
    """Una acción de SOBRE_FICHAS con sus resoluciones ya confirmadas, dentro de la misma transacción."""
    # Añadir a un ejercicio (otra referencia, sin copiar nada) o eliminar del todo.
    if accion == "anadir":
        destino = _ejercicio_destino(cuaderno, datos)
        nuevas = cuaderno.anadir(ids, destino)
        if datos.get("volver_a") == "herramienta" and len(ids) == 1:
            ficha = cuaderno.obtener(ids[0], documento=False)
            enlace = url_reabrir(ficha["ruta"], ficha["id"])
            if enlace:
                ruta, _, ancla = enlace.partition("#")
                # Con su marca: si se abre más tarde, la página solo anuncia lo que siga siendo cierto.
                tras = urlencode({"tras": "anadida", "en": destino, "marca": ficha["marca"]})
                return HttpResponseRedirect(f"{ruta}&{tras}#{ancla}")
        return _destino(request, volver, hecho="anadidas" if nuevas else "ya_estaban",
                        n=nuevas or len(ids), ejercicio=_nombre_de(cuaderno, destino))
    if accion == "eliminar":
        # Primero se confirma: eliminar no se puede deshacer y quita la resolución de todos sus lugares.
        elegidas = [f for f in cuaderno.listar() if f["id"] in ids]
        lugares = {}
        nombres = {p["id"]: p["nombre"] for p in cuaderno.proyectos()}
        por_id = {e["id"]: e for e in cuaderno.ejercicios()}
        for r in cuaderno.referencias(resoluciones=ids):
            e = por_id[r["ejercicio"]]
            lugares.setdefault(r["id"], []).append(
                f"{nombres[e['proyecto']]} › {organizacion.etiqueta(e)}" if e["proyecto"] else organizacion.etiqueta(e))
        return {"confirmar": [f | {"lugares": lugares.get(f["id"], [])} for f in elegidas]}
    if accion == "eliminar_confirmado":
        return _destino(request, volver, hecho="eliminadas", n=cuaderno.eliminar(ids))
    if accion == "renombrar":
        nombre = _texto(datos.get("nombre"))
        if not nombre:
            return _destino(request, volver, hecho="sin_nombre")
        cuaderno.renombrar(ids[0], nombre)
        return _destino(request, volver, hecho="renombrada")

    # Referencias: cada lugar donde se usa una resolución, en el ejercicio en que la mostraba la página.
    referencias = _lugares(cuaderno, datos.getlist("ref"))
    if not (referencias or accion == "elegir_anadir") or not set(referencias) <= {
            r["ref"] for r in cuaderno.referencias(resoluciones=ids)}:
        raise Conflicto(LUGAR_CADUCADO)
    if accion in ("elegir_mover", "elegir_anadir"):
        return {"elegir": _elegir(cuaderno, ids[0], referencias[0] if referencias else None, accion[7:])}
    if accion == "mover_referencia":
        destino = _ejercicio_destino(cuaderno, datos)
        _, unidas = cuaderno.mover_referencias(referencias, destino)
        return _destino(request, volver, hecho="unida" if unidas else "movida", ejercicio=_nombre_de(cuaderno, destino))
    cuaderno.desvincular(referencias)
    return _destino(request, volver, hecho="desvinculada")


def _seccion_elegida(cuaderno, proyecto, datos):
    """La sección elegida en un formulario, o una nueva si se escribió su título («nueva»)."""
    if datos.get("seccion") == "nueva":
        titulo = _texto(datos.get("nueva_seccion"))
        return cuaderno.crear_seccion(proyecto, titulo) if titulo else None
    return _seccion(cuaderno, proyecto, datos.get("seccion"))


def _editar_ejercicio(request, cuaderno, datos, nombre, volver):
    identificador = _numero(cuaderno, "ejercicios", datos.get("id"))
    numero = _texto(datos.get("numero"), 20) or None
    if not nombre and not numero:
        return _destino(request, volver, hecho="sin_nombre")
    posicion = _entero(datos.get("posicion"), 1)
    if posicion == _entero(datos.get("posicion_actual")):
        posicion = None
    if posicion is not None:
        _en_su_lista(cuaderno, identificador, datos)
    anterior = next(e for e in cuaderno.ejercicios() if e["id"] == identificador)
    enunciado = (datos.get("enunciado") or "").strip()[:MAX_ENUNCIADO] or None
    cuaderno.editar_ejercicio(identificador, nombre=nombre, numero=numero if "numero" in datos else anterior["numero"],
                              enunciado=enunciado if "enunciado" in datos else anterior["enunciado"])
    # Vacía es «donde está»: guardar el nombre no deshace el traslado que hiciera otra ventana.
    if datos.get("ubicacion"):
        lugar = _lugar(cuaderno, datos["ubicacion"])
        if lugar is None:
            raise Conflicto(CADUCADO)
        if lugar != (anterior["proyecto"], anterior["seccion"]):
            cuaderno.ubicar_ejercicios([identificador], *lugar)
    if posicion is not None:
        cuaderno.colocar("ejercicios", identificador, posicion=posicion)
    return _destino(request, volver, hecho="ejercicio_editado")


def _colocar(request, cuaderno, datos, volver):
    """Arrastrar o mover con el teclado: «antes» o «después» de un hermano, o al final de una sección. Con un
    ejercicio llega siempre en «seccion» el lugar («p:…:s:…») de la lista donde se soltó, y en «lista» el de la suya."""
    tabla = datos.get("tabla")
    if tabla == "referencias":
        sentido = "antes" if "antes" in datos else "despues"
        return _ordenar_referencia(request, cuaderno, datos.get("id"), sentido, datos.get(sentido), volver)
    if tabla not in ("ejercicios", "secciones"):
        return _destino(request, volver)
    objetivo = _numero(cuaderno, tabla, datos.get("id"))
    opciones = {sentido: _numero(cuaderno, tabla, datos[sentido]) for sentido in ("antes", "despues") if datos.get(sentido)}
    if tabla == "ejercicios":
        _en_su_lista(cuaderno, objetivo, datos)
        proyecto, seccion = _lugar(cuaderno, datos.get("seccion")) or (None, None)
        secciones = {e["id"]: e["seccion"] for e in cuaderno.ejercicios(proyecto)}
        # El arrastrado sigue en ese proyecto y sus vecinos, además, en esa sección: si no, acabaría en otro sitio.
        if proyecto is None or objetivo not in secciones or any(secciones.get(v, ...) != seccion for v in opciones.values()):
            raise Conflicto(CADUCADO)
        opciones = opciones or {"seccion": seccion}
    if not cuaderno.colocar(tabla, objetivo, **opciones):
        return _destino(request, volver, hecho="conflicto")
    return _destino(request, volver)


def _ordenar_referencia(request, cuaderno, lugar, sentido, vecino, volver):
    """Coloca una referencia antes o después de otra del mismo ejercicio; las dos deben seguir donde estaban."""
    propia, otra = _lugares(cuaderno, [lugar, vecino])
    if not cuaderno.colocar("referencias", propia, **{sentido: otra}):
        raise Conflicto(LUGAR_CADUCADO)
    return _destino(request, volver)


def _elegir(cuaderno, resolucion, referencia, modo):
    """Paso previo a mover o añadir una resolución: dónde está y a qué ejercicio irá."""
    ficha = cuaderno.obtener(resolucion, documento=False)
    nombres = {p["id"]: p["nombre"] for p in cuaderno.proyectos()}
    por_id = {e["id"]: e for e in cuaderno.ejercicios()}
    lugares = [r for r in cuaderno.referencias(resoluciones=[resolucion]) if r["ejercicio"] in por_id]
    origen = next((r for r in lugares if r["ref"] == referencia), None)

    def lugar(ejercicio):
        e = por_id[ejercicio]
        return f"{nombres[e['proyecto']]} › {organizacion.etiqueta(e)}" if e["proyecto"] else organizacion.etiqueta(e)

    return {"id": resolucion, "marca": ficha["marca"], "nombre": ficha["nombre"], "lugar": origen and origen["lugar"],
            "modo": "mover" if modo == "mover" and origen else "anadir",
            "origen": origen and lugar(origen["ejercicio"]), "origen_ejercicio": origen and origen["ejercicio"],
            "proyecto_origen": origen and por_id[origen["ejercicio"]]["proyecto"],
            "lugares": [lugar(r["ejercicio"]) for r in lugares if r is not origen]}


def _lote(request, cuaderno, datos, proyecto, marcados):
    """Una acción sobre los ejercicios elegidos por número («3-22, 35») o marcados en la lista.

    Sin ``confirmado`` (o con errores en los números, o para eliminar) devuelve la vista previa
    para confirmarla: qué ejercicios y cuántos. Nunca ignora un número que no entiende ni un ejercicio marcado
    que ya no está en el proyecto. Un número escrito puede pasar a otro ejercicio: «vistos» lleva la identidad de
    los que mostró la vista previa y, si no son los mismos, se vuelve a mostrar en vez de aplicar.
    """
    datos_proyecto, ejercicios, secciones = _datos_proyecto(cuaderno, proyecto)
    orden = _en_orden(datos_proyecto, ejercicios, secciones)
    texto = (datos.get("numeros") or "").strip()
    eleccion = organizacion.seleccionar(texto, orden)
    vistos = {_numero(cuaderno, "ejercicios", valor) for valor in datos.get("vistos", "").split()}
    if not marcados | vistos <= {e["id"] for e in orden}:
        raise Conflicto(CADUCADO)
    ids = [e["id"] for e in orden if e["id"] in marcados or e["id"] in eleccion["ids"]]
    operacion = datos.get("operacion")
    destino = datos.get(f"destino_{operacion}", "")
    vista = {"texto": texto, "marcados": marcados, "operacion": operacion, "destino": destino,
             "nueva_seccion": _texto(datos.get("nueva_seccion")), "errores": list(eleccion["errores"]),
             "avisos": eleccion["avisos"], "elegidos": [e for e in orden if e["id"] in ids],
             "rotulo": LOTE.get(operacion, "")}
    if operacion not in LOTE:
        vista["errores"].append("Elige qué hacer con los ejercicios.")
    elif not ids and not vista["errores"]:
        vista["errores"].append("Escribe números como 3-22 o marca ejercicios en la lista.")
    lugar = None
    if operacion == "mover":
        lugar = _lugar(cuaderno, destino)
        if lugar is None or lugar[0] is None:
            vista["errores"].append("Elige a qué proyecto y sección moverlos (para dejarlos sin proyecto, «Quitar del proyecto»).")
        elif lugar[1] == "nueva" and not vista["nueva_seccion"]:
            vista["errores"].append("Escribe el título de la sección nueva.")
        else:
            vista["destino_nombre"] = _nombre_lugar(cuaderno, *lugar, vista["nueva_seccion"])
    if (vista["errores"] or datos.get("confirmado") != "1" or texto and vistos != set(ids)
            or operacion == "eliminar" and datos.get("confirmado_eliminar") != "1"):
        return {"lote": vista}

    cantidad = _ejercicios(len(ids))
    if operacion == "mover":
        destino_proyecto, seccion = lugar
        if seccion == "nueva":
            seccion = cuaderno.crear_seccion(destino_proyecto, vista["nueva_seccion"])
        # Los que ya están allí no se mueven al final: conservan su orden.
        cambian = [e["id"] for e in orden if e["id"] in ids and (proyecto, e["seccion"]) != (destino_proyecto, seccion)]
        if cambian:
            cuaderno.ubicar_ejercicios(cambian, destino_proyecto, seccion)
        return _destino(request, _proyecto_url(proyecto), hecho="lote_mover", e=_ejercicios(len(cambian)),
                        ejercicio=_nombre_lugar(cuaderno, destino_proyecto, seccion))
    if operacion == "independiente":
        cuaderno.ubicar_ejercicios(ids, None)
    elif operacion in ("incluir", "excluir"):
        cuaderno.incluir("ejercicios", ids, operacion == "incluir")
    elif operacion == "eliminar":
        cuaderno.eliminar_ejercicios(ids)
    return _destino(request, _proyecto_url(proyecto), hecho=f"lote_{operacion}", e=cantidad)


def rechazo(datos):
    """El aviso de que no cambió nada, para las páginas de herramienta desde las que se usa el menú de proyectos."""
    return _hecho(datos) if datos.get("hecho") in (CADUCADO, OTRA_APERTURA, SIN_IDENTIDAD, "conflicto") else None


def _hecho(datos):
    plantilla = HECHOS.get(datos.get("hecho", ""))
    if plantilla is None:
        return None
    n = _entero(datos.get("n")) or 0
    return plantilla.format(n=_cantidad(n), ejercicio=datos.get("ejercicio", "")[:MAX_NOMBRE],
                            e=datos.get("e", "")[:160])
