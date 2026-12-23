"""Guardar una resolución recién calculada y prepararla para volver a abrirla.

Las dos funciones públicas reciben el contexto que la vista de la herramienta ya armó;
no calculan nada. Un fallo del cuaderno nunca impide mostrar el resultado.
"""

import logging
import re
import uuid
from contextlib import nullcontext

from django.http import QueryDict
from django.urls import NoReverseMatch, reverse

from .. import catalogo
from . import contrato, registro
from .almacen import AlmacenFuturo, AlmacenNoDisponible, CuadernoLleno, ahora, almacen


LOG = logging.getLogger(__name__)
# Como en Operaciones: varias expresiones de un mismo campo se separan por línea o por «;».
_SEPARADORES = re.compile(r"[;\r\n]")
NO_DISPONIBLE = "El cuaderno no está disponible en este momento; este resultado no se guardó. Tus resoluciones anteriores siguen a salvo."
SIN_CONFIRMAR = "El cuaderno no está disponible en este momento y no se pudo confirmar la ficha de esta tabla."


def url_reabrir(ruta, identificador):
    try:
        return f"{reverse(f'calculadora:{ruta}')}?resolucion={identificador}#resultado"
    except NoReverseMatch:
        return None


def nombre_por_defecto(herramienta, entrada):
    """«Herramienta · lo que se escribió»: la función, la expresión, el número o el tamaño."""
    def valor(clave):
        return " ".join((entrada.get(clave) or [""])[0].split())

    detalle = ""
    if valor("funcion"):
        detalle = f"f(x) = {valor('funcion')}"
    elif valor("expresion"):
        # Expresiones múltiples (en varios campos o en líneas y «;» de uno): la primera y cuántas más.
        campos = sorted(c for c in entrada if c == "expresion" or c.startswith("expresion_"))
        expresiones = [t.strip() for c in campos for t in _SEPARADORES.split((entrada[c] or [""])[0]) if t.strip()]
        detalle = " ".join(expresiones[0].split()) + (f" (+{len(expresiones) - 1})" if len(expresiones) > 1 else "")
    elif valor("sistema") and valor("tipo_entrada") != "matriz":
        detalle = valor("sistema")
    elif valor("numero"):
        detalle = valor("numero")
    elif valor("variable"):
        detalle = registro.abreviar_en_medio(valor("variable"), max(20, 79 - len(herramienta) - 3))
    elif valor("orden"):
        detalle = f"{valor('orden')}×{valor('orden')}"
    else:
        filas, columnas = (valor("filas"), valor("columnas")) if valor("filas") else (valor("ecuaciones"), valor("variables"))
        if filas and columnas:
            detalle = f"{filas}×{columnas}"
    nombre = f"{herramienta} · {detalle}" if detalle else herramienta
    return nombre if len(nombre) <= 80 else nombre[:79] + "…"


def _aviso(identificador, estado, marca=None, **extra):
    """Lo que necesita el aviso de la página: la ficha, dónde se usa y a qué ejercicios añadirla.

    ``marca`` es la de la ficha de la que salió una página con texto de la persona: otra ventana puede
    borrarla y dar su número a una nueva. Se confirma al final, ya leído todo (una marca no vuelve); si
    no es la misma, o no se puede leer, el aviso no lleva número ni acciones.
    """
    from . import organizacion

    datos = {"estado": estado, "id": identificador, **extra}
    try:
        cuaderno = almacen()
        ficha = cuaderno.obtener(identificador, documento=False) if identificador else None
        ejercicios, proyectos = cuaderno.ejercicios(), cuaderno.proyectos()
        referencias = cuaderno.referencias(resoluciones=[identificador]) if ficha else []
        _, activo = cuaderno.activo()
        if marca is not None and cuaderno.marca(identificador) != marca:
            return {"estado": "inexistente"}
    except AlmacenNoDisponible:
        return datos if marca is None else {"estado": "no_disponible", "motivo": SIN_CONFIRMAR}
    if ficha:
        nombres = {p["id"]: p["nombre"] for p in proyectos}
        lugares = [e for e in ejercicios if e["id"] in {r["ejercicio"] for r in referencias}]
        datos.update(nombre=ficha["nombre"], resumen=ficha["resumen"], marca=marca,
                     creado=ficha["creado"], fecha=organizacion.fecha(ficha["creado"]),
                     ubicaciones=[e | {"corta": organizacion.corta(e), "etiqueta": organizacion.etiqueta(e),
                                       "proyecto_nombre": nombres.get(e["proyecto"])} for e in lugares],
                     en_activo=any(e["id"] == activo for e in lugares))
    datos["disponible"] = True  # el cuaderno respondió: se puede elegir un destino
    return datos


