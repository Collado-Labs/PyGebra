"""Ejecuta la suite en dos grupos y verifica que juntos equivalen a la suite completa.

    uv run --locked python -m scripts.reparto_pruebas 1            # primer grupo
    uv run --locked python -m scripts.reparto_pruebas 2            # segundo grupo
    uv run --locked python -m scripts.reparto_pruebas verificar    # cobertura de ambos

Cada grupo hace el mismo descubrimiento que ``python -m unittest discover -v``, ejecuta módulos
completos en su orden y deja en ``build/pruebas-windows/`` lo que descubrió y lo que ejecutó de
verdad. La verificación solo usa la biblioteca estándar y falla ante cualquier diferencia. Con
``--ci`` exige además el SHA del evento, Windows, el Python del proyecto y Typst obligatorio.

Lo que el reparto no puede garantizar se rechaza aunque la serie lo admita: suites con ``run``
propio, identificadores repetidos, módulos que se omiten al importar y omisiones sin ``@skip``.
"""

from collections import Counter
import json
import os
from pathlib import Path
import platform
import re
import sys
import time
import unittest

GRUPOS = (1, 2)
CARPETA = Path("build/pruebas-windows")
RAIZ = Path(__file__).resolve().parents[1]
DECLARABLES = {"ok", "omitida", "fallo esperado"}  # lo que un decorador puede anunciar
ESTADOS = DECLARABLES | {"fallo", "error", "sin resultado"}
# Segundos por módulo en windows-2025: mediana de los CI 52845919389, 53178675826 y 53182385225.
# Solo equilibran el reparto. Un módulo que no esté aquí entra igual, estimado por su número de
# pruebas; conviene actualizar la tabla si la diferencia entre grupos crece.
SEGUNDOS = {
    "tests.test_exportacion": 101,
    "tests.test_resoluciones_destinos": 73,
    "tests.test_exportacion_semantica": 66,
    "tests.test_estadistica_borrador": 63,
    "tests.test_resoluciones": 39,
    "tests.test_resoluciones_instancias": 37,
    "tests.test_resoluciones_identidad": 24,
    "tests.test_estadistica_web": 24,
    "tests.test_navegacion": 22,
    "tests.test_estadistica_concurrencia": 18,
    "tests.test_terminal_pygebra": 17,
    "tests.test_release": 14,
    "tests.test_operandos_multiples": 11,
    "tests.test_parser_sistemas": 10,
    "tests.test_operaciones_matrices_unificadas": 9,
    "tests.test_resoluciones_recuperacion": 9,
    "tests.test_estadistica_entrada": 8,
    "tests.test_procedimiento_plegable": 7,
    "tests.test_exportacion_formulas": 7,
    "tests.test_resolver_sistema": 6,
    "tests.test_actualizaciones_escena": 6,
    "tests.test_resultado_presentacion": 6,
    "tests.test_reduccion_filas": 6,
    "tests.test_seguridad_numerica": 6,
    "tests.test_matriz_inversa_web": 6,
    "tests.test_sistemas_multilinea": 5,
}
SEGUNDOS_POR_PRUEBA = 0.05


def repartir(pruebas_por_modulo):
    """Asigna cada módulo a un grupo: del más lento al más rápido, siempre al menos cargado."""
    peso = {modulo: SEGUNDOS.get(modulo, SEGUNDOS_POR_PRUEBA * cantidad)
            for modulo, cantidad in pruebas_por_modulo.items()}
    carga = dict.fromkeys(GRUPOS, 0)
    asignacion = {}
    for modulo in sorted(peso, key=lambda nombre: (-peso[nombre], nombre)):
        grupo = min(GRUPOS, key=carga.get)
        asignacion[modulo] = grupo
        carga[grupo] += peso[modulo]
    return asignacion


