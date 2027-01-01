"""El reparto de Windows equivale a la suite completa y no puede darla por válida si falta algo."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import reparto_pruebas as reparto


RAIZ = Path(__file__).resolve().parents[1]
SUITE = {
    "test_alfa.py": """
        import unittest
        class Alfa(unittest.TestCase):
            def test_bien(self): pass
            def test_otra(self):
                for n in range(2):
                    with self.subTest(n=n): pass
            @unittest.skip("solo en otro sistema")
            def test_omitida(self): pass
            @unittest.expectedFailure
            def test_pendiente(self): self.fail()
    """,
    "test_beta.py": """
        import unittest
        class Beta(unittest.TestCase):
            orden = []
            def test_1(self): self.orden.append(1)
            def test_2(self): self.assertEqual(self.orden, [1])
    """,
    "test_gamma.py": """
        import unittest
        @unittest.skipIf(True, "clase omitida")
        class Gamma(unittest.TestCase):
            def test_acentuación(self): pass
    """,
}


class ProyectoTemporal(unittest.TestCase):
    """Una suite sintética que se ejecuta con los mismos comandos que la real."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name)
        (self.raiz / "tests").mkdir()
        (self.raiz / "tests/__init__.py").touch()
        for nombre, codigo in SUITE.items():
            self.modulo(nombre, codigo)
        self.manifiestos = self.raiz / reparto.CARPETA

    def modulo(self, nombre, codigo):
        lineas = codigo.strip("\n").splitlines()
        sangria = len(lineas[0]) - len(lineas[0].lstrip())
        (self.raiz / "tests" / nombre).write_text(
            "\n".join(linea[sangria:] for linea in lineas), encoding="utf-8")

    def python(self, *argumentos):
        entorno = {**os.environ, "PYTHONPATH": str(RAIZ), "PYTHONUTF8": "1", "GITHUB_SHA": "a" * 40}
        return subprocess.run([sys.executable, *argumentos], cwd=self.raiz, env=entorno,
                              capture_output=True, encoding="utf-8", timeout=120)

    def reparto(self, *argumentos):
        return self.python("-m", "scripts.reparto_pruebas", *argumentos)

    def grupos(self):
        return [self.reparto("1").returncode, self.reparto("2").returncode]

    def datos(self, grupo):
        return json.loads((self.manifiestos / f"grupo-{grupo}.json").read_text(encoding="utf-8"))

    def exige_rechazo(self, texto, grupos=(0, 0)):
        self.assertEqual(self.grupos(), list(grupos))
        salida = self.reparto("verificar")
        self.assertEqual(salida.returncode, 1, salida.stdout)
        self.assertIn(texto, salida.stderr)


