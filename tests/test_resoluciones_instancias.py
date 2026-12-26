"""El registro de identidades del cuaderno y la generación de apertura.

Primero, cómo se instala en un archivo que ya existía: entero o nada, con una copia comprobada, sin arreglar por su
cuenta lo que no entiende. Después, qué hace una página que salió de otra apertura del cuaderno. Todos los archivos
son temporales; los fallos (sin espacio, un lector, un proceso que muere) los produce SQLite o el sistema siempre que
se puede provocar.
"""

import hashlib
import os
import re
import sqlite3
import stat
import subprocess
import sys
import threading
import time
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from django.test import Client, SimpleTestCase, override_settings

from frontend.web.calculadora.resoluciones import almacen as modulo
from frontend.web.calculadora.resoluciones.almacen import (
    Almacen, AlmacenExplicado, AlmacenFuturo, AlmacenNoDisponible, OtraApertura, SinIdentidad, almacen)
from tests.test_resoluciones import CuadernoTemporal, Navegador, un_ejercicio, un_lugar, un_proyecto, una_seccion
from tests.test_resoluciones_destinos import CUADERNO, ROMANOS, Pagina, ProyectoCompleto

NEGOCIO = ("ajustes", "ejercicios", "proyectos", "referencias", "resoluciones", "secciones")
MOMENTO = "2026-12-24T10:00:00-06:00"
AVISO_APERTURA = "No cambió nada: el cuaderno se volvió a abrir"
RAIZ = Path(__file__).resolve().parent.parent
# Lo que nombra el diagnóstico y cómo se provoca, desde otra conexión al mismo archivo.
ALTERACIONES = (
    ("instancia_ejercicios", "DROP TRIGGER instancia_ejercicios"),
    ("instancias", "DROP TABLE instancias"),
    ("instancia_secciones", "DROP TRIGGER instancia_secciones; CREATE TRIGGER instancia_secciones AFTER INSERT ON secciones BEGIN SELECT 1; END"),
    ("de_otro", "CREATE TRIGGER de_otro AFTER DELETE ON ejercicios BEGIN SELECT 1; END"),
    ("secuencia", "UPDATE sqlite_sequence SET seq = 3 WHERE name = 'instancias'"),
    ("secuencia", "DELETE FROM sqlite_sequence"),
    ("secuencia", "UPDATE sqlite_sequence SET seq = 'x'"),
    ("versión", "PRAGMA user_version = 2"),
)
SIN_NINGUNA = "DROP TRIGGER instancia_ejercicios; DROP TRIGGER instancia_proyectos; DROP TRIGGER instancia_secciones; DROP TABLE instancias"


def anterior(archivo, version=3, piezas=3):
    """Un cuaderno como lo deja una versión sin identidades: ``piezas`` proyectos, secciones, ejercicios y resoluciones."""
    with closing(sqlite3.connect(archivo)) as db, db:
        for numero in range(1, version + 1):
            db.executescript(modulo.MIGRACIONES[numero])
        db.execute(f"PRAGMA user_version = {version}")
        for i in range(1, piezas + 1):
            db.execute("INSERT INTO ejercicios (id, nombre, creado) VALUES (?, ?, ?)", (i * 2, f"Ejercicio {i}", MOMENTO))
            db.execute("INSERT INTO resoluciones (id, huella, ruta, herramienta, nombre, creado, usado, documento)"
                       " VALUES (?, ?, 'conversion-romanos', 'romanos', ?, ?, ?, '{}')", (i, f"h{i}", f"R{i}", MOMENTO, MOMENTO))
            if version > 1:
                db.execute("INSERT INTO proyectos (id, nombre, creado) VALUES (?, ?, ?)", (i * 3, f"Proyecto {i}", MOMENTO))
                db.execute("INSERT INTO secciones (id, proyecto, titulo) VALUES (?, ?, ?)", (i * 5, i * 3, f"Sección {i}"))
                db.execute("UPDATE ejercicios SET proyecto = ?, seccion = ? WHERE id = ?", (i * 3, i * 5, i * 2))
            if version > 2:
                db.execute("INSERT INTO referencias (resolucion, ejercicio, creado) VALUES (?, ?, ?)", (i, i * 2, MOMENTO))


def volcado(archivo, tablas=None):
    """Todo lo que hay dentro, esquema incluido; con ``tablas``, solo sus filas."""
    with closing(sqlite3.connect(archivo)) as db:
        if tablas:
            return {t: db.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in tablas}
        return [db.execute("PRAGMA user_version").fetchone()[0], *db.iterdump()]


