"""«Exportar PDF»: una página para el proyecto, la selección del cuaderno o una resolución (docs/exportacion.md).

La página propone las opciones y muestra el PDF real en su visor. Con JavaScript, ``exportar.js`` pide la
composición a ``componer`` cada vez que cambian las opciones y consulta ``estado`` hasta que el PDF está; sin
JavaScript, el formulario vuelve a esta página, que compone y espera. El PDF de la vista previa, la descarga y
el archivo guardado son los mismos bytes (un trabajo por huella). Nada de esto modifica el cuaderno.
"""

import secrets
import threading

from django.http import FileResponse, Http404, JsonResponse
from django.template.response import TemplateResponse
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_GET, require_POST

from . import catalogo
from .exportacion import escritorio, fuente, servicio, trabajos
from .exportacion.motor import MotorNoDisponible
from .forms_exportacion import DESCRIPCIONES, ExportarForm, datos_iniciales
from .resoluciones.almacen import AlmacenExplicado, AlmacenNoDisponible, almacen
from .resoluciones.servicio import NO_DISPONIBLE

ESPERA_SIN_JS = 150
FICHA_REEMPLAZADA = ("Alguna ficha de la página desde la que exportas ya no está en el cuaderno: se eliminó, y su número "
                     "puede pertenecer ahora a otra. No se compuso nada. Abre la ficha que quieras desde el cuaderno.")
# Autor e institución de la última exportación, solo mientras la app sigue abierta (WebView2 es privado).
_RECORDADAS, _CANDADO = {}, threading.Lock()


def _alcance(datos):
    """(alcance, identificador, ids) de la consulta: ?proyecto=, ?resolucion= o ?ids=…&ids=…"""
    def entero(valor):
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None

    if entero(datos.get("proyecto")):
        return "proyecto", entero(datos.get("proyecto")), ()
    if entero(datos.get("resolucion")):
        return "resolucion", entero(datos.get("resolucion")), ()
    ids = tuple(i for i in (entero(v.partition(":")[0]) for v in datos.getlist("ids")) if i)
    if ids:
        return "seleccion", None, ids
    raise Http404("Elige un proyecto o resoluciones para exportar.")


def _consulta_alcance(alcance, identificador, datos):
    if alcance == "proyecto":
        return {"proyecto": identificador}
    if alcance == "resolucion":
        return {"resolucion": identificador}
    return {"ids": datos.getlist("ids")}  # con su marca, si la traían


def _reemplazada(datos, alcance, identificador):
    """Solo las salidas que dicen qué ficha esperan («marca» o «ids=número:marca»); las demás direcciones no cambian."""
    esperadas = []
    if alcance == "resolucion" and "marca" in datos:
        esperadas = [(identificador, datos["marca"])]
    elif alcance == "seleccion":
        esperadas = [(numero, marca) for numero, separador, marca in (v.partition(":") for v in datos.getlist("ids")) if separador]
    return any(almacen().marca(numero) != marca for numero, marca in esperadas)


def _cifras(arbol):
    ejercicios = [e for g in arbol["grupos"] for e in g["ejercicios"]]
    return {"ejercicios": sum(1 for e in ejercicios if not e.get("sin_encabezado")),
            "resoluciones": sum(len(e["resoluciones"]) for e in ejercicios)}


def _migas(alcance, arbol):
    migas = [catalogo.Miga("Inicio", reverse("calculadora:inicio")), catalogo.Miga("Resoluciones", reverse("calculadora:resoluciones"))]
    if alcance == "proyecto":
        migas.append(catalogo.Miga(arbol["titulo"], reverse("calculadora:proyecto", args=[arbol["id"]])))
    return tuple(migas) + (catalogo.Miga("Exportar PDF", actual=True),)


def _volver(alcance, arbol):
    if alcance == "proyecto":
        return reverse("calculadora:proyecto", args=[arbol["id"]]) + "#borrador-titulo"
    return reverse("calculadora:resoluciones")


