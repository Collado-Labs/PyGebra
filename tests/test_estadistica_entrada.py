"""Contrato de las etiquetas: docs/estadistica-entrada.md. Datos inventados."""

import json
import random
import re
import shutil
import subprocess
import sys
import unicodedata
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

from django.test import SimpleTestCase

from backend.estadistica import MAX_NORMALIZABLE, normalizar_etiqueta, tabla_frecuencias
from frontend.web.calculadora.exportacion import fuente, modelo
from frontend.web.calculadora.forms_estadistica import FrecuenciasForm, sin_asignar
from frontend.web.calculadora.resoluciones.almacen import almacen
from frontend.web.calculadora.servicios_estadistica import MAX_ETIQUETA, MAX_OBSERVACIONES, texto_de
from tests.test_estadistica_web import RUTA, HojaTests, archivo, errores
from tests.test_exportacion import opciones
from tests.test_vectores_web import setUpModule, tearDownModule  # noqa: F401 (respuestas con `context`)

SI = "Sí"
SI_NFD = unicodedata.normalize("NFD", SI)
ZWSP, BOM, NBSP, ZWJ = "\u200b", "\ufeff", "\u00a0", "\u200d"
INVISIBLE = f" {ZWSP}{NBSP}{BOM}\u2003{ZWSP} "
PROGRAMADORA = f"👩{ZWJ}💻"
NODE = shutil.which("node")
RUNNER = Path(__file__).with_name("estadistica_entrada_runner.mjs")
# Lo que Unicode 16 iguala y 15.1 no (inventario de la auditoría): cada escritura larga y su forma compuesta.
NUEVAS_COMPOSICIONES = [tuple("".join(chr(int(p, 16)) for p in lado.split()) for lado in par.split("=")) for par in (
    "105D2 0307=105C9", "105DA 0307=105E4", "11382 113C9=11383", "11384 113BB=11385", "1138B 113C2=1138E",
    "11390 113C9=11391", "113C2 113C2=113C5", "113C2 113B8=113C7", "113C2 113C9=113C8", "1611E 1611E=16121",
    "1611E 16129=16122", "1611E 1611F=16123", "16129 1611F=16124", "1611E 16120=16125", "1611E 1611E 1611F=16126",
    "1611E 16129 1611F=16127", "1611E 1611E 16120=16128", "16D67 16D67=16D68", "16D63 16D67=16D69",
    "16D63 16D67 16D67=16D6A")]
# Todo lo que Python o JavaScript consideran espacio, los dos invisibles del contrato y otros que no se quitan.
BORDES = [chr(i) for i in range(0x3100) if chr(i).isspace() and chr(i) not in "\r\n"] + list(
    f"{ZWSP}{BOM}\x00\x07\x08\x1b\x7f\x9f\xad\u180e\u200c{ZWJ}\u200e\u2060")


def filas(tabla):
    return [(f["valor"], f["absoluta"]) for f in tabla["filas"]]


def recuento(tabla):
    return tabla["total"], tabla["validos"], tabla["ausentes"]


@contextmanager
def contrato_anterior():
    """La lectura de celdas anterior (solo ``strip``), para archivar fichas como las de antes."""
    with patch("backend.estadistica.normalizar_etiqueta", str.strip, create=True), \
         patch("frontend.web.calculadora.servicios_estadistica.normalizar_etiqueta", str.strip, create=True):
        yield


def datos_de(formulario):
    """Lo que manda la hoja reabierta si se vuelve a pulsar «Crear tabla»."""
    return {campo: formulario[campo].value() or "" for campo in formulario.fields} | {"accion": "calcular"}