class InstalacionTests(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        anterior(self.archivo)
        self.antes = volcado(self.archivo)

    def archivos(self):
        return sorted(ruta.name for ruta in self.carpeta.iterdir())

    def registros(self, archivo=None):
        with closing(sqlite3.connect(archivo or self.archivo)) as db:
            return db.execute("SELECT tabla, fila, numero, marca FROM instancias ORDER BY numero").fetchall()

    def falla(self, *esperado, cuaderno=None):
        """El cuaderno no se usa, dice por qué y sigue exactamente como estaba, sin restos junto a él."""
        with self.assertRaises(AlmacenExplicado) as error:
            (cuaderno or Almacen(self.archivo)).proyectos()
        for texto in (*esperado, "No cambió nada", "vuelve a cargar esta página"):
            self.assertIn(texto, str(error.exception))
        self.assertEqual(volcado(self.archivo), self.antes)
        self.assertEqual(self.archivos(), ["resoluciones.sqlite3"])

    def funciona(self):
        cuaderno = Almacen(self.archivo)
        self.assertEqual(len(cuaderno.proyectos()), 3)
        self.assertEqual(self.archivos(), ["resoluciones.sqlite3", "resoluciones.v3-respaldo.sqlite3"])
        self.assertEqual(volcado(self.carpeta / "resoluciones.v3-respaldo.sqlite3"), self.antes)
        return cuaderno

    # ---- Lo normal ----

    def test_cada_pieza_que_ya_existia_recibe_su_registro_y_nada_mas_cambia(self):
        negocio = volcado(self.archivo, NEGOCIO)
        cuaderno = self.funciona()
        self.assertEqual(volcado(self.archivo, NEGOCIO), negocio)
        self.assertEqual(self.antes[0], volcado(self.archivo)[0])  # sigue en la versión 3
        registros = self.registros()
        self.assertEqual([(tabla, fila) for tabla, fila, _, _ in registros],
                         [("ejercicios", 2), ("ejercicios", 4), ("ejercicios", 6), ("proyectos", 3), ("proyectos", 6),
                          ("proyectos", 9), ("secciones", 5), ("secciones", 10), ("secciones", 15)])
        self.assertEqual(len({marca for *_, marca in registros}), 9)
        for tabla, fila, numero, marca in registros:
            self.assertEqual(cuaderno.identidad(tabla, fila), f"{fila}:{numero}-{marca}")
        self.assertEqual({e["ident"] for e in cuaderno.ejercicios()}, {cuaderno.identidad("ejercicios", i) for i in (2, 4, 6)})
        Almacen(self.archivo).proyectos()  # y abrirlo otra vez no lo repite
        self.assertEqual(self.registros(), registros)
        self.assertEqual(len(self.archivos()), 2)

    def test_un_cuaderno_nuevo_nace_con_ellas_y_sin_copia(self):
        self.archivo.unlink()
        cuaderno = Almacen(self.archivo)
        ejercicio = cuaderno.crear_ejercicio("Primero")
        self.assertRegex(cuaderno.identidad("ejercicios", ejercicio), r"^1:1-[0-9a-f]{32}$")
        self.assertEqual(self.archivos(), ["resoluciones.sqlite3"])

    def test_el_registro_no_se_repite_aunque_si_el_numero(self):
        cuaderno, vistos = self.funciona(), set()
        for _ in range(4):
            proyecto = cuaderno.crear_proyecto("Uno")
            seccion, ejercicio = cuaderno.crear_seccion(proyecto, "Una"), cuaderno.crear_ejercicio("Uno", proyecto=proyecto)
            nuevos = {cuaderno.identidad(t, i) for t, i in (("proyectos", proyecto), ("secciones", seccion), ("ejercicios", ejercicio))}
            self.assertFalse(nuevos & vistos)
            vistos |= nuevos
            cuaderno.eliminar_ejercicios([ejercicio])
            cuaderno.eliminar_proyecto(proyecto)
        self.assertEqual(len({identidad.partition(":")[0] for identidad in vistos}), 3)  # siempre los mismos tres números

    def test_editar_mover_y_ordenar_no_cambian_la_identidad(self):
        cuaderno = self.funciona()
        antes = [cuaderno.identidad(t, i) for t, i in (("proyectos", 3), ("secciones", 5), ("ejercicios", 2))]
        cuaderno.editar_proyecto(3, "Otro nombre", 5)
        cuaderno.editar_seccion(5, "Otro título")
        cuaderno.editar_ejercicio(2, nombre="Otro", numero="7", enunciado="…")
        cuaderno.ubicar_ejercicios([2], 6, 10)
        cuaderno.activar(3)
        self.assertEqual([cuaderno.identidad(t, i) for t, i in (("proyectos", 3), ("secciones", 5), ("ejercicios", 2))], antes)

    def test_la_cadena_completa_desde_las_versiones_1_y_2(self):
        for version in (1, 2):
            with self.subTest(version=version):
                archivo = self.carpeta / f"v{version}.sqlite3"
                anterior(archivo, version)
                antes = volcado(archivo)
                cuaderno = Almacen(archivo)
                self.assertEqual(len(cuaderno.ejercicios()), 3)
                self.assertEqual(volcado(self.carpeta / f"v{version}.v{version}-respaldo.sqlite3"), antes)
                self.assertEqual(len(self.registros(archivo)), 3 if version == 1 else 9)
                self.assertEqual(cuaderno.sin_identidad, 0)

    def test_un_fallo_en_las_identidades_deshace_tambien_las_migraciones(self):
        archivo = self.carpeta / "v1.sqlite3"
        anterior(archivo, 1)
        antes = volcado(archivo)
        with patch.object(modulo, "_REGISTRO_HISTORICO", "SELECT * FROM no_existe;\n"), self.assertRaises(AlmacenExplicado):
            Almacen(archivo).listar()
        self.assertEqual(volcado(archivo), antes)
        self.assertEqual(self.archivos(), ["resoluciones.sqlite3", "v1.sqlite3"])
        self.assertEqual(len(Almacen(archivo).listar()), 3)

    # ---- Entero o nada ----

    def test_un_error_en_cualquier_orden_lo_deja_como_estaba(self):
        ordenes = list(modulo._sentencias(modulo._INSTANCIAS + modulo._REGISTRO_HISTORICO))
        self.assertEqual(len(ordenes), 7)
        for i in range(len(ordenes) + 1):
            with self.subTest(orden=i), patch.object(modulo, "_REGISTRO_HISTORICO", ""), patch.object(
                    modulo, "_INSTANCIAS", ";\n".join([*ordenes[:i], "SELECT * FROM no_existe", ""])):
                self.falla("no such table")
        self.funciona()

    def test_un_proceso_que_muere_a_medias(self):
        """Muere de verdad: al copiar, tras cambiar parte del archivo y justo antes de confirmar. El siguiente lo recupera."""
        momentos = {
            "copiando": "os.fsync = lambda n: os._exit(9)",
            "a mitad": "m._REGISTRO_HISTORICO = 'SELECT morir();'",
            "sin confirmar": "rotas = m._rotas; m._rotas = lambda db, veces=[]: (veces.append(0), len(veces) == 3 and os._exit(9), rotas(db))[2]",
        }
        procesos = {}
        for i, (momento, cambio) in enumerate(momentos.items()):
            archivo = self.carpeta / f"{i}" / "c.sqlite3"
            archivo.parent.mkdir()
            anterior(archivo, piezas=300)
            # Con una página de caché, SQLite escribe en el archivo antes de confirmar: solo lo deshace su diario.
            programa = (
                "import os, sqlite3, sys\nfrom frontend.web.calculadora.resoluciones import almacen as m\nabrir = sqlite3.connect\n"
                "def conectar(*a, **k):\n    db = abrir(*a, **k)\n    db.create_function('morir', 0, lambda: os._exit(9))\n"
                "    db.execute('PRAGMA cache_size = 1')\n    return db\n"
                f"sqlite3.connect = conectar\n{cambio}\nm.Almacen(sys.argv[1]).proyectos()")
            procesos[momento] = archivo, volcado(archivo), subprocess.Popen([sys.executable, "-c", programa, str(archivo)], cwd=RAIZ)
        for momento, (archivo, antes, proceso) in procesos.items():
            with self.subTest(momento=momento):
                self.assertEqual(proceso.wait(60), 9)
                self.assertEqual(archivo.with_name("c.sqlite3-journal").exists(), momento != "copiando")
                self.assertEqual((archivo.parent / "c.v3-respaldo.parcial").exists(), momento == "copiando")
                self.assertEqual(volcado(archivo), antes)
                cuaderno = Almacen(archivo)
                self.assertEqual((len(cuaderno.proyectos()), cuaderno.sin_identidad), (300, 0))
                copias = sorted(ruta.name for ruta in archivo.parent.iterdir() if ruta != archivo)
                self.assertEqual(copias, ["c.v3-respaldo.sqlite3"] if momento == "copiando" else ["c.v3-respaldo-2.sqlite3", "c.v3-respaldo.sqlite3"])
                for copia in copias:
                    self.assertEqual(volcado(archivo.with_name(copia)), antes)

    def test_varios_procesos_a_la_vez_lo_preparan_una_sola_vez(self):
        programa = ("import sys, time\nfrom frontend.web.calculadora.resoluciones.almacen import Almacen\n"
                    "print('listo', flush=True); sys.stdin.readline()\nc = Almacen(sys.argv[1], espera=30)\n"
                    "print(sorted(e['ident'] for e in c.ejercicios()))")
        procesos = [subprocess.Popen([sys.executable, "-c", programa, str(self.archivo)], cwd=RAIZ, text=True,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE) for _ in range(4)]
        for proceso in procesos:
            self.assertEqual(proceso.stdout.readline().strip(), "listo")
        for proceso in procesos:
            proceso.stdin.write("ya\n")
            proceso.stdin.flush()
        vistos = {proceso.communicate(timeout=60)[0] for proceso in procesos}
        self.assertEqual([proceso.returncode for proceso in procesos], [0] * 4)
        self.assertEqual(vistos, {f"{sorted(e['ident'] for e in self.funciona().ejercicios())}\n"})
        self.assertEqual(len(self.registros()), 9)

    def test_un_lector_que_no_suelta_el_archivo(self):
        with closing(sqlite3.connect(self.archivo)) as lector:
            lector.execute("BEGIN")
            lector.execute("SELECT * FROM ejercicios").fetchone()  # impide confirmar, no preparar
            with self.assertRaises(AlmacenExplicado) as error:
                Almacen(self.archivo, espera=0.2).proyectos()
            self.assertIn("otra ventana o programa lo está usando", str(error.exception))
            lector.rollback()
        self.assertEqual(volcado(self.archivo), self.antes)
        self.assertEqual(self.archivos(), ["resoluciones.sqlite3"])  # tampoco se acumulan copias de cada intento
        self.funciona()

    def test_un_lector_que_termina_a_tiempo_no_impide_nada(self):
        with closing(sqlite3.connect(self.archivo, check_same_thread=False)) as lector:
            lector.execute("BEGIN")
            lector.execute("SELECT * FROM ejercicios").fetchone()
            reloj = threading.Timer(0.5, lector.rollback)
            reloj.start()
            self.addCleanup(reloj.join)
            self.funciona()
            reloj.join()

    def test_otra_ventana_escribiendo(self):
        with closing(sqlite3.connect(self.archivo)) as otra:
            otra.execute("BEGIN IMMEDIATE")
            self.falla("otra ventana o programa lo está usando", cuaderno=Almacen(self.archivo, espera=0.2))
            otra.execute("INSERT INTO proyectos (nombre, creado) VALUES ('De la otra', 'x')")
            otra.commit()
        self.assertEqual(len(Almacen(self.archivo).proyectos()), 4)
        self.assertEqual(len(self.registros()), 10)

    def test_solo_lectura(self):
        os.chmod(self.archivo, stat.S_IREAD)
        try:
            self.falla("no hay permiso para modificar")
        finally:
            os.chmod(self.archivo, stat.S_IREAD | stat.S_IWRITE)
        self.funciona()

    def test_carpeta_en_la_que_no_se_puede_escribir(self):
        with patch.object(Path, "touch", side_effect=PermissionError(13, "denegado")):
            self.falla("no hay permiso para modificar", "Revisa los permisos")
        self.funciona()

    def test_sin_espacio(self):
        with self.subTest("para la copia"), patch.object(modulo.shutil, "disk_usage") as disco:
            disco.return_value.free = 1
            self.falla("no queda espacio en el disco", "Libera espacio")
        with self.subTest("para el cambio"), patch.object(modulo, "_INSTANCIAS", "PRAGMA max_page_count = 1;\n" + modulo._INSTANCIAS):
            self.falla("no queda espacio en el disco", "Libera espacio")  # SQLITE_FULL, el de verdad
        self.funciona()

    # ---- La copia ----

    def test_nunca_pisa_un_respaldo_ni_se_fia_de_que_exista(self):
        viejo = self.carpeta / "resoluciones.v3-respaldo.sqlite3"
        viejo.write_bytes(b"de otra vez")
        (self.carpeta / "resoluciones.v3-respaldo.parcial").write_bytes(b"resto de un intento")
        Almacen(self.archivo).proyectos()
        self.assertEqual(viejo.read_bytes(), b"de otra vez")
        self.assertEqual(self.archivos(), ["resoluciones.sqlite3", "resoluciones.v3-respaldo-2.sqlite3", viejo.name])
        self.assertEqual(volcado(self.carpeta / "resoluciones.v3-respaldo-2.sqlite3"), self.antes)

    def test_una_copia_mala_no_se_publica_ni_acusa_al_cuaderno(self):
        rotas = modulo._rotas
        casos = {"relaciones": patch.object(modulo, "_rotas", side_effect=[0, 1]),
                 "disco": patch.object(modulo.os, "fsync", side_effect=OSError(5, "error de entrada y salida")),
                 "copia dañada": patch.object(modulo, "_rotas", side_effect=[0, self.danado()])}
        for caso, fallo in casos.items():
            with self.subTest(caso=caso), fallo:
                self.falla("no pudo:")  # falla() comprueba que no se apartó ni quedó ningún resto
        self.assertIs(modulo._rotas, rotas)
        self.funciona()

    def danado(self):
        """El error que da SQLite al leer un archivo dañado."""
        malo = self.carpeta / "malo"
        malo.write_bytes(b"SQLite format 3\0" + b"\1" * 5000)
        try:
            with closing(sqlite3.connect(malo)) as db:
                db.execute("SELECT * FROM sqlite_master")
        except sqlite3.DatabaseError as error:
            self.assertTrue(modulo._es_corrupcion(error))
            return error
        finally:
            malo.unlink()

    def test_diario_wal_con_cambios_sin_volcar(self):
        """En WAL lo último confirmado puede no estar en el archivo principal: la copia lo lleva igualmente."""
        otra = sqlite3.connect(self.archivo)
        self.addCleanup(otra.close)
        otra.execute("PRAGMA journal_mode = WAL")
        otra.execute("PRAGMA wal_autocheckpoint = 0")
        with otra:
            otra.execute("INSERT INTO proyectos (id, nombre, creado) VALUES (50, 'Solo en el WAL', 'x')")
        self.assertNotIn(b"Solo en el WAL", self.archivo.read_bytes())
        cuaderno = Almacen(self.archivo)
        self.assertIn("Solo en el WAL", [p["nombre"] for p in cuaderno.proyectos()])
        self.assertIn(("proyectos", 50), [r[:2] for r in self.registros()])
        copia = self.carpeta / "resoluciones.v3-respaldo.sqlite3"
        self.assertIn(b"Solo en el WAL", copia.read_bytes())  # sola, sin su -wal
        with closing(sqlite3.connect(copia)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0], "delete")
        self.assertEqual(otra.execute("PRAGMA journal_mode").fetchone()[0], "wal")

    def test_una_relacion_rota_de_antes_no_lo_impide(self):
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE ejercicios SET proyecto = 999 WHERE id = 2")
        self.antes = volcado(self.archivo)
        self.funciona()

    # ---- Lo que no se entiende no se toca ----

    def test_un_registro_incompleto_o_alterado_no_se_usa_ni_se_arregla(self):
        self.funciona()
        bueno = self.archivo.read_bytes()
        for detalle, cambio in ALTERACIONES:
            with self.subTest(cambio=cambio):
                self.archivo.write_bytes(bueno)
                with closing(sqlite3.connect(self.archivo)) as db, db:
                    db.executescript(cambio)
                antes = self.archivo.read_bytes()
                with self.assertRaises(AlmacenExplicado) as error:
                    Almacen(self.archivo).proyectos()
                self.assertRegex(str(error.exception), rf"incompleto o alterado \(.*{detalle}.*\)")
                self.assertEqual(self.archivo.read_bytes(), antes)
                self.assertEqual(self.archivos(), ["resoluciones.sqlite3", "resoluciones.v3-respaldo.sqlite3"])
                respuesta = Client().get(CUADERNO)
                self.assertContains(respuesta, "Conserva ese archivo y sus respaldos", status_code=503)
                self.reiniciar()

    def test_un_cuaderno_mas_reciente_sigue_sin_tocarse(self):
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("PRAGMA user_version = 4")
        antes = self.archivo.read_bytes()
        with self.assertRaises(AlmacenFuturo):
            Almacen(self.archivo).proyectos()
        self.assertEqual(self.archivo.read_bytes(), antes)

    def test_el_esquema_publicado_no_cambia_sin_una_migracion(self):
        """Lo que se compara al abrir. Si esta huella cambia, los cuadernos ya preparados dejarían de abrirse."""
        texto = "\n".join(f"{nombre}: {orden}" for nombre, orden in sorted(modulo._IDENTIDADES.items()))
        self.assertEqual(hashlib.sha256(texto.encode()).hexdigest(), "1924ae560a2b2c204bcb72a088f6c1843fbf5795f029b4083d2a217c11f4109b")

    # ---- Una pieza sin registro ----

    def test_una_pieza_sin_registro_se_ve_pero_no_se_cambia(self):
        self.funciona()
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("DELETE FROM instancias WHERE tabla = 'ejercicios' AND fila = 4")
        self.reiniciar()
        cuaderno = almacen()
        ident = next(e["ident"] for e in cuaderno.ejercicios() if e["id"] == 4)
        self.assertEqual((cuaderno.sin_identidad, ident), (1, "4:"))
        with self.assertRaises(SinIdentidad):
            cuaderno.identidad("ejercicios", 4)
        referencia, = [r["ref"] for r in cuaderno.referencias() if r["ejercicio"] == 4]
        with self.assertRaises(SinIdentidad):
            cuaderno.lugar(referencia)
        navegador, antes = Navegador(), volcado(self.archivo)
        self.assertContains(navegador.get("/resoluciones/proyectos/6/"), "Un ejercicio, proyecto o sección no tiene el registro")
        for datos in ({"accion": "eliminar_ejercicios_confirmado", "sel": ident},
                      {"accion": "eliminar_ejercicios_confirmado", "sel": [un_ejercicio(2), ident]},
                      {"accion": "editar_ejercicio", "id": ident, "nombre": "Otro"},
                      {"accion": "anadir", "ids": f"1:{cuaderno.marca(1)}", "ejercicio": ident}):
            with self.subTest(datos=datos):
                respuesta = navegador.post(CUADERNO, datos, follow=True)
                self.assertContains(respuesta, "el cuaderno no tiene el registro que distingue")
                self.assertEqual(volcado(self.archivo), antes)  # ni un lote a medias ni un registro inventado
        self.assertContains(navegador.post(CUADERNO, {"accion": "editar_ejercicio", "id": un_ejercicio(2), "nombre": "Otro"},
                                           follow=True), "Guardaste los cambios")

    def test_una_pieza_sin_registro_tampoco_cambia_de_rebote(self):
        """Quitar su sección o su proyecto la llevaría a otro sitio (o la borraría) sin nombrarla."""
        self.funciona()
        cuaderno, navegador = almacen(), Navegador()
        otra = cuaderno.crear_seccion(6, "Otra")
        vecino = cuaderno.crear_ejercicio("Vecino", proyecto=6, seccion=10, numero="1")
        original = self.archivo.read_bytes()
        proyecto, seccion, segunda = un_proyecto(6), una_seccion(10), una_seccion(otra)
        quitar = {"accion": "eliminar_seccion", "id": seccion}
        eliminar = {"accion": "eliminar_proyecto_confirmado", "proyecto": proyecto}
        for falta, envios in {"tabla = 'ejercicios' AND fila = 4": {"su sección": quitar, "su proyecto": eliminar},
                              f"tabla = 'secciones' AND fila = {otra}": {"su proyecto": eliminar}}.items():
            with closing(sqlite3.connect(self.archivo)) as db, db:
                db.execute(f"DELETE FROM instancias WHERE {falta}")
            self.reiniciar()
            antes = volcado(self.archivo)
            for rebote, datos in envios.items():
                with self.subTest(falta=falta, se_quita=rebote):
                    self.assertContains(navegador.post(CUADERNO, datos, follow=True), "el cuaderno no tiene el registro que distingue")
                    self.assertEqual(volcado(self.archivo), antes)
            self.archivo.write_bytes(original)
        # Lo que no la toca sigue funcionando: la sección vacía, su vecino y el orden, que es de la lista.
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("DELETE FROM instancias WHERE tabla = 'ejercicios' AND fila = 4")
        self.reiniciar()
        sitio = lambda: next(e for e in almacen().ejercicios() if e["id"] == 4) | {"posicion": None}
        antes = sitio()
        for datos, logro in (({"accion": "eliminar_seccion", "id": segunda}, "Quitaste la sección"),
                             ({"accion": "editar_ejercicio", "id": un_ejercicio(vecino), "nombre": "Vecino", "numero": "1", "posicion": "1",
                               "posicion_actual": "2", "lista": un_lugar(6, 10)}, "Guardaste los cambios")):
            with self.subTest(control=logro):
                self.assertContains(navegador.post("/resoluciones/proyectos/6/", datos, follow=True), logro)
        self.assertEqual([e["id"] for e in almacen().ejercicios(6)], [vecino, 4])
        self.assertEqual(sitio(), antes)


