"""Contexto de navegación derivado del registro central y de la ruta activa."""

from functools import lru_cache

from django.conf import settings
from django.utils.functional import SimpleLazyObject

from actualizador import versiones

from . import catalogo, preferencias


@lru_cache(maxsize=1)
def _version():
    """Versión instalada: no cambia mientras la app corre (actualizar exige reiniciarla)."""
    try:
        return versiones.version_instalada()
    except (OSError, KeyError, ValueError):
        return ""


def navegacion(request):
    """Sidebar, breadcrumbs y relacionadas sin que cada vista los arme a mano."""
    ruta = getattr(request, "resolver_match", None)
    herramienta = catalogo.herramienta_por_ruta(ruta)
    pagina = getattr(ruta, "url_name", None)
    area_actual_id = (
        herramienta.categoria.area.id if herramienta
        else ruta.kwargs.get("area") if pagina == "area" else None
    )
    principales = tuple(area for area in catalogo.AREAS_PRINCIPALES if area.disponible)
    otros_activo = any(area.id == area_actual_id and area.disponible
                      for area in catalogo.AREAS if area not in catalogo.AREAS_PRINCIPALES)
    # El orden del enlace activo también ubica la muesca del riel de BelugaCalc.
    indices = {area.id: i for i, area in enumerate(principales, start=1)}
    indice_area = 0 if pagina == "inicio" else (
        len(principales) + 1 if otros_activo else indices.get(area_actual_id)
    )
    hermanas = catalogo.hermanas(herramienta) if herramienta else ()
    return {
        # Solo hay a dónde moverse si el área tiene más de una herramienta disponible.
        "herramientas_hermanas": hermanas if sum(len(h) for _, h in hermanas) > 1 else (),
        "areas_principales": principales,
        "otros_activo": otros_activo,
        "datos_buscador": catalogo.datos_buscador(),
        "herramienta_actual": herramienta,
        "categoria_actual": herramienta.categoria if herramienta else None,
        # Navegación por áreas de los temas homenaje: Inicio, la página de un área o su herramienta.
        "en_inicio": pagina == "inicio",
        "area_actual_id": area_actual_id,
        "indice_area": indice_area,
        "migas": catalogo.migas(herramienta),
        "version_pygebra": _version(),
        "herramientas_relacionadas": (
            catalogo.relacionadas_disponibles(herramienta) if herramienta else ()
        ),
    }


def proyecto_activo(request):
    """El proyecto del cuaderno en el que se trabaja: visible y cambiable desde cualquier página."""
    from .resoluciones import organizacion
    from .resoluciones.almacen import almacen
    from .views_resoluciones import rechazo

    # Las plantillas no reciben `request`: la ruta actual sirve para volver aquí tras una acción.
    # El árbol de destinos solo se consulta si la página dibuja un selector (y una sola vez).
    return {"proyecto_activo": organizacion.activo(), "ruta_actual": request.get_full_path(),
            "rechazo_cuaderno": rechazo(request.GET),
            # Va en cada formulario que cambia el cuaderno. Después de «activo», que ya lo abrió si se podía.
            "apertura_cuaderno": almacen().apertura(),
            "destinos_cuaderno": SimpleLazyObject(organizacion.destinos)}


def escritorio(request):
    """Señal de la app de escritorio y sus preferencias guardadas; nada en la web."""
    if not settings.DESKTOP_MODE:
        return {}
    return {"escritorio": True, "preferencias_guardadas": preferencias.leer()}