class PruebasGrupos(ProyectoTemporal):
    def test_equivale_a_la_serie_en_identidad_estado_y_motivo(self):
        serie = self.python("-m", "unittest", "discover", "-v")
        self.assertEqual(serie.returncode, 0, serie.stderr)
        patron = re.compile(r"^test_\S+ \((\S+)\) \.\.\. (.+)$", re.M)
        self.assertEqual(self.grupos(), [0, 0])
        verificacion = self.reparto("verificar")
        self.assertEqual(verificacion.returncode, 0, verificacion.stderr)
        self.assertIn("omitida solo en otro sistema", verificacion.stdout)
        texto = {"ok": "ok", "fallo esperado": "expected failure"}
        juntos = [(identificador, texto.get(estado) or f"skipped {motivo!r}")
                  for grupo in reparto.GRUPOS
                  for identificador, estado, motivo in self.datos(grupo)["ejecutadas"]]
        self.assertEqual(Counter(patron.findall(serie.stderr)), Counter(juntos))
        self.assertEqual(len(juntos), 7)

    def test_un_modulo_nuevo_entra_solo(self):
        self.modulo("test_nuevo.py", """
            import unittest
            class Nuevo(unittest.TestCase):
                def test_recien_llegada(self): pass
        """)
        self.assertEqual(self.grupos(), [0, 0])
        self.assertEqual(self.reparto("verificar").returncode, 0)
        ejecutadas = [prueba[0] for grupo in reparto.GRUPOS for prueba in self.datos(grupo)["ejecutadas"]]
        self.assertEqual(ejecutadas.count("tests.test_nuevo.Nuevo.test_recien_llegada"), 1)

    def test_falla_con_un_error_de_carga(self):
        self.modulo("test_alfa.py", "import no_existe_este_modulo")
        self.assertEqual(sorted(self.grupos()), [0, 1])
        salida = self.reparto("verificar")
        self.assertEqual(salida.returncode, 1)
        self.assertIn("error de carga", salida.stderr)

    def test_falla_con_una_prueba_o_subprueba_fallida(self):
        for cuerpo in ("self.fail()", "raise OSError", "\n".join([
                "", "                    with self.subTest(1): self.fail()",
                "                    with self.subTest(2): pass"])):
            self.modulo("test_beta.py", f"""
                import unittest
                class Beta(unittest.TestCase):
                    def test_1(self): {cuerpo}
            """)
            with self.subTest(cuerpo=cuerpo):
                self.assertEqual(sorted(self.grupos()), [0, 1])
                self.assertEqual(self.reparto("verificar").returncode, 1)

    def test_falla_con_una_omision_no_declarada_aunque_el_grupo_pase(self):
        self.modulo("test_beta.py", """
            import unittest
            class Beta(unittest.TestCase):
                def test_1(self): self.skipTest("hoy no")
        """)
        self.exige_rechazo("tests.test_beta.Beta.test_1: omitida hoy no")

    def test_falla_si_la_preparacion_de_clase_omite_pruebas(self):
        self.modulo("test_beta.py", """
            import unittest
            class Beta(unittest.TestCase):
                @classmethod
                def setUpClass(cls): raise unittest.SkipTest("sin recurso")
                def test_1(self): pass
        """)
        self.exige_rechazo("Falta: tests.test_beta.Beta.test_1")

    def test_un_proceso_que_termina_antes_no_deja_manifiesto(self):
        self.assertEqual(self.grupos(), [0, 0])
        self.modulo("test_beta.py", """
            import os, unittest
            class Beta(unittest.TestCase):
                def test_1(self): os._exit(0)
        """)
        self.exige_rechazo("Se esperaban los manifiestos")

    def test_rechaza_una_suite_con_ejecucion_propia(self):
        # Aplanarla perdería su run: aquí la serie falla y los grupos quedarían en verde.
        prueba = """
            import os, unittest
            class Beta(unittest.TestCase):
                def test_1(self): self.assertNotIn("PRECONDICION", os.environ)
                def test_2(self): pass
        """
        for nombre, carga in {
            "subclase": """
            class Precondicion(unittest.TestSuite):
                def run(self, result, debug=False):
                    os.environ["PRECONDICION"] = "activa"
                    return super().run(result, debug)
            def load_tests(loader, tests, pattern): return Precondicion(tests)
            """,
            "instancia": """
            def load_tests(loader, tests, pattern):
                suite, ejecutar = unittest.TestSuite(tests), unittest.TestSuite.run
                def run(result, debug=False):
                    os.environ["PRECONDICION"] = "activa"
                    return ejecutar(suite, result, debug)
                suite.run = run
                return suite
            """,
        }.items():
            with self.subTest(suite=nombre):
                self.modulo("test_beta.py", prueba.rstrip() + carga)
                self.assertEqual(self.python("-m", "unittest", "discover").returncode, 1)
                for grupo in ("1", "2"):
                    salida = self.reparto(grupo)
                    self.assertEqual(salida.returncode, 1)
                    self.assertIn("El reparto no conserva la suite", salida.stderr)
                self.assertEqual(self.reparto("verificar").returncode, 1)

    def test_acepta_un_load_tests_ordinario(self):
        self.modulo("test_beta.py", """
            import unittest
            class Beta(unittest.TestCase):
                def test_1(self): pass
                def test_2(self): pass
            setattr(Beta, "test_generada", lambda self: None)
            def load_tests(loader, tests, pattern):
                return unittest.TestSuite([tests, unittest.TestSuite()])
        """)
        self.assertEqual(self.grupos(), [0, 0])
        salida = self.reparto("verificar")
        self.assertEqual(salida.returncode, 0, salida.stderr)
        ejecutadas = [prueba[0] for grupo in reparto.GRUPOS for prueba in self.datos(grupo)["ejecutadas"]]
        self.assertEqual(sorted(i.rsplit(".", 1)[1] for i in ejecutadas if ".Beta." in i),
                         ["test_1", "test_2", "test_generada"])

    def test_rechaza_identificadores_repetidos_aunque_se_ejecuten_las_mismas_veces(self):
        for nombre, codigo in {
            "clase importada": "from tests.test_alfa import Alfa",
            "load_tests": """
            import unittest
            class Otra(unittest.TestCase):
                def test_1(self): pass
            def load_tests(loader, tests, pattern):
                tests.addTest(Otra("test_1"))
                return tests
            """,
        }.items():
            with self.subTest(origen=nombre):
                self.modulo("test_repetida.py", codigo)
                self.exige_rechazo("Identificador repetido: tests.test_")

    def test_rechaza_un_modulo_que_se_omite_al_importar(self):
        self.modulo("test_beta.py", """
            import unittest
            raise unittest.SkipTest("opcional")
        """)
        self.exige_rechazo("Módulo omitido al importar: tests.test_beta")

    def test_falla_con_un_grupo_vacio(self):
        for nombre in ("test_beta.py", "test_gamma.py"):
            (self.raiz / "tests" / nombre).unlink()
        self.exige_rechazo("no ejecutó ninguna prueba", grupos=(0, 1))

    def test_rechaza_argumentos_desconocidos(self):
        for argumentos in ((), ("3",), ("verificar", "a", "b")):
            with self.subTest(argumentos=argumentos):
                self.assertEqual(self.reparto(*argumentos).returncode, 2)


