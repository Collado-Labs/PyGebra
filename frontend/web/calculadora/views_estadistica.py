"""Hoja de la tabla de frecuencias: escribir o importar, contar e interpretar.

Todo ocurre en una ruta. ``accion`` distingue calcular, previsualizar el CSV, usar una de sus columnas,
guardar la interpretación y guardar los colores de la gráfica; estas dos pertenecen a una resolución ya archivada.
"""

import logging
from urllib.parse import urlencode

from django.http import HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .apariencia_grafica import desde_formulario
from .forms_estadistica import MAX_INTERPRETACION, CsvForm, FrecuenciasForm
from .resoluciones import registro, servicio
from .resoluciones.almacen import AlmacenNoDisponible, CuadernoLleno, EdicionPosterior, OtraApertura, almacen
from .servicios_estadistica import MAX_CSV_KB, CsvInvalido, columna_de, decodificar_csv, leer_csv, presentar_frecuencias, texto_de

LOG = logging.getLogger(__name__)

# Datos inventados para la hoja; no proceden de ninguna encuesta.
EJEMPLOS = {
    "transporte": ("Transporte (nominal)", {
        "variable": "Medio de transporte", "tipo": "nominal", "definicion": "Medio que se usa con más frecuencia para llegar a clase.",
        "datos": "Autobús\nA pie\nBicicleta\nAutobús\n\nCarro\nAutobús\nA pie\nAutobús\nBicicleta\nCarro\nA pie\n"}),
    "acuerdo": ("Acuerdo (ordinal)", {
        "variable": "Acuerdo con el horario", "tipo": "ordinal", "definicion": "Grado de acuerdo con empezar las clases a las ocho.",
        "escala": "En desacuerdo\nNeutral\nDe acuerdo\nMuy de acuerdo",
        "datos": "De acuerdo\nNeutral\nDe acuerdo\nEn desacuerdo\nMuy de acuerdo\nDe acuerdo\nNeutral\nMuy de acuerdo\n"}),
    "sueno": ("Horas de sueño (numérica)", {
        "variable": "Horas de sueño", "tipo": "numerico", "decimal": "coma", "definicion": "Horas dormidas la noche anterior.",
        "datos": "7\n6,5\n8\n7\n7,5\n6,5\n7\n8\n\n7\n"}),
}
# La hoja no dice de qué cuaderno salió su número: se vuelve a abrir la tabla en vez de reintentar con ella.
OTRA_APERTURA = ("Esta hoja se cargó antes de que el cuaderno se volviera a abrir. No se guardó nada: abre la tabla otra vez "
                 "desde Resoluciones.")
OTRA_NOTA = ("Esta tabla tiene ahora otra interpretación, guardada después de que abrieras esta hoja. No se guardó nada: "
             "compara las dos y decide cuál se queda.")
SEPARADORES = {"": None, "coma": ",", "punto_coma": ";", "tabulador": "\t", "ninguno": ""}


def _importar(datos, archivo, usar):
    """(contexto del importador, campos de la hoja que cambian). Un CSV con problemas no toca la hoja."""
    csv = {"error": "", "avisos": [], "lectura": None, "usada": None}
    cambios = {}
    try:
        if archivo is not None:
            datos["csv"] = ""
            datos["csv"], aviso = decodificar_csv(archivo.read(MAX_CSV_KB * 1024 + 1))
            csv["avisos"] = [aviso] if aviso else []
        if not datos.get("csv", "").strip():
            raise CsvInvalido("Elige un archivo CSV y pulsa «Previsualizar».")
        lector = CsvForm(datos)
        if not lector.is_valid():
            raise CsvInvalido("Revisa las opciones del importador.")
        opciones = lector.cleaned_data
        lectura = csv["lectura"] = leer_csv(
            opciones["csv"].replace("\r\n", "\n"), SEPARADORES[opciones["separador"]], opciones["encabezado"] != "no")
        if usar and archivo is None:
            elegida = opciones["columna"]
            if elegida is None or elegida >= len(lectura["columnas"]):
                raise CsvInvalido("Elige una columna de la vista previa.")
            columna = csv["usada"] = columna_de(lectura, elegida)
            cambios["datos"] = texto_de(columna["celdas"])
            # No se pisa un nombre escrito a mano; sí el que puso la aplicación, venga del archivo que venga.
            if datos.get("variable", "").strip() in {"", datos.get("sugerido", "").strip()}:
                cambios["variable"] = datos["sugerido"] = columna["nombre"]
    except CsvInvalido as error:
        csv["error"] = str(error)
    csv["abierto"] = csv["usada"] is None or bool(csv["error"])
    return csv, cambios