def _recordar(form):
    with _CANDADO:
        _RECORDADAS.update({clave: form.cleaned_data[clave] for clave in ("autor", "institucion")})


def _respuesta(trabajo, preparado=None):
    datos = trabajo.resumen()
    huella = trabajo.huella
    datos.update(pdf=reverse("calculadora:exportar-documento", args=[huella]),
                 descarga=reverse("calculadora:exportar-documento", args=[huella]) + "?descargar=1",
                 estado_url=reverse("calculadora:exportar-estado", args=[huella]),
                 cancelar=reverse("calculadora:exportar-cancelar", args=[huella]),
                 guardar=reverse("calculadora:exportar-guardar", args=[huella]))
    if preparado is not None:
        datos["avisos"] = preparado.avisos
    return datos


@require_GET
def exportar(request):
    try:
        alcance, identificador, ids = _alcance(request.GET)
    except Http404:
        # Sin nada elegido (un enlace guardado, la dirección escrita a mano): se explica de dónde se exporta.
        return TemplateResponse(request, "calculadora/pages/exportar.html", {
            "sin_alcance": True, "volver": reverse("calculadora:resoluciones"),
            "migas": _migas(None, None)})
    contexto = {"alcance": alcance, "escritorio": escritorio.disponible(), "descripciones": DESCRIPCIONES,
                "canal": f"pagina-{secrets.token_hex(8)}", "consulta": _consulta_alcance(alcance, identificador, request.GET)}
    if "marca" in request.GET:
        contexto["consulta"]["marca"] = request.GET["marca"]  # viaja con el formulario a «componer»
    try:
        # Se comprueba después de leer: una marca no vuelve, así que lo leído es de esa ficha.
        arbol, error_lectura = None, None
        try:
            arbol = servicio.arbol(alcance, identificador, ids)
        except fuente.SinContenido as error:
            error_lectura = error
        if _reemplazada(request.GET, alcance, identificador):
            contexto["reemplazada"] = FICHA_REEMPLAZADA
            return TemplateResponse(request, "calculadora/pages/exportar.html", contexto, status=409)
        if error_lectura:
            raise Http404(str(error_lectura)) from error_lectura
    except AlmacenNoDisponible as error:
        contexto["no_disponible"] = str(error) if isinstance(error, AlmacenExplicado) else NO_DISPONIBLE
        return TemplateResponse(request, "calculadora/pages/exportar.html", contexto, status=503)
    with _CANDADO:
        recordadas = dict(_RECORDADAS)
    componer = request.GET.get("componer") == "1"
    form = ExportarForm(request.GET if componer else None, initial=datos_iniciales(alcance, arbol["titulo"], recordadas))
    cifras = _cifras(arbol)
    contexto.update(form=form, arbol=arbol, cifras=cifras, vacio=cifras["ejercicios"] == 0 and cifras["resoluciones"] == 0,
                    migas=_migas(alcance, arbol), volver=_volver(alcance, arbol), titulo_alcance=arbol["titulo"])
    if componer and form.is_valid() and not contexto["vacio"]:
        # Sin JavaScript: se compone aquí y se espera; la página vuelve con el PDF o con el error.
        _recordar(form)
        try:
            trabajo, preparado = servicio.exportar("sin-js", arbol, form.opciones(arbol["titulo"], fuente.hoy()))
        except MotorNoDisponible as error:
            contexto["error"] = str(error)
        else:
            trabajo.terminado.wait(ESPERA_SIN_JS)
            contexto["trabajo"] = _respuesta(trabajo, preparado)
    return TemplateResponse(request, "calculadora/pages/exportar.html", contexto)


