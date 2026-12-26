"""Un cuaderno dañado que varias ventanas descubren a la vez: se aparta una sola vez y no se pierde nada.

Las ventanas son procesos de verdad. Solo se controlan dos cosas: cuándo pasa cada uno de verlo dañado a apartarlo
(espera una línea) y la hora que ve, porque el nombre del apartado la lleva.
"""

import os
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from frontend.web.calculadora.resoluciones import almacen as modulo
from frontend.web.calculadora.resoluciones.almacen import Almacen, AlmacenNoDisponible
from tests.test_resoluciones import CuadernoTemporal
from tests.test_resoluciones_instancias import RAIZ, anterior

VENTANA = """
import os, sys
from datetime import datetime
from pathlib import Path
from frontend.web.calculadora.resoluciones import almacen as m
archivo, segundo, nombre, muere = sys.argv[1:]
class Reloj(datetime):
    @classmethod
    def now(cls, tz=None): return cls(2026, 12, 25, 23, 0, int(segundo))
m.datetime = Reloj
apartar, renombrar = m.Almacen._apartar, Path.rename
def con_barrera(self):
    print("dañado", flush=True)
    sys.stdin.readline()
    return apartar(self)
m.Almacen._apartar = con_barrera
def morir(origen, destino):
    if muere == "después": renombrar(origen, destino)
    os._exit(9)
if muere: Path.rename = morir
c = m.Almacen(archivo, espera=30)
with c.transaccion():
    c.crear_ejercicio("E " + nombre, c.crear_proyecto(nombre))
print(c.apartado and c.apartado.name)
"""