def _partida(request):
    """La huella de la nota de la que partió el texto enviado. Sin ella no coincide con ninguna: se pregunta antes de sustituir."""
    return request.POST.get("partida") or "ninguna"


def _archivar(request, identificador, marca, cambios, partida=None):
    """Cambia una tabla ya archivada si la hoja es de esta apertura del cuaderno; False si ya no es esa ficha."""
    cuaderno = almacen()
    with cuaderno.transaccion():
        cuaderno.exigir_apertura(request.POST.get("apertura"))
        return cuaderno.editar_resultado(int(identificador), "tabla-frecuencias", cambios, marca=marca, partida=partida)


def _repintar_colores(request, identificador, marca, borrador):
    """La hoja tras guardar los colores sin JavaScript; None si no se puede asegurar que sea la ficha
    desde la que se envió.

    La ficha y su aviso se leen por número, y otra ventana puede reemplazarla entre una lectura y otra.
    Por eso la marca se confirma al final, con la página ya construida: una marca no vuelve, así que si
    sigue siendo la enviada todo lo leído era de esa ficha y todas las acciones la llevan. Si el
    reemplazo llega después, cada acción la rechaza.
    """
    abierta = servicio.abrir(identificador, request.resolver_match)
    if abierta["estado"] != "abierta" or abierta["documento"].get("instancia", marca) != marca:
        return None
    hoja = _hoja(request, FrecuenciasForm(), borrador=borrador, colores="1")
    aviso = servicio.reabrir(abierta, registro.adaptador(request.resolver_match), hoja.context_data)
    if borrador != hoja.context_data.get("interpretacion"):
        hoja.context_data["partida"] = _partida(request)  # el cuadro no muestra la nota recién leída, sino lo escrito sobre otra
    hoja.context_data["resolucion_cuaderno"] = aviso
    pagina = hoja.render().content
    if aviso.get("marca") != marca or almacen().marca(int(identificador)) != marca:
        return None
    # Una respuesta corriente: el middleware del cuaderno no debe volver a abrir ni a guardar nada.
    return HttpResponse(pagina)


def _guardar_apariencia(request):
    """Los colores de una tabla ya archivada: no toca lo contado. A ``fetch`` le basta saber si quedó.

    Sin JavaScript llega el formulario entero: la interpretación a medio escribir vuelve a la pantalla
    tal como estaba y solo se archiva cuando la persona la guarda.
    """
    identificador, marca = request.POST.get("resolucion", ""), request.POST.get("marca", "")
    error, solo_texto = "La resolución ya no está en el cuaderno.", False
    if identificador.isdecimal() and len(identificador) <= 18:
        try:
            if _archivar(request, identificador, marca, {"apariencia": desde_formulario(request.POST)}):
                error = ""
            else:
                identificador = marca = ""  # ese número puede ser hoy de otra ficha: ni se enlaza ni se reintenta
        except OtraApertura:
            error, solo_texto = OTRA_APERTURA, True
            identificador = marca = ""
        except (AlmacenNoDisponible, CuadernoLleno):
            error = "El cuaderno no está disponible en este momento."
    else:
        identificador = marca = ""
    if request.headers.get("X-Requested-With") == "fetch":
        return HttpResponse(error, status=409 if error else 204, content_type="text/plain; charset=utf-8")
    borrador = request.POST.get("interpretacion", "").replace("\r\n", "\n")
    if error:
        error = f"No se pudieron aplicar los colores. {error} Tu texto sigue aquí."
    else:
        try:
            if respuesta := _repintar_colores(request, identificador, marca, borrador):
                return respuesta
        except Exception:
            LOG.exception("La resolución %s no se pudo volver a mostrar.", identificador)
        # Solo el texto: sin número que se pueda reutilizar, sin enlaces y sin acciones sobre la ficha.
        identificador, marca, solo_texto = "", "", True
        error = ("No se vuelve a mostrar la tabla: su ficha se eliminó o no se pudo abrir. "
                 "Tu texto sigue aquí; cópialo si lo necesitas.")
    return _hoja(request, FrecuenciasForm(), interpretacion_pendiente={
        "error": error, "texto": borrador, "id": identificador, "marca": marca, "solo_texto": solo_texto, "partida": _partida(request)})