class PruebasVerificacion(unittest.TestCase):
    """Cada alteración de un par de manifiestos válido se rechaza."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name)
        entorno = patch.dict(os.environ, {"GITHUB_SHA": "a" * 40})
        entorno.start()
        self.addCleanup(entorno.stop)
        serie = (RAIZ / ".python-version").read_text(encoding="utf-8").strip()
        uno = [["tests.a.A.test_1", "ok", None], ["tests.a.A.test_2", "omitida", "motivo"],
               ["tests.a.A.test_3", "fallo esperado", None]]
        dos = [["tests.b.B.test_1", "ok", None]]
        self.pares = json.loads(json.dumps([{
            "grupo": grupo, "sha": "a" * 40, "intento": "1", "segundos": 1,
            "entorno": {"sistema": "win32", "python": f"{serie}.0", "typst_obligatorio": True},
            "errores_carga": [], "incidencias": [], "ejecutadas": ejecutadas, "descubiertas": uno + dos,
        } for grupo, ejecutadas in ((1, uno), (2, dos))]))

    def problemas(self, ci=True):
        for grupo, datos in zip(reparto.GRUPOS, self.pares):
            (self.carpeta / f"grupo-{grupo}.json").write_text(json.dumps(datos), encoding="utf-8")
        return " | ".join(reparto.verificar(self.carpeta, ci))

    def prueba_alteraciones(self, alteraciones):
        original = json.dumps(self.pares)
        for texto, alterar in alteraciones:
            alterar(*self.pares)
            with self.subTest(texto=texto):
                self.assertIn(texto, self.problemas())
            self.pares = json.loads(original)
        self.assertEqual(self.problemas(), "")

    def test_acepta_el_par_integro(self):
        self.assertEqual(self.problemas(), "")

    def test_rechaza_cada_alteracion(self):
        ajena = ["tests.b.B.test_9", "ok", None]
        self.prueba_alteraciones([
            ("Falta: tests.a.A.test_1 (×1)", lambda uno, dos: uno["ejecutadas"].pop(0)),
            ("Sobra: tests.b.B.test_9 (×1)", lambda uno, dos: dos["ejecutadas"].append(ajena)),
            ("Sobra: tests.b.B.test_1 (×1)", lambda uno, dos: dos["ejecutadas"].append(dos["ejecutadas"][0])),
            ("Módulo en ambos grupos: tests.a", lambda uno, dos: dos["ejecutadas"].append(uno["ejecutadas"][0])),
            ("Módulo en ambos grupos: tests.a", lambda uno, dos: dos["ejecutadas"].append(uno["ejecutadas"].pop())),
            ("no ejecutó ninguna prueba", lambda uno, dos: dos["ejecutadas"].clear()),
            ("error de carga", lambda uno, dos: dos["errores_carga"].append("ImportError")),
            ("fuera de una prueba", lambda uno, dos: dos["incidencias"].append(["tearDownClass", "error", None])),
            ("no descubrieron la misma suite", lambda uno, dos: dos["descubiertas"].pop()),
            ("probó bbb", lambda uno, dos: dos.update(sha="bbb")),
            ("es del grupo 1", lambda uno, dos: dos.update(grupo=1)),
        ])

    def test_el_resultado_debe_ser_el_declarado(self):
        def resultado(indice, *valor):
            return lambda uno, dos: uno["ejecutadas"][indice].__setitem__(slice(1, None), valor)
        self.prueba_alteraciones([
            ("test_1: fallo, se declaró ok", resultado(0, "fallo", None)),
            ("test_1: sin resultado, se declaró ok", resultado(0, "sin resultado", None)),
            ("test_1: omitida hoy no, se declaró ok", resultado(0, "omitida", "hoy no")),
            ("test_1: fallo esperado, se declaró ok", resultado(0, "fallo esperado", None)),
            ("test_2: omitida otro, se declaró omitida motivo", resultado(1, "omitida", "otro")),
            ("test_2: ok, se declaró omitida motivo", resultado(1, "ok", None)),
            ("test_3: ok, se declaró fallo esperado", resultado(2, "ok", None)),
            ("test_3: fallo éxito inesperado, se declaró fallo esperado", resultado(2, "fallo", "éxito inesperado")),
        ])

    def test_rechaza_identificadores_repetidos_en_ambas_listas(self):
        def repetir(*motivo):
            def alterar(uno, dos):
                fila = ["tests.b.B.test_1", *motivo]
                for datos in (uno, dos):
                    datos["descubiertas"].append(fila)
                dos["ejecutadas"].append(fila)
            return alterar
        repetido = "Identificador repetido: tests.b.B.test_1"
        self.prueba_alteraciones([
            (repetido, repetir("ok", None)),
            (repetido, repetir("omitida", "otro motivo")),  # un diccionario se quedaría con uno
        ])

    def test_rechaza_una_prueba_repetida_en_el_descubrimiento_y_ejecutada_una_vez(self):
        for datos in self.pares:
            datos["descubiertas"].append(["tests.b.B.test_1", "ok", None])
        self.assertIn("Identificador repetido: tests.b.B.test_1", self.problemas())
        self.assertIn("Falta: tests.b.B.test_1 (×1)", self.problemas())

    def test_rechaza_un_modulo_omitido_entero(self):
        fila = ["unittest.loader.ModuleSkipped.tests.c", "omitida", "opcional"]
        self.prueba_alteraciones([("Módulo omitido al importar: tests.c", lambda uno, dos: (
            uno["descubiertas"].append(fila), dos["descubiertas"].append(fila), dos["ejecutadas"].append(fila)))])

    def test_el_ci_exige_revision_y_entorno_aunque_ambos_grupos_coincidan(self):
        def ambos(**cambios):
            return lambda uno, dos: [datos["entorno"].update(cambios) for datos in (uno, dos)]
        self.prueba_alteraciones([
            ("se exige win32", ambos(sistema="linux")),
            ("se exige win32", ambos(python="3.11.0")),
            ("se exige win32", ambos(python="3.130.1")),
            ("se exige win32", ambos(typst_obligatorio=False)),
            ("Entornos distintos", lambda uno, dos: dos["entorno"].update(python="3.13.99")),
        ])
        for sha in ("", "abc", "A" * 40):
            for datos in self.pares:
                datos["sha"] = sha
            with self.subTest(sha=sha), patch.dict(os.environ, {"GITHUB_SHA": sha}):
                self.assertIn("Falta el SHA del evento", self.problemas())
                self.assertEqual(self.problemas(ci=False), "")  # en local no hay evento

    def test_en_local_el_entorno_puede_ser_otro_pero_el_mismo(self):
        for datos in self.pares:
            datos["entorno"] = {"sistema": "linux", "python": "3.14.1", "typst_obligatorio": False}
        self.assertEqual(self.problemas(ci=False), "")

    def test_rechaza_un_esquema_distinto(self):
        def fila(campo, *valor):
            return lambda uno, dos: dos[campo].append(list(valor))
        ilegible = "ilegible o incompleto"
        self.prueba_alteraciones([(ilegible, alterar) for alterar in (
            lambda uno, dos: dos.pop("ejecutadas"), lambda uno, dos: dos.update(otro=1),
            lambda uno, dos: [datos.update(entorno=None) for datos in (uno, dos)],
            lambda uno, dos: [datos["entorno"].pop("python") for datos in (uno, dos)],
            lambda uno, dos: dos["entorno"].update(typst_obligatorio=1),
            lambda uno, dos: uno.update(grupo=True), lambda uno, dos: dos.update(segundos="1"),
            lambda uno, dos: dos.update(errores_carga={}), lambda uno, dos: dos["errores_carga"].append(1),
            fila("ejecutadas", "tests.b.B.test_2", "verde", None), fila("ejecutadas", "tests.b.B.test_2", "ok"),
            fila("ejecutadas", 7, "ok", None), fila("ejecutadas", "", "ok", None),
            fila("ejecutadas", "tests.b.B.test_2", "omitida", None), fila("ejecutadas", "x", ["ok"], None),
            fila("descubiertas", "tests.b.B.test_2", "fallo", None), fila("incidencias", "x", "ok", 3))])

    def test_rechaza_manifiestos_ausentes_sobrantes_o_danados(self):
        self.assertIn("Se esperaban", " ".join(reparto.verificar(self.carpeta / "no-existe")))
        self.problemas()
        (self.carpeta / "grupo-3.json").write_text("{}", encoding="utf-8")
        self.assertIn("Se esperaban", " ".join(reparto.verificar(self.carpeta)))
        (self.carpeta / "grupo-3.json").unlink()
        (self.carpeta / "grupo-2.json").write_text("{", encoding="utf-8")
        self.assertIn("ilegible", " ".join(reparto.verificar(self.carpeta)))
        (self.carpeta / "grupo-2.json").unlink()
        self.assertIn("Se esperaban", " ".join(reparto.verificar(self.carpeta)))


class PruebasReparto(unittest.TestCase):
    def test_es_determinista_completo_y_equilibra_los_modulos_lentos(self):
        modulos = {**dict.fromkeys(reparto.SEGUNDOS, 10), "tests.test_futuro": 30, "tests.test_otro": 1}
        asignacion = reparto.repartir(modulos)
        self.assertEqual(asignacion, reparto.repartir(dict(reversed(modulos.items()))))
        self.assertEqual(set(asignacion), set(modulos))
        cargas = [sum(segundos for modulo, segundos in reparto.SEGUNDOS.items()
                      if asignacion[modulo] == grupo) for grupo in reparto.GRUPOS]
        self.assertLess(abs(cargas[0] - cargas[1]), 0.05 * sum(cargas))

    def test_la_tabla_solo_nombra_modulos_que_existen(self):
        for modulo in reparto.SEGUNDOS:
            with self.subTest(modulo=modulo):
                self.assertTrue((RAIZ / (modulo.replace(".", "/") + ".py")).is_file())


if __name__ == "__main__":
    unittest.main()
