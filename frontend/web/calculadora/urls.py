"""Rutas de la calculadora web."""

from django.urls import include, path

from . import views
from .calculo.urls import urlpatterns as rutas_calculo
from .views_raices import (cerrados_ruta_antigua, explorar_funcion, newton_raphson_ruta_antigua, resolver_biseccion,
                           resolver_newton_raphson, resolver_regla_falsa, resolver_secante)
from .views_conjuntos import relaciones_conjuntos, cardinalidades_conjuntos
from .views_independencia import independencia_lineal
from .urls_edo import urlpatterns as rutas_edo
from .urls_estadistica import urlpatterns as rutas_estadistica
from .views_iterativos import metodos_iterativos
from . import views_exportacion
from .views_resoluciones import proyecto, resoluciones, seleccion
from .urls_analisis_vectorial import urlpatterns as rutas_analisis_vectorial


app_name = "calculadora"


urlpatterns = [
    path("calculo/", include(rutas_calculo)),
    path("ecuaciones-diferenciales/", include(rutas_edo)),
    path("estadistica/", include(rutas_estadistica)),
    path("metodos-numericos/metodos-iterativos/", metodos_iterativos, name="metodos-iterativos"),
    # Métodos abiertos: una herramienta con un método por ruta; la gráfica de Newton añade f′(x).
    path("metodos-numericos/metodos-abiertos/newton-raphson/", resolver_newton_raphson, name="newton-raphson"),
    path("metodos-numericos/metodos-abiertos/newton-raphson/grafica/", explorar_funcion, {"derivar": True}, name="newton-raphson-grafica"),
    path("metodos-numericos/metodos-abiertos/secante/", resolver_secante, name="secante"),
    path("metodos-numericos/metodos-abiertos/secante/grafica/", explorar_funcion, name="secante-grafica"),
    # Compatibilidad: Newton-Raphson era una herramienta aparte (GET 301 con la consulta, POST 308).
    path("metodos-numericos/newton-raphson/", newton_raphson_ruta_antigua, name="newton-raphson-antigua"),
    path("metodos-numericos/newton-raphson/grafica/", newton_raphson_ruta_antigua, {"grafica": True}),
    path("analisis-vectorial/", include(rutas_analisis_vectorial)),
    path("conjuntos/relaciones/", relaciones_conjuntos, name="relaciones-conjuntos"),
    path("conjuntos/cardinalidad/", cardinalidades_conjuntos, name="cardinalidades-conjuntos"),
    # Métodos cerrados: Bisección y Regla falsa en una herramienta, un método por ruta.
    path("metodos-numericos/metodos-cerrados/biseccion/", resolver_biseccion, name="biseccion"),
    path("metodos-numericos/metodos-cerrados/biseccion/grafica/", explorar_funcion, name="biseccion-grafica"),
    path("metodos-numericos/metodos-cerrados/regla-falsa/", resolver_regla_falsa, name="regla-falsa"),
    path("metodos-numericos/metodos-cerrados/regla-falsa/grafica/", explorar_funcion, name="regla-falsa-grafica"),
    # Compatibilidad: cada método cerrado era una herramienta aparte (GET 301 con la consulta, POST 308).
    path("metodos-numericos/biseccion/", cerrados_ruta_antigua, {"destino": "biseccion"}),
    path("metodos-numericos/biseccion/grafica/", cerrados_ruta_antigua, {"destino": "biseccion-grafica"}),
    path("metodos-numericos/regla-falsa/", cerrados_ruta_antigua, {"destino": "regla-falsa"}),
    path("metodos-numericos/regla-falsa/grafica/", cerrados_ruta_antigua, {"destino": "regla-falsa-grafica"}),
    path("", views.inicio, name="inicio"),
    path("areas/<slug:area>/", views.area, name="area"),
    path("matrices/reduccion/", views.sistemas, name="reduccion-filas"),
    # Compatibilidad: GET redirige; POST raíz reutiliza la vista y slugs preservan el cuerpo.
    path("sistemas/", views.sistemas_ruta_antigua, name="sistemas"),
    path("sistemas/<slug:herramienta>/", views.sistemas_ruta_antigua, name="sistemas-antigua"),
    # Compatibilidad: Operaciones con vectores es ahora Operaciones (GET 301 con contexto de
    # vectores; el POST antiguo se traduce a la expresión equivalente y se calcula aquí mismo).
    path("vectores/operaciones/", views.operaciones_vectores_ruta_antigua, name="operaciones-vectores"),
    path("vectores/independencia/", independencia_lineal, name="independencia-lineal"),
    path("matrices/operaciones/", views.operaciones_matrices, name="operaciones-matrices"),
    # Compatibilidad: Expresiones matriciales es ahora Operaciones con matrices (GET 301, POST 308).
    path("matrices/expresiones/", views.expresiones_ruta_antigua, name="expresiones-matriciales"),
    path("matrices/ecuaciones/", views.ecuaciones_matriciales, name="ecuaciones-matriciales"),
    path("matrices/inversa/", views.matriz_inversa, name="matriz-inversa"),
    path("matrices/determinantes/", views.determinantes, name="determinantes"),
    path("bases/conversion/", views.conversion_bases, name="conversion-bases"),
    path("romanos/conversion/", views.conversion_romanos, name="conversion-romanos"),
    # Cuaderno de resoluciones: cada resultado válido se guarda solo y se reabre desde aquí.
    path("resoluciones/", resoluciones, name="resoluciones"),
    path("resoluciones/proyectos/<int:identificador>/", proyecto, name="proyecto"),
    path("resoluciones/proyectos/<int:identificador>/seleccion/", seleccion, name="proyecto-seleccion"),
    # Exportar PDF: la página, la composición en segundo plano y el documento (docs/exportacion.md).
    path("resoluciones/exportar/", views_exportacion.exportar, name="exportar"),
    path("resoluciones/exportar/componer/", views_exportacion.componer, name="exportar-componer"),
    path("resoluciones/exportar/<str:huella>/", views_exportacion.estado, name="exportar-estado"),
    path("resoluciones/exportar/<str:huella>/cancelar/", views_exportacion.cancelar, name="exportar-cancelar"),
    path("resoluciones/exportar/<str:huella>/documento.pdf", views_exportacion.documento, name="exportar-documento"),
    path("resoluciones/exportar/<str:huella>/guardar/", views_exportacion.guardar, name="exportar-guardar"),
    path("resoluciones/exportar/<str:huella>/abrir/", views_exportacion.abrir, name="exportar-abrir"),
    path("resoluciones/exportar/<str:huella>/carpeta/", views_exportacion.carpeta, name="exportar-carpeta"),
    # Solo la app de escritorio: tema y formato numérico entre aperturas (404 en la web).
    path("preferencias/", views.guardar_preferencia, name="preferencias"),
    # Solo la app de escritorio: buscar, descargar e instalar actualizaciones (404 en la web).
    path("actualizaciones/", views.actualizaciones, name="actualizaciones"),
    path("actualizaciones/estado/", views.estado_actualizacion, name="actualizaciones-estado"),
    path("actualizaciones/<slug:accion>/", views.accion_actualizacion, name="actualizaciones-accion"),
]
