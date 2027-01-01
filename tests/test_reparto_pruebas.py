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
        descubiertas = [["tests.a.A.test_1", None], ["tests.a.A.test_2", "motivo"],
                        ["tests.b.B.test_1", None]]
        self.pares = [{
            "grupo": grupo, "sha": "a" * 40, "entorno": ["win32", "3.13.0"], "segundos": 1,
            "errores_carga": [], "incidencias": [], "ejecutadas": ejecutadas,
            "descubiertas": [list(prueba) for prueba in descubiertas],
        } for grupo, ejecutadas in (
            (1, [["tests.a.A.test_1", "ok", None], ["tests.a.A.test_2", "omitida", "motivo"]]),
            (2, [["tests.b.B.test_1", "ok", None]]))]

    def problemas(self):
        for grupo, datos in zip(reparto.GRUPOS, self.pares):
            (self.carpeta / f"grupo-{grupo}.json").write_text(json.dumps(datos), encoding="utf-8")
        return " | ".join(reparto.verificar(self.carpeta))

    def test_acepta_el_par_integro(self):
        self.assertEqual(self.problemas(), "")

    def test_rechaza_cada_alteracion(self):
        uno, dos = self.pares
        original = json.dumps(self.pares)
        for texto, alterar in {
            "Falta: tests.a.A.test_1": lambda: uno["ejecutadas"].pop(0),
            "Sobra: tests.b.B.test_9": lambda: dos["ejecutadas"].append(["tests.b.B.test_9", "ok", None]),
            "Sobra: tests.b.B.test_1": lambda: dos["ejecutadas"].append(dos["ejecutadas"][0]),
            "Módulo en ambos grupos: tests.a": lambda: dos["ejecutadas"].append(uno["ejecutadas"][0]),
            "no ejecutó ninguna prueba": lambda: dos["ejecutadas"].clear(),
            "test_1: fallo": lambda: uno["ejecutadas"][0].__setitem__(1, "fallo"),
            "test_1: sin resultado": lambda: uno["ejecutadas"][0].__setitem__(1, "sin resultado"),
            "test_1: omitida": lambda: uno["ejecutadas"][0].__setitem__(1, "omitida"),
            "test_2: omitida otro": lambda: uno["ejecutadas"][1].__setitem__(2, "otro"),
            "test_2: ok": lambda: uno["ejecutadas"][1].__setitem__(1, "ok"),
            "error de carga": lambda: dos["errores_carga"].append("ImportError"),
            "fuera de una prueba": lambda: dos["incidencias"].append(["tearDownClass", "error", None]),
            "no descubrieron la misma suite": lambda: dos["descubiertas"].pop(),
            "Entornos distintos": lambda: dos["entorno"].__setitem__(1, "3.14.0"),
            "probó bbb": lambda: dos.__setitem__("sha", "bbb"),
            "es del grupo 1": lambda: dos.__setitem__("grupo", 1),
            "ilegible o incompleto": lambda: dos.pop("ejecutadas"),
        }.items():
            alterar()
            with self.subTest(texto=texto):
                self.assertIn(texto, self.problemas())
            for datos, sano in zip(self.pares, json.loads(original)):
                datos.clear()
                datos.update(sano)
            uno, dos = self.pares
        self.assertEqual(self.problemas(), "")

    def test_rechaza_una_prueba_repetida_en_el_descubrimiento_y_ejecutada_una_vez(self):
        for datos in self.pares:
            datos["descubiertas"].append(["tests.b.B.test_1", None])
        self.assertIn("Falta: tests.b.B.test_1 (×1)", self.problemas())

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