def _interpretar(request):
    """Guarda el texto en la resolución ya archivada; si no se puede, lo devuelve para no perderlo.

    Si la nota guardada ya no es la que leyó la persona, vuelven las dos. «Reemplazar» envía en ``reemplaza`` la que
    enseñó esa página: si entretanto llegó otra más, se vuelve a preguntar.
    """
    # Se archiva recortado; si se rechaza, vuelve a la pantalla tal como se escribió.
    escrito = request.POST.get("interpretacion", "").replace("\r\n", "\n")
    texto = escrito.strip()
    identificador, marca = request.POST.get("resolucion", ""), request.POST.get("marca", "")
    error, solo_texto, guardada = "", False, None
    # SQLite guarda enteros de 64 bits: un número más largo no es de ninguna resolución.
    if not (identificador.isdecimal() and len(identificador) <= 18):
        identificador = ""
        error = "Falta la resolución a la que pertenece este texto."
    elif len(texto) > MAX_INTERPRETACION:
        error = f"La interpretación tiene {len(texto)} caracteres y se admiten hasta {MAX_INTERPRETACION}."
    else:
        try:
            if _archivar(request, identificador, marca, {"interpretacion": texto},
                         {"interpretacion": request.POST.get("reemplaza") or _partida(request)}):
                if request.POST.get("seguir") == "pdf":
                    return redirect(f"{reverse('calculadora:exportar')}?{urlencode({'resolucion': identificador, 'marca': marca})}")
                return redirect(f"{request.path}?resolucion={identificador}&interpretada=1#interpretacion")
            error = "La resolución ya no está en el cuaderno. Copia tu texto y vuelve a crear la tabla."
            identificador = marca = ""  # ese número puede ser hoy de otra ficha: ni se enlaza ni se reintenta
        except EdicionPosterior as posterior:
            error, guardada = OTRA_NOTA, posterior.actual
        except OtraApertura:
            error, solo_texto = f"{OTRA_APERTURA} Tu texto sigue aquí; cópialo si lo necesitas.", True
            identificador = marca = ""
        except (AlmacenNoDisponible, CuadernoLleno):
            error = "El cuaderno no está disponible en este momento. Tu texto sigue aquí: vuelve a intentarlo."
    return _hoja(request, FrecuenciasForm(), interpretacion_pendiente={
        "error": error, "texto": escrito, "id": identificador, "marca": marca, "solo_texto": solo_texto, "partida": _partida(request),
        "conflicto": guardada is not None, "guardada": guardada, "al_pdf": request.POST.get("seguir") == "pdf"})


def _hoja(request, form, *, csv=None, datos=None, sugerido="", **contexto):
    lector = CsvForm(initial={"encabezado": "si", "sugerido": sugerido} if datos is None else {
        clave: datos.get(clave, "") for clave in ("csv", "separador", "columna", "sugerido")} | {"encabezado": datos.get("encabezado") or "si"})
    return TemplateResponse(request, "calculadora/modules/estadistica/index.html", {
        "form": form, "lector": lector, "csv": csv, "resultado": None, "max_interpretacion": MAX_INTERPRETACION, "borrador": None,
        "ejemplos": [(clave, rotulo) for clave, (rotulo, _) in EJEMPLOS.items()], **contexto})


@require_http_methods(["GET", "POST"])
def tabla_frecuencias(request):
    if request.method == "GET":
        _, inicial = EJEMPLOS.get(request.GET.get("ejemplo"), ("", {}))
        return _hoja(request, FrecuenciasForm(initial={"decimal": "punto"} | inicial), sugerido=inicial.get("variable", ""),
                     interpretada="interpretada" in request.GET)
    accion = request.POST.get("accion", "calcular")
    # Los botones de color envían el formulario de la interpretación, así que se reconocen antes.
    if {"aplicar", "quitar", "restaurar"} & request.POST.keys():
        return _guardar_apariencia(request)
    if accion == "interpretar":
        return _interpretar(request)
    datos, archivo = request.POST.copy(), request.FILES.get("archivo")
    if archivo is not None or accion in ("previsualizar", "usar"):
        # Un archivo recién elegido se revisa siempre antes de contar: nunca se ignora en silencio.
        csv, cambios = _importar(datos, archivo, accion == "usar")
        return _hoja(request, FrecuenciasForm(initial=datos.dict() | cambios), csv=csv, datos=datos)
    form, resultado = FrecuenciasForm(datos), None
    if form.is_valid():
        try:
            resultado = presentar_frecuencias(form.cleaned_data)
        except ValueError as error:
            form.add_error("datos", str(error).replace("Celda ", "Observación ", 1))
    return _hoja(request, form, datos=datos, resultado=resultado, interpretacion="")