def guardar(request, adaptador, contexto):
    """Guarda la resolución válida de un POST; devuelve el aviso o None si no hubo resultado."""
    if not adaptador.es_valida(contexto):
        return None
    herramienta = catalogo.herramienta_por_ruta(request.resolver_match)
    ruta = registro.ruta_canonica(request.resolver_match)
    entrada = contrato.entrada_de(request.POST)
    if adaptador.entrada is not None:
        entrada = adaptador.entrada(contexto, entrada)
    nombre = nombre_por_defecto(adaptador.nombre or herramienta.nombre, entrada)
    marca = None
    try:
        grafica = adaptador.graficar(contexto)
        if adaptador.grafica is not None:
            contexto["grafica_calculo"] = grafica
        doc = contrato.documento(
            herramienta=herramienta.id, nombre_herramienta=herramienta.nombre, ruta=ruta, esquema=adaptador.esquema,
            entrada=entrada, resultado=adaptador.datos(contexto),
            creado=ahora(), resumen=adaptador.resumir(contexto), grafica=grafica,
        )
        if adaptador.editables:
            # Identidad de esta alta, no de sus datos: solo se guarda si la ficha es nueva.
            doc["instancia"] = uuid.uuid4().hex
        cuaderno = almacen()
        # Con texto de la persona, el alta (o el reencuentro), la identidad de la ficha y su texto se leen
        # en una sola escritura: el número no puede pasar a otra ficha entre medias.
        with cuaderno.transaccion() if adaptador.editables else nullcontext():
            identificador, nueva = cuaderno.guardar(
                huella=contrato.huella(herramienta.id, adaptador.esquema, entrada, adaptador.ignorar, ruta=ruta),
                huella_anterior=contrato.huella(herramienta.id, adaptador.esquema, entrada, adaptador.ignorar),
                ignorar=adaptador.ignorar,
                ruta=ruta, herramienta=herramienta.id, nombre=nombre, documento=contrato.serializar(doc),
            )
            if adaptador.editables:
                marca = cuaderno.marca(identificador)
                if not nueva:
                    # Lo que la persona escribió sobre este mismo resultado se conserva y se muestra.
                    guardado = contrato.leer(cuaderno.obtener(identificador)[1])["resultado"]
                    contexto.update({clave: contrato.decodificar(guardado.get(clave)) for clave in adaptador.editables})
    except contrato.NoCodificable:
        LOG.exception("La resolución de %s no se pudo codificar.", ruta)
        return {"estado": "no_guardada", "motivo": "Esta resolución todavía no se puede guardar en el cuaderno."}
    except (contrato.DocumentoInvalido, contrato.DocumentoFuturo):
        return {"estado": "no_guardada", "motivo": "La ficha que ya guardaba este resultado no se puede leer; no se cambió."}
    except CuadernoLleno as error:
        return {"estado": "no_guardada", "motivo": str(error)}
    except AlmacenNoDisponible as error:
        LOG.warning("El cuaderno no estaba disponible al guardar: %s", error)
        return {"estado": "no_guardada", "motivo": NO_DISPONIBLE}
    return _aviso(identificador, "guardada" if nueva else "existente", marca, url=url_reabrir(ruta, identificador))