class EnUsoTests(ProyectoCompleto):
    """El registro se altera con el cuaderno ya abierto y comprobado: ninguna escritura se fía de lo que vio al abrir."""

    def alterar(self, orden):
        """Desde otro programa: PyGebra nunca hace esto."""
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.executescript(orden)
        return self.archivo.read_bytes()

    def rechaza_todo(self, envios, alterado, detalle, archivos):
        """503 con el diagnóstico; ni una fila, ni una reparación, ni una copia."""
        for rotulo, envio in envios:
            with self.subTest(envio=rotulo):
                respuesta = self.enviar(envio)
                igual = self.archivo.read_bytes() == alterado
                self.archivo.write_bytes(alterado)
                self.assertTrue(igual, "escribió en el cuaderno")
                self.assertContains(respuesta, "Conserva ese archivo y sus respaldos", status_code=503)
                self.assertContains(respuesta, detalle, status_code=503)
                self.assertEqual(sorted(r.name for r in self.carpeta.iterdir()), archivos)

    def confirmacion(self):
        """La ventana vieja, con «¿Eliminar…?» abierto sobre el 5, el último."""
        pagina = self.pagina(self.url)
        dialogo = Pagina(self.enviar(pagina.envio(pagina.boton("Eliminar ejercicio", f"ejercicio-{self.cinco}-eliminar"))))
        return dialogo.envio(dialogo.boton("Eliminar", "confirmation"))

    def test_ninguna_alteracion_deja_escribir(self):
        pagina, original = self.pagina(self.url), self.archivo.read_bytes()
        archivos = sorted(r.name for r in self.carpeta.iterdir())
        envios = (("confirmar", self.confirmacion()), ("crear", pagina.envio(pagina.boton("Crear ejercicio"), nombre="Nuevo")),
                  ("sin nombrar nada", (CUADERNO, {"apertura": pagina.valor("apertura"),
                                                   "csrfmiddlewaretoken": pagina.valor("csrfmiddlewaretoken")})))
        for detalle, orden in ALTERACIONES:
            with self.subTest(orden=orden):
                self.rechaza_todo(envios, self.alterar(orden), detalle, archivos)
            self.archivo.write_bytes(original)
        self.acepta(envios[0][1], "Eliminaste 1 ejercicio")  # el control: con sus piezas intactas, la misma ventana

    def test_ningun_formulario_se_salta_la_comprobacion(self):
        paginas = [self.pagina(self.url), self.pagina()]
        archivos = sorted(r.name for r in self.carpeta.iterdir())
        alterado = self.alterar("DROP TRIGGER instancia_ejercicios")
        self.rechaza_todo([envio for pagina in paginas for envio in pagina.envios()], alterado, "instancia_ejercicios", archivos)

    def test_la_sustituta_y_sus_resoluciones_siguen_ahi(self):
        """Sin el disparador, quien hereda el número hereda también el registro, y la confirmación vieja lo nombraría.
        Se rechaza con la ventana abierta y al volver a abrir."""
        confirmar = self.confirmacion()
        archivos = sorted(r.name for r in self.carpeta.iterdir())
        # La otra ventana tampoco puede crear una sustituta así: su primera escritura ya se rechaza.
        alterado = self.alterar("DROP TRIGGER instancia_ejercicios")
        self.rechaza_todo([("la otra ventana elimina", confirmar)], alterado, "instancia_ejercicios", archivos)
        # Aunque la creara otro programa.
        alterado = self.alterar(f"""PRAGMA foreign_keys = ON;
            DELETE FROM ejercicios WHERE id = {self.cinco};
            INSERT INTO ejercicios (id, nombre, proyecto, seccion, numero, enunciado, posicion, creado)
                VALUES ({self.cinco}, 'Sustituta', {self.practica}, {self.taller}, '5', 'Texto', 1, '{MOMENTO}');
            INSERT INTO referencias (resolucion, ejercicio, creado) VALUES ({self.ficha}, {self.cinco}, '{MOMENTO}');""")
        ident = next(e["ident"] for e in almacen().ejercicios() if e["nombre"] == "Sustituta")
        self.assertEqual([ident], confirmar[1]["sel"], "la confirmación vieja nombra a la sustituta")
        for ventana in ("abierta", "vuelta a abrir"):
            with self.subTest(ventana=ventana):
                self.rechaza_todo([("confirmar", confirmar)], alterado, "instancia_ejercicios", archivos)
            self.reiniciar()
        with closing(sqlite3.connect(self.archivo)) as db:
            self.assertEqual(db.execute("SELECT e.nombre, r.resolucion FROM ejercicios e JOIN referencias r ON r.ejercicio = e.id WHERE e.id = ?",
                                        (self.cinco,)).fetchall(), [("Sustituta", self.ficha)])

    def test_un_calculo_tampoco_se_guarda_y_el_resultado_se_ve(self):
        self.pagina()
        alterado = self.alterar("DROP TRIGGER instancia_ejercicios")
        campos = {"csrfmiddlewaretoken": self.pagina(ROMANOS).valor("csrfmiddlewaretoken"), "direccion": "decimal_a_romano", "numero": "21"}
        respuesta = self.vieja.post(ROMANOS, campos)
        self.assertContains(respuesta, "XXI")
        self.assertEqual(respuesta.context_data["resolucion_cuaderno"]["estado"], "no_guardada")
        self.assertEqual(self.archivo.read_bytes(), alterado)

    def test_si_faltan_todas_las_piezas_solo_las_prepara_al_abrir(self):
        """Es lo que se ve si se restaura encima una copia de antes de las identidades: en uso no se instala nada."""
        confirmar = self.confirmacion()
        archivos = sorted(r.name for r in self.carpeta.iterdir())
        self.rechaza_todo([("confirmar", confirmar)], self.alterar(SIN_NINGUNA), "instancias", archivos)
        self.reiniciar()
        self.assertContains(self.enviar(confirmar), AVISO_APERTURA)
        self.assertIn(self.cinco, [e["id"] for e in almacen().ejercicios()])
        self.assertIn("resoluciones.v3-respaldo.sqlite3", [r.name for r in self.carpeta.iterdir()])

    def test_si_otra_ventana_mas_reciente_lo_actualizo(self):
        confirmar = self.confirmacion()
        alterado = self.alterar("PRAGMA user_version = 4")
        self.assertContains(self.enviar(confirmar), "una versión más reciente de PyGebra", status_code=503)
        self.assertEqual(self.archivo.read_bytes(), alterado)