@require_POST
def componer(request):
    """Inicia (o reutiliza) la composición de las opciones enviadas; responde en el acto con su estado."""
    alcance, identificador, ids = _alcance(request.POST)
    form = ExportarForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"estado": "invalido", "errores": form.errors.get_json_data()}, status=400)
    try:
        arbol = servicio.arbol(alcance, identificador, ids)
        if _reemplazada(request.POST, alcance, identificador):
            return JsonResponse({"estado": "error", "motivo": FICHA_REEMPLAZADA, "error": FICHA_REEMPLAZADA}, status=409)
        _recordar(form)
        canal = (request.POST.get("canal") or "anonimo")[:64]
        trabajo, preparado = servicio.exportar(canal, arbol, form.opciones(arbol["titulo"], fuente.hoy()))
    except fuente.SinContenido as error:
        return JsonResponse({"estado": "error", "error": str(error)}, status=404)
    except AlmacenNoDisponible:
        return JsonResponse({"estado": "error", "error": NO_DISPONIBLE}, status=503)
    except MotorNoDisponible as error:
        return JsonResponse({"estado": "error", "error": str(error)}, status=500)
    return JsonResponse(_respuesta(trabajo, preparado))


def _trabajo(huella):
    trabajo = trabajos.obtener(huella)
    if trabajo is None:
        raise Http404("Ese documento ya no está disponible: vuelve a componerlo.")
    return trabajo


@require_GET
def estado(request, huella):
    trabajo = trabajos.obtener(huella)
    if trabajo is None:
        return JsonResponse({"estado": "desconocido"}, status=404)
    return JsonResponse(_respuesta(trabajo))


@require_POST
def cancelar(request, huella):
    trabajo = trabajos.cancelar(huella)
    return JsonResponse({"estado": trabajo.estado if trabajo else "desconocido"})


@require_GET
@xframe_options_sameorigin
def documento(request, huella):
    """El PDF compuesto: en línea para el visor de la vista previa o, con ?descargar=1, como archivo."""
    trabajo = _trabajo(huella)
    if trabajo.estado != "listo" or not trabajo.pdf.exists():
        raise Http404("El documento todavía no está listo.")
    respuesta = FileResponse(open(trabajo.pdf, "rb"), content_type="application/pdf",
                             as_attachment=request.GET.get("descargar") == "1", filename=trabajo.nombre_archivo)
    respuesta["Cache-Control"] = "no-store"
    return respuesta


@require_POST
def guardar(request, huella):
    """Escritorio: «Guardar como» nativo y copia atómica de los mismos bytes que muestra la vista previa."""
    if not escritorio.disponible():
        return JsonResponse({"estado": "error", "error": "Guardar como solo está en la app de escritorio; usa Descargar."}, status=400)
    trabajo = _trabajo(huella)
    if trabajo.estado != "listo":
        return JsonResponse({"estado": "error", "error": "El documento todavía no está listo."}, status=409)
    destino = escritorio.elegir_destino(trabajo.nombre_archivo)
    if destino is None:
        return JsonResponse({"estado": "cancelado"})
    try:
        trabajos.guardar(trabajo, destino)
    except OSError as error:
        return JsonResponse({"estado": "error", "error": _motivo_escritura(error), "ruta": str(destino)})
    return JsonResponse({"estado": "guardado", "ruta": str(destino), "nombre": destino.name,
                         "paginas": trabajo.paginas, "bytes": trabajo.bytes, "indice": len(trabajo.guardados) - 1})


def _motivo_escritura(error):
    if isinstance(error, PermissionError):
        return "Windows no permite escribir en esa carpeta o el archivo está abierto en otro programa. La vista previa sigue lista: elige otra ubicación."
    return f"No se pudo escribir el archivo ({error.strerror or error}). La vista previa sigue lista: elige otra ubicación."


def _guardado(request, huella):
    trabajo = _trabajo(huella)
    try:
        return trabajo.guardados[int(request.POST.get("indice", "-1"))]
    except (ValueError, IndexError) as error:
        raise Http404("Ese archivo no se guardó en esta sesión.") from error


@require_POST
def abrir(request, huella):
    if not escritorio.disponible():
        raise Http404()
    escritorio.abrir(_guardado(request, huella))
    return JsonResponse({"estado": "abierto"})


@require_POST
def carpeta(request, huella):
    if not escritorio.disponible():
        raise Http404()
    escritorio.mostrar(_guardado(request, huella))
    return JsonResponse({"estado": "mostrado"})