class MotorTests(SimpleTestCase):
    def test_una_celda_invisible_es_ausente_y_no_se_pierde(self):
        for celda in (ZWSP, BOM, INVISIBLE, "", None):
            with self.subTest(celda=ascii(celda)):
                tabla = tabla_frecuencias([SI, celda, SI], tipo="nominal")
                self.assertEqual(recuento(tabla), (3, 2, 1))
                self.assertEqual(filas(tabla), [(SI, 2)])

    def test_dos_escrituras_de_la_misma_etiqueta_se_cuentan_juntas(self):
        tabla = tabla_frecuencias([SI, SI_NFD, f"{BOM}{SI}{INVISIBLE}", "Si", "sí"], tipo="nominal")
        self.assertEqual(filas(tabla), [(SI, 3), ("Si", 1), ("sí", 1)])

    def test_no_se_mezcla_lo_que_es_distinto(self):
        distintas = ["01", "1", "１", "①", "A", "Ａ", "a b", f"a{NBSP}b", f"a{ZWSP}b", f"a{BOM}b", "ab", PROGRAMADORA, "👩💻"]
        self.assertEqual(filas(tabla_frecuencias(distintas, tipo="nominal")), [(v, 1) for v in distintas])

    def test_un_texto_demasiado_largo_para_normalizarse_no_se_cuenta(self):
        # NFC es cuadrático con marcas combinantes: un texto hostil ni se normaliza ni entra sin normalizar.
        hostil = "e" + "\u0301\u0323" * 100_000
        self.assertEqual(normalizar_etiqueta(f"{ZWSP}{hostil} "), hostil)
        with self.assertRaisesRegex(ValueError, "Celda 2: supera"):
            tabla_frecuencias(["a", hostil], tipo="nominal")
        with self.assertRaisesRegex(ValueError, "admite hasta"):
            tabla_frecuencias([], tipo="ordinal", orden=[hostil])
        limite = "x" * MAX_NORMALIZABLE
        self.assertEqual(filas(tabla_frecuencias([f" {limite}{ZWSP}"], tipo="nominal")), [(limite, 1)])

    def test_la_escala_usa_el_mismo_contrato(self):
        tabla = tabla_frecuencias([SI, f"{ZWSP}No"], tipo="ordinal", orden=[f"No{BOM}", SI_NFD])
        self.assertEqual(filas(tabla), [("No", 1), (SI, 1)])
        for orden in ([SI, SI_NFD], ["No", f"No{ZWSP}"]):
            with self.subTest(orden=ascii(orden)), self.assertRaisesRegex(ValueError, "repetidas"):
                tabla_frecuencias([], tipo="ordinal", orden=orden)
        with self.assertRaisesRegex(ValueError, "texto no vacío"):
            tabla_frecuencias([], tipo="ordinal", orden=["No", INVISIBLE])


