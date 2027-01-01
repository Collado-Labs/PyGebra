"""Ejecuta la suite en dos grupos y verifica que juntos equivalen a la suite completa.

    uv run --locked python -m scripts.reparto_pruebas 1            # primer grupo
    uv run --locked python -m scripts.reparto_pruebas 2            # segundo grupo
    uv run --locked python -m scripts.reparto_pruebas verificar    # cobertura de ambos

Cada grupo hace el mismo descubrimiento que ``python -m unittest discover -v``, ejecuta módulos
completos en su orden y deja en ``build/pruebas-windows/`` lo que descubrió y lo que ejecutó de
verdad. La verificación solo usa la biblioteca estándar y falla ante cualquier diferencia.
"""

from collections import Counter
import json
import os
from pathlib import Path
import platform
import sys
import time
import unittest

GRUPOS = (1, 2)
CARPETA = Path("build/pruebas-windows")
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
    for prueba in suite:
        if isinstance(prueba, unittest.TestSuite):
            yield from aplanar(prueba)
        else:
            yield prueba


def omision_declarada(prueba):
    """Motivo de ``@skip`` en la clase o el método, o None si la prueba debe ejecutarse."""
    for objeto in (type(prueba), getattr(prueba, prueba._testMethodName, None)):
        if getattr(objeto, "__unittest_skip__", False):
            return objeto.__unittest_skip_why__
    return None


class Cargador(unittest.TestLoader):
    """Descubre la suite completa, la anota y entrega solo los módulos del grupo."""

    def __init__(self, grupo):
        super().__init__()
        self.grupo = grupo
        self.descubiertas = []

    def discover(self, *args, **kwargs):
        pruebas = list(aplanar(super().discover(*args, **kwargs)))
        self.descubiertas = [[prueba.id(), omision_declarada(prueba)] for prueba in pruebas]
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
        self.anotar(test, "omitida", reason)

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
        "entorno": [sys.platform, platform.python_version()],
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


def verificar(carpeta=CARPETA):
    """Lista de problemas; vacía solo si ambos grupos equivalen a la suite completa del SHA."""
    carpeta = Path(carpeta)
    esperados = [f"grupo-{grupo}.json" for grupo in GRUPOS]
    hallados = sorted(archivo.name for archivo in carpeta.glob("*")) if carpeta.is_dir() else []
    if hallados != esperados:
        return [f"Se esperaban los manifiestos {esperados} y hay {hallados}"]
    try:
        return comparar([json.loads((carpeta / nombre).read_text(encoding="utf-8"))
                         for nombre in esperados])
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        return [f"Manifiesto ilegible o incompleto: {error!r}"]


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

    referencia = [identificador for identificador, _ in descubiertas]
    ejecutadas = por_grupo[0] + por_grupo[1]
    problemas += diferencias(referencia, ejecutadas, "Falta")
    problemas += diferencias(ejecutadas, referencia, "Sobra")

    declaradas = dict(descubiertas)
    for datos in manifiestos:
        for identificador, estado, motivo in datos["ejecutadas"]:
            declarado = declaradas.get(identificador)
            correcto = (estado == "omitida" and motivo == declarado if declarado is not None
                        else estado in ("ok", "fallo esperado"))
            if not correcto:
                problemas.append(f"{identificador}: {estado} {motivo or ''}".rstrip()
                                 + (f" (omisión declarada: {declarado})" if declarado else ""))
    return problemas


def resumen(carpeta=CARPETA):
    for grupo in GRUPOS:
        datos = json.loads((Path(carpeta) / f"grupo-{grupo}.json").read_text(encoding="utf-8"))
        estados = Counter(estado for _, estado, _ in datos["ejecutadas"])
        print(f"Grupo {grupo}: {len(datos['ejecutadas'])} de {len(datos['descubiertas'])} pruebas "
              f"en {datos['segundos']} s {dict(estados)}")
        for identificador, estado, motivo in datos["ejecutadas"]:
            if estado != "ok":
                print(f"  {identificador}: {estado} {motivo or ''}")
    print("Cobertura completa: cada prueba descubierta se ejecutó una vez por aparición.")


def main(argumentos):
    match argumentos:
        case [("1" | "2") as grupo]:
            return 0 if ejecutar(int(grupo)) else 1
        case ["verificar", *resto] if len(resto) <= 1:
            problemas = verificar(*resto)
            for problema in problemas:
                print(problema, file=sys.stderr)
            if not problemas:
                resumen(*resto)
            return 1 if problemas else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