class RecuperacionTests(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.preparar(self.archivo)

    def preparar(self, archivo):
        """Un cuaderno con su respaldo de la versión anterior, que después se daña."""
        archivo.parent.mkdir(exist_ok=True)
        anterior(archivo)
        Almacen(archivo).crear_proyecto("Antes del daño")
        with open(archivo, "rb+") as abierto:
            abierto.write(b"DAMAGED-SQLITE!!")
        self.archivo, self.danado = archivo, archivo.read_bytes()
        self.respaldo = archivo.with_name("resoluciones.v3-respaldo.sqlite3").read_bytes()

    def archivos(self):
        """Lo que hay en la carpeta, menos el archivo vacío del turno (y el diario que deja quien muere con él)."""
        return {ruta.name: ruta.read_bytes() for ruta in self.archivo.parent.iterdir() if ruta.is_file() and ".lock" not in ruta.name}

    def ventana(self, nombre, segundo=0, muere=""):
        """Un proceso que ya vio el archivo dañado y todavía no lo tocó."""
        proceso = subprocess.Popen([sys.executable, "-X", "utf8", "-c", VENTANA, str(self.archivo), str(segundo), nombre, muere],
                                   cwd=RAIZ, text=True, encoding="utf-8", stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(proceso.kill)
        self.assertEqual(proceso.stdout.readline().strip(), "dañado")
        return proceso

    def sigue(self, *procesos):
        for proceso in procesos:
            proceso.stdin.write("ya\n")
            proceso.stdin.flush()
        salidas = [proceso.communicate(timeout=60)[0].strip() for proceso in procesos]
        self.assertEqual([proceso.returncode for proceso in procesos], [0] * len(procesos))
        return salidas

    def comprobar(self, proyectos, apartados=1):
        """El activo está sano y tiene todo lo nuevo; el dañado y el respaldo siguen byte por byte."""
        with closing(sqlite3.connect(self.archivo)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertCountEqual(db.execute("SELECT p.nombre, e.nombre FROM proyectos p LEFT JOIN ejercicios e ON e.proyecto = p.id").fetchall(),
                                  [(nombre, f"E {nombre}") for nombre in proyectos])
        archivos = self.archivos()
        self.assertEqual([datos for nombre, datos in archivos.items() if ".apartado-" in nombre and nombre.endswith(".sqlite3")],
                         [self.danado] * apartados)
        self.assertEqual(archivos["resoluciones.v3-respaldo.sqlite3"], self.respaldo)

    # ---- Varias ventanas ----

    def test_la_retrasada_no_aparta_el_nuevo_ni_pisa_el_danado(self):
        for caso, segundo in {"mismo segundo": 0, "segundos distintos": 1}.items():
            with self.subTest(caso=caso):
                self.preparar(self.carpeta / str(segundo) / "resoluciones.sqlite3")
                primera, retrasada = self.ventana("Primera"), self.ventana("Retrasada", segundo)
                self.assertEqual(self.sigue(primera), ["resoluciones.apartado-20261225-230000.sqlite3"])
                self.comprobar(["Primera"])
                salida = self.sigue(retrasada)
                self.comprobar(["Primera", "Retrasada"])
                self.assertEqual(salida, ["None"])

    def test_todas_a_la_vez(self):
        nombres = ["Una", "Dos", "Tres", "Cuatro"]
        salidas = self.sigue(*[self.ventana(nombre) for nombre in nombres])
        self.comprobar(nombres)
        self.assertCountEqual(salidas, ["None"] * 3 + ["resoluciones.apartado-20261225-230000.sqlite3"])

    # ---- Fallos a medias ----

    def test_una_ventana_que_muere_apartandolo(self):
        """Antes o después de cambiarle el nombre, con un diario al lado. Al volver a abrir no falta nada."""
        for muere in ("antes", "después"):
            with self.subTest(muere=muere):
                self.preparar(self.carpeta / muere / "resoluciones.sqlite3")
                diario = b"\0" + b"paginas anteriores" * 100  # SQLite no lo aplica, pero lo borraría al empezar otro
                self.archivo.with_name("resoluciones.sqlite3-journal").write_bytes(diario)
                proceso = self.ventana("No llega", muere=muere)
                proceso.communicate("ya\n", timeout=60)
                self.assertEqual(proceso.returncode, 9)
                apartado = "resoluciones.apartado-20261225-230000.sqlite3"
                queda = {"resoluciones.sqlite3" if muere == "antes" else apartado: self.danado,
                         "resoluciones.sqlite3-journal": diario, f"{apartado}-journal": diario}
                self.assertEqual(self.archivos(), queda | {"resoluciones.v3-respaldo.sqlite3": self.respaldo})

                with patch.object(modulo, "datetime") as reloj:  # la app vuelve a abrir en el mismo segundo
                    reloj.now.return_value = datetime(2026, 12, 25, 23)
                    cuaderno = Almacen(self.archivo, espera=1)
                    cuaderno.crear_ejercicio("E Al volver", cuaderno.crear_proyecto("Al volver"))
                self.comprobar(["Al volver"])
                if muere == "antes":  # su copia suelta del diario no se pisa: el par completo lleva el nombre siguiente
                    apartado = "resoluciones.apartado-20261225-230000-2.sqlite3"
                self.assertEqual((self.archivos()[apartado], self.archivos()[f"{apartado}-journal"]), (self.danado, diario))
                self.assertNotIn("resoluciones.sqlite3-journal", self.archivos())

    def no_se_puede(self, espera=5):
        antes = self.archivos()
        with self.assertRaises(AlmacenNoDisponible):
            Almacen(self.archivo, espera=espera).proyectos()
        self.assertEqual(self.archivos(), antes)

    def test_si_no_se_puede_apartar_todo_sigue_en_su_sitio(self):
        self.archivo.with_name("resoluciones.sqlite3-journal").write_bytes(b"\0diario")
        fallos = {"sin permiso": patch.object(Path, "rename", side_effect=PermissionError(13, "denegado")),
                  "sin espacio para el diario": patch.object(modulo.os, "fsync", side_effect=OSError(28, "sin espacio"))}
        for caso, fallo in fallos.items():
            with self.subTest(caso=caso), fallo:
                self.no_se_puede()
        with self.subTest("otra ventana lo está apartando"), closing(sqlite3.connect(self.archivo.with_suffix(".lock"))) as otra:
            otra.execute("BEGIN EXCLUSIVE")
            self.no_se_puede(espera=0.1)
        self.assertEqual(Almacen(self.archivo).proyectos(), [])
        self.comprobar([])

    @unittest.skipUnless(os.name == "nt", "solo Windows impide renombrar un archivo abierto")
    def test_abierto_por_otro_programa(self):
        with open(self.archivo, "rb"):
            self.no_se_puede()
        self.assertEqual(Almacen(self.archivo).proyectos(), [])
        self.comprobar([])

    def test_nunca_pisa_un_apartado_anterior(self):
        previos = {"resoluciones.apartado-20261225-230000.sqlite3": b"de otra vez",
                   "resoluciones.apartado-20261225-230000-2.sqlite3-wal": b"diario suelto"}
        for nombre, datos in previos.items():
            self.archivo.with_name(nombre).write_bytes(datos)
        with patch.object(modulo, "datetime") as reloj:
            reloj.now.return_value = datetime(2026, 12, 25, 23)
            cuaderno = Almacen(self.archivo)
            cuaderno.proyectos()
        self.assertEqual(cuaderno.apartado.name, "resoluciones.apartado-20261225-230000-3.sqlite3")
        self.assertEqual(cuaderno.apartado.read_bytes(), self.danado)
        self.assertEqual(self.archivos() | previos, self.archivos())