def aplanar(suite):
    """Pruebas de una suite estándar, en orden. Otra podría cambiar cómo se ejecutan: se rechaza."""
    if type(suite) is not unittest.TestSuite or vars(suite).keys() != vars(unittest.TestSuite()).keys():
        raise SystemExit(f"El reparto no conserva la suite {type(suite).__module__}."
                         f"{type(suite).__qualname__}: usa unittest.TestSuite sin modificar en load_tests")
    for prueba in suite:
        if isinstance(prueba, unittest.TestSuite):
            yield from aplanar(prueba)
        else:
            yield prueba


def declarada(prueba):
    """[id, estado, motivo] que anuncian los decoradores, con la misma prioridad que unittest."""
    clase, metodo = type(prueba), getattr(prueba, prueba._testMethodName, None)
    if any(getattr(objeto, "__unittest_skip__", False) for objeto in (clase, metodo)):
        motivo = (getattr(clase, "__unittest_skip_why__", "")
                  or getattr(metodo, "__unittest_skip_why__", ""))
        return [prueba.id(), "omitida", str(motivo)]
    if any(getattr(objeto, "__unittest_expecting_failure__", False) for objeto in (prueba, metodo)):
        return [prueba.id(), "fallo esperado", None]
    return [prueba.id(), "ok", None]


class Cargador(unittest.TestLoader):
    """Descubre la suite completa, la anota y entrega solo los módulos del grupo."""

    def __init__(self, grupo):
        super().__init__()
        self.grupo = grupo
        self.descubiertas = []

    def discover(self, *args, **kwargs):
        pruebas = list(aplanar(super().discover(*args, **kwargs)))
        self.descubiertas = [declarada(prueba) for prueba in pruebas]
        asignacion = repartir(Counter(type(prueba).__module__ for prueba in pruebas))
        return self.suiteClass(
            prueba for prueba in pruebas if asignacion[type(prueba).__module__] == self.grupo)


