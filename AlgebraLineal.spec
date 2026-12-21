# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import runpy

from PyInstaller.building.build_main import Analysis, COLLECT, EXE, PYZ
from PyInstaller.utils.hooks import copy_metadata


PROJECT_ROOT = Path(SPECPATH).resolve()

# Se regenera también al construir directamente el .spec: no hay versión manual.
version_info = runpy.run_path(str(PROJECT_ROOT / "scripts" / "windows_version_info.py"))["version_info"]
version_resource = PROJECT_ROOT / "build" / "windows-version-info.txt"
version_resource.parent.mkdir(parents=True, exist_ok=True)
version_resource.write_text(version_info(PROJECT_ROOT / "pyproject.toml"), encoding="utf-8")

# Exportar PDF: el compilador Typst fijado (scripts/obtener_typst.py) viaja junto a la app con su
# LICENSE y su NOTICE; la app nunca lo descarga. Sin él, el build se detiene en vez de producir una app
# que no podría exportar.
TYPST_VERSION = runpy.run_path(str(PROJECT_ROOT / "frontend" / "web" / "calculadora" / "exportacion" / "motor.py"))["VERSION"]
TYPST_DIR = PROJECT_ROOT / "build" / "typst" / TYPST_VERSION / "x86_64-pc-windows-msvc"
if not (TYPST_DIR / "typst.exe").is_file():
    raise SystemExit(f"Falta {TYPST_DIR / 'typst.exe'}: ejecuta «uv run python scripts/obtener_typst.py».")

datas = [
    (
        str(PROJECT_ROOT / "frontend" / "web" / "calculadora" / "templates"),
        "frontend/web/calculadora/templates",
    ),
    (
        str(PROJECT_ROOT / "frontend" / "web" / "calculadora" / "static"),
        "frontend/web/calculadora/static",
    ),
    (
        str(PROJECT_ROOT / "assets" / "brand" / "app" / "pygebra.ico"),
        "assets/brand/app",
    ),
    # El actualizador lee de aquí la versión instalada (actualizador/versiones.py).
    (str(PROJECT_ROOT / "pyproject.toml"), "."),
    # Plantilla, fuentes OFL con sus licencias y símbolo del PDF.
    (
        str(PROJECT_ROOT / "frontend" / "web" / "calculadora" / "exportacion" / "recursos"),
        "frontend/web/calculadora/exportacion/recursos",
    ),
    (str(TYPST_DIR / "LICENSE"), "typst"),
    (str(TYPST_DIR / "NOTICE"), "typst"),
]

datas += copy_metadata("sympy", recursive=True)  # Licencias de SymPy y mpmath (PR #124).

hiddenimports = [
    "frontend.web.algebra_web.settings",
    "frontend.web.algebra_web.urls",
    "frontend.web.algebra_web.wsgi",
    "frontend.web.calculadora.apps",
    # Django lo carga por nombre desde settings; el análisis estático no lo ve.
    "frontend.web.calculadora.context_processors",
    # Cuaderno de resoluciones: el middleware se carga por nombre desde settings.MIDDLEWARE.
    "frontend.web.calculadora.resoluciones.middleware",
    "frontend.web.calculadora.views_resoluciones",
    # Exportar PDF: vistas cargadas por urls y presentadores importados al componer.
    "frontend.web.calculadora.views_exportacion",
    "frontend.web.calculadora.forms_exportacion",
    "frontend.web.calculadora.exportacion.presentadores",
    "frontend.web.calculadora.forms",
    "frontend.web.calculadora.forms_raices",
    "frontend.web.calculadora.views_raices",
    "frontend.web.calculadora.servicios_raices",
    "frontend.web.calculadora.servicios",
    "frontend.web.calculadora.servicios_bases",
    "frontend.web.calculadora.servicios_romanos",
    "frontend.web.calculadora.servicios_vectores",
    "frontend.web.calculadora.servicios_matrices",
    "frontend.web.calculadora.servicios_ecuaciones",
    "frontend.web.calculadora.servicios_expresiones",
    "frontend.web.calculadora.servicios_inversa",
    "frontend.web.calculadora.servicios_determinantes",
    "frontend.web.calculadora.transferencia_matriz",
    "frontend.web.calculadora.forms_matrices",
    "frontend.web.calculadora.forms_ecuaciones",
    "frontend.web.calculadora.forms_expresiones",
    "frontend.web.calculadora.forms_inversa",
    "frontend.web.calculadora.forms_determinantes",
    "frontend.web.calculadora.forms_romanos",
    "frontend.web.calculadora.opciones_matrices",
    "frontend.web.calculadora.opciones_ecuaciones",
    "frontend.web.calculadora.opciones_sistemas",
    "frontend.web.calculadora.exploraciones",
    "frontend.web.calculadora.urls",
    "frontend.web.calculadora.views",
    "frontend.web.calculadora.teclados",
    "frontend.web.calculadora.catalogo",
    # Las librerías de {% load %} se importan por nombre y el hook de Django no
    # encuentra la raíz del proyecto (settings vive en frontend/web/algebra_web).
    "frontend.web.calculadora.templatetags",
    "frontend.web.calculadora.templatetags.componentes",
    "frontend.web.calculadora.templatetags.calculo",
    "frontend.web.calculadora.templatetags.numeros",
    "frontend.web.calculadora.templatetags.raices",
    "frontend.web.calculadora.templatetags.estadistica",
    "backend.vectores",
    "backend.biseccion",
    "backend.regla_falsa",
    "backend.newton_raphson",
    "backend.metodos_cerrados",
    "backend.funciones_reales",
    "backend.matrices",
    "backend.ecuaciones_matriciales",
    "backend.matriz_inversa",
    "backend.factorizacion_lu",
    "backend.determinantes",
    "backend.determinantes.comun",
    "backend.determinantes.cofactores",
    "backend.determinantes.sarrus",
    "backend.determinantes.lu",
    "backend.determinantes.reduccion",
    "backend.determinantes.presupuesto",
    "backend.expresiones_matriciales",
    "backend.expresiones_matriciales.nodos",
    "backend.expresiones_matriciales.lexer",
    "backend.expresiones_matriciales.parser",
    "backend.expresiones_matriciales.evaluador",
    "backend.sistemas_numericos",
    "backend.sistemas_numericos.conversion",
    "backend.sistemas_numericos.digitos",
    "backend.sistemas_numericos.romanos",
    "backend.sistemas_numericos.validacion",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
]

a = Analysis(
    [str(PROJECT_ROOT / "desktop.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=[(str(TYPST_DIR / "typst.exe"), "typst")],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    [],
    name="AlgebraLineal",
    exclude_binaries=True,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=True,
    version=str(version_resource),
    icon=str(PROJECT_ROOT / "assets" / "brand" / "app" / "pygebra.ico"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AlgebraLineal",
)