class EntradaTests(HojaTests):
    def resultado(self, *args, **otros):
        respuesta = self.calcular(*args, **otros)
        self.assertEqual(errores(respuesta), {})
        return respuesta.context["resultado"], respuesta.context["resolucion_cuaderno"]

    def entrada(self, identificador):
        return json.loads(almacen().obtener(identificador)[1])["entrada"]

    def test_escrito_a_mano_o_pegado(self):
        for texto in (f"{SI}\n{ZWSP}\n{SI}\n", f"{BOM}{SI}\r\n{INVISIBLE}\r\n{SI_NFD}{ZWSP}\r\n", f"{SI}\r{BOM}\r{SI}"):
            with self.subTest(texto=ascii(texto)):
                tabla, aviso = self.resultado(datos=texto)
                self.assertEqual(recuento(tabla), (3, 2, 1))
                self.assertEqual([(f["rotulo"], f["absoluta"], f["porcentaje"]) for f in tabla["filas"]], [(SI, 2, "100.00")])
                self.assertEqual(self.entrada(aviso["id"])["datos"], [SI, "", SI])
        self.assertEqual(len(almacen().listar()), 1)

    def test_csv_vista_previa_columna_y_calculo_coinciden_con_lo_escrito(self):
        celdas = [f"{BOM}{SI}", INVISIBLE, SI_NFD, "01", "1", f"a{ZWSP}b"]
        limpias = [SI, "", SI, "01", "1", f"a{ZWSP}b"]
        directa, aviso = self.resultado(limpias, variable="Dato")
        varias = "".join(f"7{{s}}{celda}\n" for celda in celdas)
        casos = {
            "coma": ("id,Dato\n" + varias.format(s=","), "1", ""),
            "punto y coma con BOM": (BOM + "id;Dato\n" + varias.format(s=";"), "1", ""),
            "BOM repetido": (BOM + BOM + "Dato;id\n" + "".join(f"{c};7\n" for c in celdas), "0", ""),
            "tabulador en UTF-16": (("id\tDato\n" + varias.format(s="\t")).encode("utf-16"), "1", ""),
            "una sola columna": ("Dato\n" + "".join(f"{c}\n" for c in celdas), "0", "ninguno"),
        }
        for nombre, (contenido, columna, separador) in casos.items():
            with self.subTest(archivo=nombre):
                previa = self.cliente.post(RUTA, {"accion": "previsualizar", "archivo": archivo(contenido), "separador": separador})
                self.assertEqual(previa.context["csv"]["error"], "")
                lectura = previa.context["csv"]["lectura"]
                elegida = lectura["columnas"][int(columna)]
                self.assertEqual((elegida["celdas"], elegida["blancos"], elegida["distintos"]), (limpias, 1, 4))
                self.assertEqual([fila[int(columna)] for fila in lectura["previas"]], limpias)
                usada = self.cliente.post(RUTA, {"accion": "usar", "csv": previa.context["lector"]["csv"].value(),
                                                 "columna": columna, "separador": separador})
                self.assertEqual(usada.context["form"]["datos"].value(), texto_de(limpias))
                tabla, otro = self.resultado(datos=usada.context["form"]["datos"].value(), variable="Dato")
                self.assertEqual(tabla, directa)
                self.assertEqual(otro["id"], aviso["id"])
        self.assertEqual(len(almacen().listar()), 1)

    def test_un_invisible_no_esconde_un_tabulador_ni_un_salto_de_una_celda_importada(self):
        def importar(celda):
            previa = self.cliente.post(RUTA, {"accion": "previsualizar", "archivo": archivo(f'{BOM}V,K\r\n"{celda}",o\r\n'),
                                             "separador": "coma"})
            self.assertEqual(previa.context["csv"]["error"], "")
            usada = self.cliente.post(RUTA, {"accion": "usar", "csv": previa.context["lector"]["csv"].value(),
                                             "columna": "0", "separador": "coma"})
            return usada

        for celda in (f"{ZWSP}\tB", f"{BOM}\tB", f"A\t{ZWSP}", f" {ZWSP}\t{ZWSP} ", f"A\tB"):
            with self.subTest(celda=ascii(celda)):
                datos = importar(celda).context["form"]["datos"].value()
                self.assertEqual(datos, celda.strip() + "\n")
                if "\t" in celda:
                    for texto in (datos, celda):  # importada o escrita a mano, el mismo rechazo
                        respuesta = self.calcular(datos=texto)
                        self.assertIsNone(respuesta.context["resultado"])
                        self.assertIn("tabuladores", errores(respuesta)["datos"])
        for salto in "\n\r":  # al leer el archivo, los dos son el mismo salto
            self.assertIn("salto de línea", importar(f"{ZWSP}{salto}B").context["csv"]["error"])
        # Un tabulador que solo acompaña a espacios se recortaba ya, y sigue igual.
        for celda in ("A\t", "\tA", f"{ZWSP}A\t"):
            with self.subTest(celda=ascii(celda)):
                self.assertEqual(importar(celda).context["form"]["datos"].value(), "A\n")
        self.assertEqual(almacen().listar(), [])
        # En un archivo separado por tabuladores, el tabulador sigue siendo el separador.
        tsv = self.cliente.post(RUTA, {"accion": "previsualizar", "separador": "tabulador",
                                       "archivo": archivo(f"V\tK\n{ZWSP}\tB\n{BOM}C{ZWSP}\tD\n")})
        self.assertEqual([c["celdas"] for c in tsv.context["csv"]["lectura"]["columnas"]], [["", "C"], ["B", "D"]])

    def test_ordinal_cuenta_ordena_avisa_y_exporta_lo_mismo(self):
        tabla, aviso = self.resultado(
            [f"{SI_NFD}{ZWSP}", ZWSP, "No", SI, ""], "ordinal",
            escala=f"{BOM}No\n{INVISIBLE}\nA veces{ZWSP}\n{SI_NFD}\n")
        self.assertEqual(recuento(tabla), (5, 3, 2))
        self.assertEqual(tabla["escala"], ["No", "A veces", SI])
        self.assertEqual(tabla["sin_observaciones"], ["A veces"])
        self.assertEqual([(f["rotulo"], f["absoluta"], f["absoluta_acumulada"], f["relativa_acumulada"]) for f in tabla["filas"]],
                         [("No", 1, 1, Fraction(1, 3)), (SI, 2, 3, 1)])
        documento = modelo.documento(fuente.resolucion(aviso["id"]), opciones(nivel="completo"))
        textos = json.dumps(documento["bloques"], ensure_ascii=False)
        for esperado in (f"No < A veces < {SI}", f"{SI}; (en blanco); No; {SI}; (en blanco)", "n = 3 válidas de 5",
                         "Las 2 observaciones en blanco", "Sin observaciones: A veces"):
            with self.subTest(esperado=esperado):
                self.assertIn(esperado, textos)
        for invisible in (ZWSP, BOM, SI_NFD):
            self.assertNotIn(invisible, textos)

    def test_ordinal_dice_que_hay_niveles_repetidos_o_que_falta_uno(self):
        for escala, esperado in ((f"{SI}\n{SI_NFD}", "categorías repetidas"), (f"No\nNo{ZWSP}\n{SI}", "categorías repetidas"),
                                 ("No", "Falta en el orden"), (INVISIBLE, "de menor a mayor")):
            with self.subTest(escala=ascii(escala)):
                respuesta = self.calcular([SI, "No"], "ordinal", escala=escala)
                self.assertIsNone(respuesta.context["resultado"])
                self.assertIn(esperado, errores(respuesta)["escala"])
        self.assertEqual(almacen().listar(), [])

    def test_un_nivel_demasiado_largo_se_rechaza_en_su_campo(self):
        respuesta = self.calcular([SI], "ordinal", escala=f"{SI}\n" + "a" * (MAX_NORMALIZABLE + 1))
        self.assertIsNone(respuesta.context["resultado"])
        self.assertIn("admite hasta", errores(respuesta)["escala"])
        self.assertEqual(almacen().listar(), [])

    def test_numerico_recorta_los_invisibles_de_los_extremos_y_nada_mas(self):
        tabla, aviso = self.resultado([f"{BOM}3{ZWSP}", "03", ZWSP, f"{ZWSP}2,5"], "numerico", decimal="coma")
        self.assertEqual(recuento(tabla), (4, 3, 1))
        self.assertEqual([(f["rotulo"], f["absoluta"]) for f in tabla["filas"]], [("2.5", 1), ("3", 2)])
        self.assertEqual(self.entrada(aviso["id"])["datos"], ["3", "03", "", "2,5"])
        for celda, decimal in ((f"1{ZWSP}0", "punto"), ("abc", "punto"), ("2.5", "coma"), ("2,5", "punto")):
            with self.subTest(celda=ascii(celda), decimal=decimal):
                respuesta = self.calcular([celda], "numerico", decimal=decimal)
                self.assertIsNone(respuesta.context["resultado"])
                self.assertIn("datos", errores(respuesta))

    def test_las_validaciones_siguen_en_pie(self):
        largo = unicodedata.normalize("NFD", "é" * MAX_ETIQUETA)
        tabla, _ = self.resultado([f"{ZWSP}{largo}{BOM}"])
        self.assertEqual(filas(tabla), [("é" * MAX_ETIQUETA, 1)])
        for celdas, esperado in (
            (["é" * (MAX_ETIQUETA + 1)], "caracteres"),
            ([f"a{ZWSP}\t{ZWSP}"], "tabuladores"),
            ([f"{BOM}\ta{ZWSP}"], "tabuladores"),
            (["a" + "\u0301" * MAX_NORMALIZABLE], "caracteres"),
            ([f"{ZWSP}a\x07{ZWSP}"], "carácter de control"),
            (["a\x00b"], ""),
            ([ZWSP] * (MAX_OBSERVACIONES + 1), "observaciones"),
            ([ZWSP, BOM], "en blanco"),
        ):
            with self.subTest(celdas=ascii(celdas[:2])):
                respuesta = self.calcular(celdas)
                self.assertIsNone(respuesta.context["resultado"])
                self.assertIn(esperado, errores(respuesta)["datos"])