class Resultado(unittest.TextTestResult):
    """El resultado habitual de unittest, que además anota cada prueba terminada."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ejecutadas = []
        self.incidencias = []
        self.actual = None

    def anotar(self, prueba, estado, motivo=None):
        if self.actual is None:  # setUpClass, setUpModule y sus cierres no son pruebas
            self.incidencias.append([prueba.id(), estado, motivo])
        elif self.actual[1] not in ("error", "fallo"):
            self.actual[1:] = [estado, motivo]

    def startTest(self, test):
        super().startTest(test)
        self.actual = [test.id(), "sin resultado", None]

    def stopTest(self, test):
        super().stopTest(test)
        self.ejecutadas.append(self.actual)
        self.actual = None

    def addSuccess(self, test):
        super().addSuccess(test)
        self.anotar(test, "ok")

    def addError(self, test, err):
        super().addError(test, err)
        self.anotar(test, "error")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.anotar(test, "fallo")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.anotar(test, "fallo")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.anotar(test, "omitida", str(reason))

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.anotar(test, "fallo esperado")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.anotar(test, "fallo", "éxito inesperado")


class Corredor(unittest.TextTestRunner):
    resultclass = Resultado


def ejecutar(grupo, carpeta=CARPETA):
    """Corre un grupo y escribe su manifiesto. Devuelve si todo pasó."""
    # Ruta absoluta: una prueba puede cambiar el directorio de trabajo.
    manifiesto = Path(carpeta).resolve() / f"grupo-{grupo}.json"
    manifiesto.parent.mkdir(parents=True, exist_ok=True)
    manifiesto.unlink(missing_ok=True)  # si el proceso muere, no queda uno anterior
    cargador = Cargador(grupo)
    inicio = time.monotonic()
    resultado = unittest.main(module=None, argv=["python -m unittest", "discover", "-v"],
                              testLoader=cargador, testRunner=Corredor, exit=False).result
    manifiesto.write_text(json.dumps({
        "grupo": grupo,
        "sha": os.environ.get("GITHUB_SHA", ""),
        "intento": os.environ.get("GITHUB_RUN_ATTEMPT", ""),
        "entorno": {"sistema": sys.platform, "python": platform.python_version(),
                    "typst_obligatorio": os.environ.get("PYGEBRA_REQUIERE_TYPST") == "1"},
        "segundos": round(time.monotonic() - inicio, 1),
        "errores_carga": cargador.errors,
        "descubiertas": cargador.descubiertas,
        "ejecutadas": resultado.ejecutadas,
        "incidencias": resultado.incidencias,
    }, ensure_ascii=False, indent=0), encoding="utf-8")
    return resultado.wasSuccessful() and bool(resultado.ejecutadas)


def diferencias(esperado, obtenido, texto):
    return [f"{texto}: {elemento} (×{veces})"
            for elemento, veces in sorted((Counter(esperado) - Counter(obtenido)).items())]


def exigir(condicion, texto):
    if not condicion:
        raise ValueError(texto)


def leer(archivo):
    """Un manifiesto con exactamente los campos, tipos y estados que escribe ``ejecutar``."""
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    campos = {"grupo": int, "sha": str, "intento": str, "entorno": dict, "segundos": (int, float),
              "errores_carga": list, "descubiertas": list, "ejecutadas": list, "incidencias": list}
    exigir(type(datos) is dict and datos.keys() == campos.keys(), "campos distintos de los esperados")
    for campo, tipo in campos.items():
        exigir(isinstance(datos[campo], tipo) and not isinstance(datos[campo], bool), f"tipo de {campo}")
    entorno = datos["entorno"]
    exigir({clave: type(valor) for clave, valor in entorno.items()}
           == {"sistema": str, "python": str, "typst_obligatorio": bool}, "entorno")
    exigir(all(type(error) is str for error in datos["errores_carga"]), "tipo de errores_carga")
    for campo, estados in (("descubiertas", DECLARABLES), ("ejecutadas", ESTADOS), ("incidencias", ESTADOS)):
        for fila in datos[campo]:
            exigir(type(fila) is list and len(fila) == 3 and type(fila[0]) is str and fila[0]
                   and type(fila[1]) is str and fila[1] in estados
                   and (type(fila[2]) is str if fila[1] == "omitida"
                        else fila[2] is None or type(fila[2]) is str), f"fila de {campo}: {fila!r}")
    return datos


def verificar(carpeta=CARPETA, ci=False):
    """Lista de problemas; vacía solo si ambos grupos equivalen a la suite completa del SHA."""
    carpeta = Path(carpeta)
    esperados = [f"grupo-{grupo}.json" for grupo in GRUPOS]
    hallados = sorted(archivo.name for archivo in carpeta.glob("*")) if carpeta.is_dir() else []
    if hallados != esperados:
        return [f"Se esperaban los manifiestos {esperados} y hay {hallados}"]
    try:
        manifiestos = [leer(carpeta / nombre) for nombre in esperados]
    except ValueError as error:
        return [f"Manifiesto ilegible o incompleto: {error}"]
    return (exigencias_ci(manifiestos) if ci else []) + comparar(manifiestos)


def exigencias_ci(manifiestos):
    """Lo que en local puede variar y en el CI no: revisión conocida y entorno del proyecto."""
    problemas = []
    if not re.fullmatch("[0-9a-f]{40}", os.environ.get("GITHUB_SHA", "")):
        problemas.append("Falta el SHA del evento en GITHUB_SHA")
    serie = (RAIZ / ".python-version").read_text(encoding="utf-8").strip()
    for datos in manifiestos:
        entorno = datos["entorno"]
        if (entorno["sistema"] != "win32" or not entorno["typst_obligatorio"]
                or not re.fullmatch(re.escape(serie) + r"\.\d+", entorno["python"])):
            problemas.append(f"Grupo {datos['grupo']}: se exige win32, Python {serie} y Typst "
                             f"obligatorio, no {entorno}")
    return problemas


def comparar(manifiestos):
    problemas = []
    sha = os.environ.get("GITHUB_SHA", "")
    for grupo, datos in zip(GRUPOS, manifiestos):
        nombre = f"Grupo {grupo}"
        if datos["grupo"] != grupo:
            problemas.append(f"{nombre}: el manifiesto es del grupo {datos['grupo']}")
        if datos["sha"] != sha:
            problemas.append(f"{nombre}: probó {datos['sha'] or 'sin SHA'}, no {sha or 'sin SHA'}")
        if not datos["ejecutadas"]:
            problemas.append(f"{nombre}: no ejecutó ninguna prueba")
        problemas += [f"{nombre}: error de carga: {error}" for error in datos["errores_carga"]]
        problemas += [f"{nombre}: {estado} fuera de una prueba: {identificador} {motivo or ''}"
                      for identificador, estado, motivo in datos["incidencias"]]
    primero, segundo = manifiestos
    if primero["entorno"] != segundo["entorno"]:
        problemas.append(f"Entornos distintos: {primero['entorno']} y {segundo['entorno']}")

    descubiertas = [tuple(prueba) for prueba in primero["descubiertas"]]
    if Counter(descubiertas) != Counter(map(tuple, segundo["descubiertas"])):
        problemas.append("Los grupos no descubrieron la misma suite")
    por_grupo = [[identificador for identificador, _, _ in datos["ejecutadas"]]
                 for datos in manifiestos]
    modulos = [{identificador.rsplit(".", 2)[0] for identificador in ids} for ids in por_grupo]
    problemas += [f"Módulo en ambos grupos: {modulo}" for modulo in sorted(modulos[0] & modulos[1])]

    referencia = [identificador for identificador, _, _ in descubiertas]
    ejecutadas = por_grupo[0] + por_grupo[1]
    omitido = "unittest.loader.ModuleSkipped."
    problemas += [f"Módulo omitido al importar: {identificador.removeprefix(omitido)}"
                  for identificador in referencia if identificador.startswith(omitido)]
    # Dos pruebas con el mismo ID no se distinguen: una podría faltar y la otra contarse dos veces.
    repetidos = {identificador for lista in (referencia, ejecutadas)
                 for identificador, veces in Counter(lista).items() if veces > 1}
    problemas += [f"Identificador repetido: {identificador}" for identificador in sorted(repetidos)]
    problemas += diferencias(referencia, ejecutadas, "Falta")
    problemas += diferencias(ejecutadas, referencia, "Sobra")

    esperado = {identificador: (estado, motivo) for identificador, estado, motivo in descubiertas}
    for datos in manifiestos:
        for identificador, *obtenido in datos["ejecutadas"]:
            previsto = esperado.get(identificador)
            if previsto and tuple(obtenido) != previsto:
                problemas.append(f"{identificador}: {describir(obtenido)}, se declaró {describir(previsto)}")
    return problemas


def describir(resultado):
    return " ".join(texto for texto in resultado if texto)


def resumen(carpeta=CARPETA):
    for grupo in GRUPOS:
        datos = leer(Path(carpeta) / f"grupo-{grupo}.json")
        estados = Counter(estado for _, estado, _ in datos["ejecutadas"])
        intento = f", intento {datos['intento']}" if datos["intento"] else ""
        print(f"Grupo {grupo}: {len(datos['ejecutadas'])} de {len(datos['descubiertas'])} pruebas "
              f"en {datos['segundos']} s {dict(estados)}{intento}")
        for identificador, *resultado in datos["ejecutadas"]:
            if resultado[0] != "ok":
                print(f"  {identificador}: {describir(resultado)}")
    print("Cobertura completa: cada prueba descubierta se ejecutó exactamente una vez.")


def main(argumentos):
    match argumentos:
        case [("1" | "2") as grupo]:
            return 0 if ejecutar(int(grupo)) else 1
        case ["verificar", *resto] if len(carpeta := [arg for arg in resto if arg != "--ci"]) <= 1:
            problemas = verificar(*carpeta, ci="--ci" in resto)
            for problema in problemas:
                print(problema, file=sys.stderr)
            if not problemas:
                resumen(*carpeta)
            return 1 if problemas else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