def leer(ficha, texto):
    """Lectura histórica de un documento guardado, sin recalcular: ``(estado, documento, resultado)``.

    ``estado`` es "abierta" (resultado en la forma actual, con su significado histórico), "antiguo"
    (un esquema que esta versión no sabe mostrar), "sin_herramienta" (la ruta ya no está registrada),
    "futuro" o "danado". La reapertura y la exportación a PDF comparten esta lectura.
    """
    try:
        doc = contrato.leer(texto)
    except contrato.DocumentoFuturo:
        return "futuro", None, None
    except contrato.DocumentoInvalido:
        return "danado", None, None
    if doc["herramienta"]["ruta"] != ficha["ruta"]:
        # La identidad guardada dentro del documento no es la de su ficha: no se presenta como si lo fuera.
        return "danado", None, None
    adaptador = registro.ADAPTADORES.get(ficha["ruta"])
    if adaptador is None:
        return "sin_herramienta", doc, None
    esquema = doc["herramienta"]["esquema"]
    if not adaptador.lee(esquema):
        return "antiguo", doc, None
    try:
        return "abierta", doc, adaptador.actualizar(contrato.decodificar(doc["resultado"]), esquema)
    except (ValueError, TypeError, ZeroDivisionError, ArithmeticError):
        return "danado", doc, None


def abrir(valor, resolver_match):
    """Lee la resolución pedida en ?resolucion=… sin decidir todavía cómo mostrarla."""
    con_texto = getattr(registro.adaptador(resolver_match), "editables", ())
    try:
        identificador = int(valor)
        cuaderno = almacen()
        # Con texto de la persona, la marca es la del documento leído, no la que tenga después su número.
        with cuaderno.transaccion() if con_texto else nullcontext():
            encontrado = cuaderno.obtener(identificador)
            marca = cuaderno.marca(identificador) if con_texto else None
    except ValueError:
        return {"estado": "inexistente"}
    except AlmacenNoDisponible as error:
        return {"estado": "no_disponible", "motivo": str(error) if isinstance(error, AlmacenFuturo) else NO_DISPONIBLE}
    if encontrado is None:
        return {"estado": "inexistente"}
    ficha, texto = encontrado
    abierta = {"id": identificador, "ficha": ficha, "marca": marca}
    ruta = registro.ruta_canonica(resolver_match)
    if ficha["ruta"] != ruta:
        return abierta | {"estado": "otra_ruta", "url": url_reabrir(ficha["ruta"], identificador)}
    estado, doc, resultado = leer(ficha, texto)
    if doc is None:
        return abierta | {"estado": estado}
    datos = QueryDict(mutable=True)
    for clave, valores in doc["entrada"].items():
        datos.setlist(clave, valores)
    abierta.update(datos=datos, documento=doc)
    if estado == "abierta":
        abierta["resultado"] = resultado
    return abierta | {"estado": estado}


def reabrir(abierta, adaptador, contexto):
    """Sustituye en el contexto de la vista (GET, sin cálculo) el formulario y el resultado guardados."""
    datos = abierta.get("datos")
    if datos is not None:
        try:
            contexto["form"] = adaptador.formulario(contexto["form"], datos, abierta.get("resultado") or {})
        except (KeyError, TypeError, ValueError):
            LOG.warning("No se pudo reconstruir el formulario de la resolución %s.", abierta.get("id"), exc_info=True)
    if abierta["estado"] == "abierta":
        contexto.update(abierta["resultado"])
        if adaptador.grafica is not None:
            contexto["grafica_calculo"] = contrato.grafica_archivada(abierta["documento"])
            contexto["grafica_historica"] = True
    if "ficha" not in abierta:
        return {"estado": abierta["estado"], "motivo": abierta.get("motivo")}
    # Recién añadida desde el aviso de un cálculo: no es una consulta histórica («Desde tu cuaderno»).
    estado = "anadida" if abierta["estado"] == "abierta" and abierta.get("tras") == "anadida" else abierta["estado"]
    aviso = _aviso(abierta["id"], estado, abierta["marca"], url=abierta.get("url"), motivo=abierta.get("motivo"))
    if aviso["estado"] == "anadida":
        aviso["anadida_a"] = next((u for u in aviso.get("ubicaciones", ()) if str(u["id"]) == abierta.get("en")), None)
    return aviso