class AperturaTests(CuadernoTemporal, SimpleTestCase):
    """Una página de otra apertura no escribe, aunque lo que nombra exista con la misma identidad."""

    def setUp(self):
        super().setUp()
        cuaderno = almacen()
        self.proyecto = cuaderno.crear_proyecto("Práctica")
        self.seccion = cuaderno.crear_seccion(self.proyecto, "Primera")
        cuaderno.crear_seccion(self.proyecto, "Segunda")
        for nombre in ("Uno", "Dos"):
            cuaderno.crear_ejercicio(nombre, proyecto=self.proyecto, seccion=self.seccion)
        cuaderno.activar(self.proyecto, 1)
        self.url = f"/resoluciones/proyectos/{self.proyecto}/"
        self.navegador = Client()
        self.ficha = self.resolver("7")
        cuaderno.anadir([self.ficha], 1)

    def resolver(self, numero):
        respuesta = Client().post(ROMANOS, {"direccion": "decimal_a_romano", "numero": numero})
        return respuesta.context_data["resolucion_cuaderno"]["id"]

    def estado(self):
        return volcado(self.archivo, NEGOCIO)

    def viejas(self):
        """Todos los envíos posibles desde las páginas abiertas ahora."""
        paginas = [self.url, CUADERNO, f"{ROMANOS}?resolucion={self.ficha}"]
        return [(f"{url} · {rotulo}", envio) for url in paginas
                for rotulo, envio in Pagina(self.navegador.get(url)).envios() if envio[0].startswith(CUADERNO)
                and not envio[0].startswith("/resoluciones/exportar/")]

    def ninguna_escribe(self, envios):
        self.assertGreater(len(envios), 60)
        antes = self.estado()
        for rotulo, (url, datos) in envios:
            with self.subTest(envio=rotulo):
                respuesta = self.navegador.post(url, datos, follow=True)
                self.assertContains(respuesta, AVISO_APERTURA)
                self.assertEqual(self.estado(), antes)

    def renombrar(self, nombre):
        pagina = Pagina(self.navegador.get(CUADERNO))
        boton = next(b for b in pagina.botones if pagina.envio(b)[1].get("accion") == ["editar_proyecto"])
        return pagina.envio(boton, nombre=[nombre])

    def test_al_reiniciar_la_aplicacion(self):
        envios = self.viejas()
        self.reiniciar()
        self.ninguna_escribe(envios)

    def test_una_copia_exacta_restaurada_con_todo_cerrado(self):
        """Trae las mismas identidades que el original: solo la apertura, que no está en el archivo, las separa."""
        copia = self.archivo.read_bytes()
        identidades = {e["ident"] for e in almacen().ejercicios()}
        envios = self.viejas()
        almacen().crear_ejercicio("Después de la copia")
        self.reiniciar()
        self.archivo.write_bytes(copia)
        self.assertEqual({e["ident"] for e in almacen().ejercicios()}, identidades)
        self.ninguna_escribe(envios)
        url, datos = self.renombrar("Tras recargar")
        self.assertContains(self.navegador.post(url, datos, follow=True), "Guardaste los cambios del proyecto")

    def test_al_usar_otro_cuaderno(self):
        envios, otro = self.viejas(), self.carpeta / "otro.sqlite3"
        otro.write_bytes(self.archivo.read_bytes())
        with override_settings(RESOLUCIONES_ARCHIVO=str(otro)):
            self.archivo, original = otro, self.archivo
            self.ninguna_escribe(envios)
        self.archivo = original

    def test_al_apartar_un_archivo_danado_y_empezar_otro(self):
        """El mecanismo automático, con la aplicación abierta y sin que nadie la reinicie."""
        envios = self.viejas()
        with open(self.archivo, "rb+") as archivo:
            archivo.write(b"\0" * 4096)
        self.navegador.get(CUADERNO)  # esta lectura lo descubre y la siguiente apertura lo aparta
        self.assertEqual(self.navegador.get(CUADERNO).status_code, 200)
        self.assertEqual(len(list(self.carpeta.glob("*.apartado-*"))), 1)
        self.assertEqual(almacen().ejercicios(), [])
        self.ninguna_escribe(envios)

    def lo_aparta_otra_ventana(self):
        with open(self.archivo, "rb+") as archivo:
            archivo.write(b"\0" * 4096)
        otra = Almacen(self.archivo)
        self.assertEqual(otra.proyectos(), [])
        self.assertIsNotNone(otra.apartado)
        return otra

    def test_si_lo_aparta_otro_proceso(self):
        """Este proceso no hizo nada: descubre que el archivo es otro la próxima vez que lo abre."""
        envios = self.viejas()
        otro = self.lo_aparta_otra_ventana()
        proyecto = otro.crear_proyecto("Heredero")
        self.assertEqual(proyecto, self.proyecto)
        self.ninguna_escribe(envios)

    def test_las_demas_ventanas_y_las_operaciones_normales_no_la_cambian(self):
        vieja = self.renombrar("Desde la primera ventana")
        apertura = vieja[1]["apertura"]
        for nombre in ("Dos", "Tres"):
            otra = self.renombrar(nombre)
            self.assertEqual(otra[1]["apertura"], apertura)
            self.assertContains(Client().post(*otra, follow=True), "Guardaste los cambios del proyecto")
        self.resolver("8")
        almacen().eliminar_ejercicios([2])
        self.assertContains(self.navegador.post(*vieja, follow=True), "Guardaste los cambios del proyecto")
        self.assertEqual(almacen().proyectos()[0]["nombre"], "Desde la primera ventana")

    def test_ausente_vacia_o_inventada(self):
        url, datos = self.renombrar("No")
        antes = self.estado()
        for valor in (None, "", "None", "0" * 16):
            with self.subTest(valor=valor):
                envio = {clave: v for clave, v in datos.items() if clave != "apertura"} | ({} if valor is None else {"apertura": valor})
                self.assertContains(self.navegador.post(url, envio, follow=True), AVISO_APERTURA)
                self.assertEqual(self.estado(), antes)

    def test_todos_los_formularios_del_cuaderno_la_llevan(self):
        """Uno nuevo que se olvide de ella no funcionaría nunca; aquí se sabe antes."""
        plantillas = Path(modulo.__file__).parent.parent / "templates"
        formularios = 0
        for ruta in plantillas.rglob("*.html"):
            for forma in re.findall(r"<form\b[^>]*method=\"post\".*?</form>", ruta.read_text("utf-8"), re.S):
                accion = re.search(r"action=\"([^\"]*)\"", forma)
                if ruta.name != "exportar.html" and ("{{ pagina }}" in accion[1] or "'calculadora:resoluciones'" in accion[1]
                                                     or 'name="resolucion"' in forma):
                    formularios += 1
                    self.assertIn('name="apertura" value="{{ apertura_cuaderno }}"', forma, ruta.name)
        self.assertEqual(formularios, 33)

    def test_si_el_archivo_cambia_mientras_se_arma_la_pagina(self):
        """La página mezcla lo leído antes y después: lleva la apertura con la que empezó y no puede escribir."""
        leer, cuaderno = Almacen.proyectos, almacen()

        def cambiar(almacen_):
            datos = leer(almacen_)
            if not list(self.carpeta.glob("*.apartado-*")):
                self.lo_aparta_otra_ventana().crear_proyecto("Heredero")
            return datos

        with patch.object(Almacen, "proyectos", cambiar):
            url, datos = self.renombrar("No")
        self.assertContains(self.navegador.post(url, datos, follow=True), AVISO_APERTURA)
        self.assertEqual([p["nombre"] for p in cuaderno.proyectos()], ["Heredero"])

    def test_cuaderno_no_disponible(self):
        with patch.object(Almacen, "_abrir", side_effect=sqlite3.OperationalError("bloqueado")):
            pagina = Pagina(self.navegador.get(ROMANOS))
        self.assertNotIn("name=\"apertura\" value=\"None\"", pagina.html)
        self.assertEqual(almacen().apertura(), "")

    def test_no_se_anuncia_nada_que_no_llegara_a_confirmarse(self):
        """Un número cuya alta se deshizo vuelve a darse: no puede haber salido en ninguna página."""
        pagina = Pagina(self.navegador.get(self.url))
        url, datos = pagina.envio(pagina.boton("Crear ejercicio"), nombre=["Nuevo"], activar=["1"])
        almacen().espera = 0.2
        with closing(sqlite3.connect(self.archivo)) as lector:
            lector.execute("BEGIN")
            lector.execute("SELECT * FROM ejercicios").fetchone()
            respuesta = self.navegador.post(url, datos)
            lector.rollback()
        self.assertEqual(respuesta.status_code, 503)
        self.assertNotContains(respuesta, "ejercicio-3", status_code=503)
        self.assertEqual(len(almacen().ejercicios()), 2)
        self.assertEqual(almacen().crear_ejercicio("El siguiente"), 3)

    def test_exigir_apertura_mira_la_conexion_que_escribe(self):
        cuaderno = almacen()
        cuaderno.empezar_pagina()
        cuaderno.activo()
        apertura = cuaderno.apertura()
        with cuaderno.transaccion():
            cuaderno.exigir_apertura(apertura)
        self.lo_aparta_otra_ventana()
        with self.assertRaises(OtraApertura), cuaderno.transaccion():
            cuaderno.exigir_apertura(apertura)  # aunque esta página la leyera al empezar