def rangos(dato):
    """Los puntos de código que dice una lista de pares «salto longitud»."""
    cifras = [int(cifra, 16) for cifra in dato.split()]
    puntos, final = [], 0
    for salto, largo in zip(cifras[::2], cifras[1::2], strict=True):
        puntos += range(final + salto, final + salto + largo + 1)
        final += salto + largo
    return puntos


def dato_del_cuadro():
    """El data-sin-asignar tal como lo escribe el widget de verdad."""
    return re.search(r'data-sin-asignar="([^"]*)"', str(FrecuenciasForm()["datos"]))[1]


class BarrerasTests(HojaTests):
    def test_la_lista_es_exactamente_lo_que_este_python_no_tiene_asignado(self):
        libres = [i for i in range(sys.maxunicode + 1) if unicodedata.category(chr(i)) == "Cn"]
        self.assertEqual(rangos(sin_asignar()), libres)

    def test_viaja_en_el_cuadro_de_observaciones_y_se_calcula_una_vez(self):
        self.assertEqual(dato_del_cuadro(), sin_asignar())
        self.assertIs(sin_asignar(), sin_asignar())
        self.assertEqual(self.cliente.get(RUTA).content.decode().count(f'data-sin-asignar="{sin_asignar()}"'), 1)


@skipUnless(NODE, "Sin Node: no se puede ejecutar estadistica.js")
class NavegadorTests(HojaTests):
    """El recuento y las fichas de estadistica.js leen cada línea como el servidor."""

    def navegador(self, *casos, dato=...):
        entrada = {"sinAsignar": dato_del_cuadro() if dato is ... else dato, "casos": casos}
        proceso = subprocess.run([NODE, str(RUNNER)], input=json.dumps(entrada), capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(proceso.returncode, 0, proceso.stderr)
        return json.loads(proceso.stdout)

    def test_cada_linea_se_lee_como_en_el_servidor(self):
        lineas = [f"{c}x{c}" for c in BORDES] + [c for c in BORDES] + [
            f"{INVISIBLE}\x85\x1c{SI_NFD}\x1f{INVISIBLE}", f"{ZWSP}{PROGRAMADORA}{BOM}", f"a{ZWSP}b", f"a{NBSP}b", f"a\x85b",
            f"a{BOM}b", "01", "１", "A\u030a", "\u2126", "\u2000x\u2000y", "𝔸" * 2500 + "e\u0301",
            "a" + "\u0301" * MAX_NORMALIZABLE]
        for linea, visto in zip(lineas, self.navegador(*({"datos": f"{linea}\n"} for linea in lineas)), strict=True):
            with self.subTest(linea=ascii(linea[:30])):
                esperada = normalizar_etiqueta(linea)
                self.assertEqual(visto["fichas"], [esperada] if esperada else [])
                self.assertEqual(visto["recuento"], "1 observación" + ("" if esperada else ", 1 en blanco (dato ausente)"))

    def test_las_fichas_y_el_recuento_dan_una_escala_que_el_servidor_acepta(self):
        celdas = [f"{SI_NFD}{ZWSP}", ZWSP, "\x85", f"{BOM}No", SI, "", f"No{ZWSP}"]
        datos = "".join(f"{celda}\n" for celda in celdas)
        visto, escrita = self.navegador({"datos": datos, "pulsar": True}, {"datos": datos, "escala": f"{SI_NFD}{ZWSP}\n"})
        self.assertEqual((visto["fichas"], visto["escala"], visto["restantes"]), ([SI, "No"], f"{SI}\nNo", 0))
        self.assertEqual(visto["recuento"], "7 observaciones, 3 en blanco (datos ausentes)")
        self.assertEqual(escrita["fichas"], ["No"])
        respuesta = self.calcular(datos=datos, tipo="ordinal", escala=visto["escala"])
        self.assertEqual(errores(respuesta), {})
        tabla = respuesta.context["resultado"]
        self.assertEqual((recuento(tabla), filas(tabla)), ((7, 4, 3), [(SI, 2), ("No", 2)]))


    def test_lo_que_el_servidor_distingue_no_se_junta_en_el_navegador(self):
        # Se compara con la normalización del Python en uso: con uno más nuevo, cada par pasa a ser una sola ficha.
        pares = NUEVAS_COMPOSICIONES + [("a\u0897\u0655", "a\u0655\u0897")]
        casos = [{"datos": f"{a}\n{b}\n", "pulsar": True} for a, b in pares]
        for par, visto in zip(pares, self.navegador(*casos), strict=True):
            with self.subTest(par=ascii(par)):
                self.assertEqual(visto["fichas"], list(dict.fromkeys(map(normalizar_etiqueta, par))))
                self.assertEqual((visto["restantes"], visto["aviso"]), (0, ""))
                respuesta = self.calcular(list(par), "ordinal", escala=visto["escala"])
                self.assertEqual(errores(respuesta), {})

    def test_el_script_sigue_la_lista_que_recibe(self):
        # Solo cambia el dato: se finge que la marca kana U+3099 no está asignada en el servidor.
        real = unicodedata.category
        sin_asignar.cache_clear()
        self.addCleanup(sin_asignar.cache_clear)
        with patch("unicodedata.category", lambda c: "Cn" if c == "\u3099" else real(c)):
            recortada = sin_asignar()
        caso = {"datos": "\u304b\u3099\n"}
        self.assertEqual(self.navegador(caso, dato=recortada)[0]["fichas"], ["\u304b\u3099"])
        sin_asignar.cache_clear()
        self.assertEqual(self.navegador(caso)[0]["fichas"], ["\u304c"])

    def test_sin_una_lista_entera_no_propone_orden_pero_sigue_contando(self):
        entera = dato_del_cuadro()
        casos = {"ausente": None, "vacía": "", "no es hexadecimal": "378 zz", "impar": entera + " 1", "truncada": entera[:-8],
                 "pasa del final": entera + " 1 0", "desmesurada": "f" * 40 + " 1"}
        datos = f"{SI_NFD}\n{ZWSP}\n{SI}\n"
        for nombre, dato in casos.items():
            with self.subTest(dato=nombre):
                visto, vacio = self.navegador({"datos": datos, "pulsar": True}, {"datos": f"{ZWSP}\n"}, dato=dato)
                self.assertEqual((visto["fichas"], visto["escala"], visto["rol"]), ([], "", "status"))
                self.assertIn("Escribe el orden a mano", visto["aviso"])
                self.assertEqual(visto["recuento"], "3 observaciones, 1 en blanco (dato ausente)")
                self.assertEqual(vacio["aviso"], "")
        # El orden escrito a mano lo sigue resolviendo el servidor.
        respuesta = self.calcular(datos=datos, tipo="ordinal", escala=SI)
        self.assertEqual(filas(respuesta.context["resultado"]), [(SI, 2)])

    def test_ningun_caracter_del_navegador_se_lee_distinto(self):
        # Cada punto de código que este Node conoce: su descomposición y junto a marcas que se reordenan.
        lineas = json.loads(subprocess.run([NODE, "-e", """
            const salida = [];
            for (let i = 0; i < 0x110000; i += 1) {
                const c = String.fromCodePoint(i);
                if (/[\\p{Cn}\\p{Cs}\\p{Cc}]/u.test(c) || /\\s/.test(c)) continue;
                for (const s of [c.normalize("NFD"), "a\\u0301" + c, "a" + c + "\\u0316"])
                    if (s.normalize("NFC") !== s) salida.push(s);
            }
            process.stdout.write(JSON.stringify(salida));"""], capture_output=True, encoding="utf-8", check=True).stdout)
        # Mezclas al azar, siempre las mismas: marcas de cualquier versión, emojis, espacios e invisibles.
        azar = random.Random(15)
        piezas = [*dict.fromkeys("".join(lado for par in NUEVAS_COMPOSICIONES for lado in par)),
                  *"aAeEiIoOuUnNsqx01 \t\u0301\u0300\u0303\u0308\u030a\u0316\u0323\u0327\u093c\u094d\u1100\u1161\u11a8\u3099\u304b"
                  "\u200b\ufeff\u00a0\u0085\u001c\u001f\u200d\ufe0f\u2126\u0340\u0344\u037e\u2000\ufb2c\U0001f469\U0001f4bb"
                  "\U0001f3fd\U0001d158\U0001d165\u0897\u1acf"]
        lineas += ["".join(azar.choices(piezas, k=azar.randint(1, 7))) for _ in range(20_000)]
        vistas = self.navegador(*({"datos": f"{linea}\n"} for linea in lineas))
        distintas = [ascii(linea) for linea, visto in zip(lineas, vistas, strict=True)
                     if visto["fichas"] != ([normalizar_etiqueta(linea)] if normalizar_etiqueta(linea) else [])]
        self.assertGreater(len(lineas), 2000)
        self.assertEqual(distintas, [])


class FichasAnterioresTests(HojaTests):
    """Una ficha archivada con la lectura anterior se conserva tal cual."""

    def guardada(self, celdas, **otros):
        respuesta = self.calcular(celdas, **otros)
        self.assertEqual(errores(respuesta), {})
        return respuesta.context["resolucion_cuaderno"]["id"]

    def archivada_antes(self, celdas, **otros):
        with contrato_anterior():
            identificador = self.guardada(celdas, **otros)
        almacen().editar_resultado(identificador, "tabla-frecuencias", {
            "interpretacion": "Nota de antes.", "apariencia": {"modo": "categorias", "paleta": "accesible", "color": "", "propios": {}}})
        return identificador

    def fila(self, identificador):
        """Todo lo que identifica y contiene la ficha, menos la fecha de último uso."""
        with almacen().conexion() as db:
            huella, texto = db.execute("SELECT huella, documento FROM resoluciones WHERE id = ?", (identificador,)).fetchone()
        return huella, texto, almacen().marca(identificador)

    def reabrir(self, identificador):
        with patch("frontend.web.calculadora.servicios_estadistica.tabla_frecuencias", side_effect=AssertionError("se recalculó")):
            respuesta = self.cliente.get(f"{RUTA}?resolucion={identificador}")
            documento = modelo.documento(fuente.resolucion(identificador), opciones(nivel="completo"))
        return respuesta, json.dumps(documento["bloques"], ensure_ascii=False)

    def test_una_entrada_equivalente_a_una_ficha_limpia_la_reutiliza(self):
        identificador = self.archivada_antes([SI, "", SI])
        antes = self.fila(identificador)
        for celdas in ([SI_NFD, ZWSP, f"{SI}{BOM}"], [SI, "", SI]):
            with self.subTest(celdas=ascii(celdas)):
                respuesta = self.calcular(celdas)
                aviso = respuesta.context["resolucion_cuaderno"]
                self.assertEqual((aviso["estado"], aviso["id"]), ("existente", identificador))
                self.assertEqual(respuesta.context["interpretacion"], "Nota de antes.")
        self.assertEqual(self.fila(identificador), antes)

    def test_si_el_resultado_cambia_se_crea_otra_ficha_sin_nota_ni_color_ajenos(self):
        celdas = [SI, SI_NFD, ZWSP]
        vieja = self.archivada_antes(celdas)
        antes = self.fila(vieja)

        respuesta, pdf = self.reabrir(vieja)
        self.assertEqual(recuento(respuesta.context["resultado"]), (3, 3, 0))
        self.assertEqual(filas(respuesta.context["resultado"]), [(SI, 1), (SI_NFD, 1), (ZWSP, 1)])
        self.assertEqual(respuesta.context["interpretacion"], "Nota de antes.")
        self.assertIn("Nota de antes.", pdf)
        self.assertIn("n = 3 válidas de 3", pdf)

        nueva = self.calcular(celdas)
        aviso = nueva.context["resolucion_cuaderno"]
        self.assertEqual(aviso["estado"], "guardada")
        self.assertNotEqual(aviso["id"], vieja)
        self.assertEqual(recuento(nueva.context["resultado"]), (3, 2, 1))
        self.assertFalse(nueva.context.get("interpretacion"))
        self.assertFalse(nueva.context.get("apariencia"))
        self.assertEqual(self.fila(vieja), antes)

    def test_una_ficha_uniforme_sin_normalizar_se_conserva_aunque_recalcular_cree_otra(self):
        # Límite conocido: se ve y cuenta igual, pero la entrada archivada no es la normalizada.
        for nombre, celda in (("Descompuesta", SI_NFD), ("Con ancho cero", f"{SI}{ZWSP}")):
            with self.subTest(caso=nombre):
                vieja = self.archivada_antes([celda, "No", celda], variable=nombre)
                antes = self.fila(vieja)
                guardado, _ = self.reabrir(vieja)
                reenviada = self.cliente.post(RUTA, datos_de(guardado.context["form"]))
                aviso = reenviada.context["resolucion_cuaderno"]
                self.assertEqual(filas(reenviada.context["resultado"]), [(SI, 2), ("No", 1)])
                self.assertEqual(recuento(reenviada.context["resultado"]), recuento(guardado.context["resultado"]))
                self.assertEqual(aviso["estado"], "guardada")
                self.assertNotEqual(aviso["id"], vieja)
                self.assertFalse(reenviada.context.get("interpretacion"))
                self.assertEqual(self.fila(vieja), antes)

    def test_dos_niveles_que_ahora_son_uno_se_reabren_intactos(self):
        identificador = self.archivada_antes([SI, SI_NFD], tipo="ordinal", escala=f"{SI}\n{SI_NFD}")
        antes = self.fila(identificador)
        respuesta, pdf = self.reabrir(identificador)
        self.assertEqual(filas(respuesta.context["resultado"]), [(SI, 1), (SI_NFD, 1)])
        self.assertIn(f"{SI} < {SI_NFD}", pdf)
        # El formulario muestra lo guardado y avisa de que así ya no se puede volver a contar.
        self.assertIn("categorías repetidas", errores(respuesta)["escala"])
        self.assertEqual(self.fila(identificador), antes)