class EstadisticaTests(CuadernoTemporal, SimpleTestCase):
    """La tabla archivada guarda después la interpretación y los colores: su hoja también caduca."""
    RUTA = "/estadistica/frecuencias/"

    def test_la_hoja_de_otra_apertura_no_escribe_y_no_pierde_el_texto(self):
        navegador = Client()
        respuesta = navegador.post(self.RUTA, {"variable": "V", "tipo": "nominal", "datos": "a\nb\na\n", "decimal": "punto", "accion": "calcular"})
        pagina, ficha = Pagina(respuesta), respuesta.context_data["resolucion_cuaderno"]["id"]
        url, nota = pagina.envio(pagina.boton("Guardar interpretación"), interpretacion=["Texto 713"])
        colores = nota | {"aplicar": ["1"], "paleta": ["pygebra"], "modo": ["unico"]}
        documento = almacen().obtener(ficha)[1]
        self.reiniciar()
        for datos in (nota, colores):
            with self.subTest(aplicar="aplicar" in datos):
                respuesta = navegador.post(url, datos)
                self.assertContains(respuesta, "Esta hoja se cargó antes de que el cuaderno se volviera a abrir")
                self.assertContains(respuesta, "Texto 713")
                self.assertNotContains(respuesta, "Guardar interpretación")
        respuesta = navegador.post(url, colores, headers={"x-requested-with": "fetch"})
        self.assertContains(respuesta, "abre la tabla otra vez", status_code=409)
        self.assertEqual(almacen().obtener(ficha)[1], documento)
        pagina = Pagina(navegador.get(f"{self.RUTA}?resolucion={ficha}"))
        navegador.post(*pagina.envio(pagina.boton("Guardar interpretación"), interpretacion=["Texto 713"]))
        self.assertIn("Texto 713", almacen().obtener(ficha)[1])
