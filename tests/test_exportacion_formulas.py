"""Fórmulas largas en el PDF (PDF-01): se parten en cortes seguros y nada queda fuera del papel.

Una fórmula que ni apilada en sus relaciones cabe al mínimo legible se parte en sus términos, signos y
componentes (``escritura._segmentos`` y ``partir-formula`` en la plantilla). Si aun así algo no cabe (un
número de muchas cifras no se parte), la composición falla con ``motor.Desborde``: el trabajo no queda listo
y no se ofrece ningún PDF. Las pruebas que componen necesitan el compilador fijado, como en ``test_exportacion``.
"""

import json
import re
import shutil
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

from django.test import Client, SimpleTestCase
from django.urls import reverse

from frontend.web.calculadora.exportacion import escritura, fuente, matematica as m, motor, servicio, trabajos
from frontend.web.calculadora.exportacion.presentadores import analisis
from frontend.web.calculadora.resoluciones.almacen import almacen
from tests.test_compatibilidad_ed_av import documento_historico, guardar_fixture
from tests.test_exportacion import CON_MOTOR, componer, opciones
from tests.test_resoluciones import CuadernoTemporal

# Los seis casos de PDF-01 (Astra, 951b2ac) y los controles que ya cabían. La curva se toma de la fixture
# histórica de AV (los mismos textos que guardó la base auditada), así la prueba no depende de NUM-01.
GRADIENTE = ("gradiente-direccional", {"expresion": "(x+y+1)^8", "punto": "0;0"})
ED = ("ecuaciones-ordinarias", {"expresion": "y′=(x+2)^12", "metodo": "auto", "inicial": "0;0"})
CONTROLES = [("curvas-vectoriales", {"p": "t", "q": f"(t+1)^{n}", "intervalo": "0;2", "parametro": "1"}) for n in (4, 6)]
# Admitida (coeficientes de 512 bits como máximo) pero con un término indivisible de 133 cifras: no cabe.
INDIVISIBLE = ("gradiente-direccional", {"expresion": "(999999999999*x+y)^11", "punto": "0;0"})
DISENOS = (("editorial", "carta"), ("compacto", "a4"), ("editorial", "a4"), ("compacto", "carta"))
SIN_ESPACIOS = re.compile(r"\s+")


def lineal(texto):
    """Como lo escriben los servicios: exponentes en superíndice («8t⁷»)."""
    return m.lineal(re.sub(r"\^(\d+)", lambda e: e.group(1).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")), texto))


def reconstruir(cabeza, segmentos):
    """La fórmula de nuevo a partir de sus segmentos, con cada grupo abierto otra vez entre lr()."""
    trozos = [cabeza] if cabeza else []
    for _, _, elementos in segmentos:
        for e in elementos:
            trozos.append(("lr(" + e[1]) if e[0:1] == ("a",) else (e[1] + ")") if e[0:1] == ("c",) else e)
    return SIN_ESPACIOS.sub("", " ".join(trozos))


def texto_de(segmento):
    return SIN_ESPACIOS.sub("", " ".join(e if isinstance(e, str) else e[1] for e in segmento[2]))


class CortesSeguros(SimpleTestCase):
    """Dónde se puede partir una fórmula, según su estructura y sin cambiar su contenido."""

    def assertMismaFormula(self, nodo, cortes):
        self.assertEqual(reconstruir(*cortes), SIN_ESPACIOS.sub("", escritura.mat(nodo)))

    def test_primas_y_proyeccion_forman_un_solo_nodo_con_su_base(self):
        for simbolo, typst in (("y′", "y'"), ("R″", "R''"), ("P′", "P'"), ("y′₀", "y'_(0)"),
                               ("(μ(x) y(x))′", r"lr(\( μ lr(\( x \)) y lr(\( x \)) \))'")):
            with self.subTest(simbolo=simbolo):
                nodo, = m.lineal(simbolo)[1]
                self.assertEqual(escritura.mat(nodo), typst)
        proyeccion, argumento = m.lineal("proyᵦ(A)")[1]
        self.assertEqual(proyeccion, ("sub", ("fnombre", "proy"), ("var", "B", None)))
        self.assertEqual(escritura.mat(proyeccion), 'op("proy")_(B)')
        self.assertEqual(argumento, ("paren", m.lineal("A"), "(", ")"))
        self.assertEqual(m.lineal("′")[1], [("txt", "′")])
        self.assertEqual(m.lineal("β")[1], [("var", "β", None)])
        for texto, indice in (("Dᵤ", "u"), ("Aₓ", "x"), ("Bᵧ", "y"), ("fₓᵧ", "xy")):
            self.assertEqual(m.lineal(texto)[1], [("sub", ("var", texto[0], None), ("num", indice))])

    def test_vector_ancho_se_abre_y_cada_componente_empieza_linea(self):
        nodo = lineal("R′(t) = (1, 8t^7 − 56000t^6 + 168000000t^5 − 280000000000t^4 + 280000000000000t^3 "
                      "− 168000000000000000t^2 + 56000000000000000000t − 8000000000000000000000)")
        cabeza, segmentos = escritura._segmentos(nodo)
        self.assertEqual(SIN_ESPACIOS.sub("", cabeza), "R'lr(\\(t\\))")
        self.assertMismaFormula(nodo, (cabeza, segmentos))
        # La relación abre, la coma separa componentes (corte forzado) y cada signo binario es un corte.
        self.assertEqual(segmentos[0][2][:2], ["=", ("a", "\\(")])  # tras la cabeza: «= (1,»
        self.assertEqual(segmentos[1][:2], [True, None])
        self.assertEqual([s[1] for s in segmentos[2:]], ["binary"] * 7)
        self.assertEqual([s[2][0] for s in segmentos[2:]], ["-", "+", "-", "+", "-", "+", "-"])
        self.assertEqual(segmentos[-1][2][-1], ("c", "\\)"))

    def test_signo_inicial_y_signo_tras_abrir_no_son_cortes(self):
        nodo = lineal("−x^12 − 24x^11 − 264x^10 − 1760x^9 − 7920x^8 − 25344x^7 − 59136x^6 − 101376x^5 − 126720x^4 "
                      "− 112640x^3 − 67584x^2 − 24576x + y′ − 4096 = 0")
        cabeza, segmentos = escritura._segmentos(nodo)
        self.assertIsNone(cabeza)  # lo que precede a la relación es largo: no se alinea a la izquierda
        self.assertMismaFormula(nodo, (cabeza, segmentos))
        self.assertEqual(texto_de(segmentos[0]), "-x^(12)")  # el signo del primer término va con él
        self.assertEqual(segmentos[0][1], None)
        self.assertEqual((segmentos[-1][1], texto_de(segmentos[-1])), ("relation", "=0"))
        dentro = lineal("L = (−64t^14 − 896000t^13 + 5824000000t^12 − 23296000000000t^11 + 64064000000000000t^10, 1)")
        _, segmentos = escritura._segmentos(dentro)
        self.assertEqual(texto_de(segmentos[0]), "=\\(-64t^(14)")  # el signo tras «(» es del término: no se corta
        self.assertEqual((segmentos[1][1], texto_de(segmentos[1])), ("binary", "-896000t^(13)"))

    def test_estructuras_anidadas_nunca_se_cortan_por_dentro(self):
        fraccion = ("frac", lineal("28000000000 + 3t"), ("num", "3"))
        potencia = ("sup", ("paren", lineal("x + y + 1 − 2z + 5w"), "(", ")"), ("num", "8"))
        funcion = ("fn", "sen", lineal("x + 1 − y"))
        nodo = m.M(("var", "P", None), ("op", "="), ("paren", m.M(
            fraccion, ("var", "t", None), ("op", "−"), potencia, ("op", "+"), funcion, ("op", "−"),
            lineal("4000000000000000000000t^2 + 1000000000000000000000000t")), "(", ")"))
        cortes = escritura._segmentos(nodo)
        self.assertMismaFormula(nodo, cortes)
        textos = [texto_de(s) for s in cortes[1]]
        for entero in (escritura.mat(fraccion), escritura.mat(potencia), escritura.mat(funcion)):
            with self.subTest(entero=entero):
                self.assertTrue(any(SIN_ESPACIOS.sub("", entero) in t for t in textos))
        # Grupo pequeño entre delimitadores: entero, aunque tenga signos dentro.
        _, segmentos = escritura._segmentos(lineal("∫[998, 1002] √(64t^14 − 896000t^13 + 5824000000t^12 − "
                                                   "23296000000000t^11 + 64064000000000000t^10) dt"))
        self.assertIn("lr(\\[998\\,1002\\])", texto_de(segmentos[0]))

    def test_sin_cortes_no_hay_segmentos(self):
        self.assertIsNone(escritura._segmentos(lineal("123456789012345678901234567890123456789")))
        self.assertIsNone(escritura._segmentos(lineal("(x + 1)^8")))

    def test_formula_que_cabe_se_escribe_como_antes(self):
        corta = escritura.bloque({"tipo": "formula", "math": lineal("y = x + 1")})
        self.assertEqual(corta, "$ y = x + 1 $")
        larga = escritura.bloque({"tipo": "formula", "math": lineal(
            "y(x) = 1/13x^13 + 2x^12 + 24x^11 + 176x^10 + 880x^9 + 3168x^8 + 8448x^7 + 16896x^6 + 25344x^5 + 28160x^4")})
        # La partida es solo un respaldo: la plantilla conserva `una` y `apilada` mientras quepan.
        self.assertRegex(larga, r"^#formula\(\$ .* \$, apilada: \$ .* \$, cabeza: \$ .* \$, segmentos: \(")

    def test_texto_largo_se_parte_en_sus_operadores_sin_cambiar_lo_visible(self):
        self.assertEqual(escritura.texto("Función f: (x+y+1)^8 · Punto: 0;0"), '#"Función f: (x+y+1)^8 · Punto: 0;0";')
        largo = escritura.texto("Función f: (x+y+1)^2*(x-y-1)^2+(2*x+3*y-5)^3*(x+1)^2-(x-2*y)^4 · Punto: 0;0")
        self.assertIn("+​", largo)
        self.assertIn("​-⁠", largo)  # antes del menos, nunca después: no se repite el signo
        self.assertNotIn("-​", largo)
        self.assertEqual(largo.replace("​", "").replace("⁠", ""),
                         '#"Función f: (x+y+1)^2*(x-y-1)^2+(2*x+3*y-5)^3*(x+1)^2-(x-2*y)^4 · Punto: 0;0";')


@CON_MOTOR
class FormulasLargasEnPapel(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.carpeta = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.cliente = Client()
        self.addCleanup(trabajos.limpiar)

    def resolver(self, ruta, datos):
        identificador = self.cliente.post(reverse(f"calculadora:{ruta}"), datos).context_data["resolucion_cuaderno"]["id"]
        self.assertIsNotNone(identificador)
        return identificador

    def curva_historica(self):
        texto = documento_historico("av")
        return guardar_fixture(texto, json.loads(texto))

    def test_los_seis_casos_de_pdf01_componen_completos_en_disenos_papeles_y_niveles(self):
        casos = {"curva": self.curva_historica(), "gradiente": self.resolver(*GRADIENTE), "ed": self.resolver(*ED)}
        partidas_esperadas = {"curva": 3, "gradiente": 1, "ed": 1}  # las alertas que daba la base
        for nombre, identificador in casos.items():
            arbol = servicio.arbol("resolucion", identificador)
            for (diseno, papel) in DISENOS:
                for nivel in ("completo", "esencial", "respuestas"):
                    if nivel != "completo" and (diseno, papel) != ("editorial", "carta"):
                        continue
                    with self.subTest(caso=nombre, diseno=diseno, papel=papel, nivel=nivel):
                        carpeta = self.carpeta / f"{nombre}-{diseno}-{papel}-{nivel}"
                        preparado, pdf = componer(arbol, carpeta, diseno=diseno, papel=papel, nivel=nivel)
                        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
                        self.assertEqual(motor.consultar(carpeta, "<desborde>"), [])
                        self.assertTrue(all(e >= 0.78 for e in motor.consultar(carpeta, "<escalado>")))
                        partidas = motor.consultar(carpeta, "<formula-partida>")
                        if nivel == "respuestas":
                            self.assertEqual(partidas, [])  # sin pasos: el resultado va en un párrafo que ya se parte
                        elif (nombre, diseno, papel) == ("curva", "compacto", "carta"):
                            # Con la prima unida, R′ cabe al 78,13 %. Se parten la primitiva y la longitud.
                            self.assertIn(r"R' lr(\( t \)) = lr(\( 1 \, 8 t^(7)", preparado.fuente)
                            self.assertIn(r"- 8000000000000000000000 \)) $", preparado.fuente)
                            self.assertEqual(partidas, [11, 15])
                        else:
                            self.assertGreaterEqual(len(partidas), partidas_esperadas[nombre])

    def test_controles_que_ya_cabian_no_cambian_de_presentacion(self):
        for ruta, datos in CONTROLES:
            arbol = servicio.arbol("resolucion", self.resolver(ruta, datos))
            for diseno, papel in DISENOS[:2]:
                with self.subTest(q=datos["q"], diseno=diseno):
                    carpeta = self.carpeta / f"control-{datos['q'][-1]}-{diseno}"
                    componer(arbol, carpeta, diseno=diseno, papel=papel)
                    self.assertEqual(motor.consultar(carpeta, "<desborde>"), [])
                    self.assertEqual(motor.consultar(carpeta, "<formula-partida>"), [])

    def test_un_termino_indivisible_que_no_cabe_detiene_la_composicion(self):
        arbol = servicio.arbol("resolucion", self.resolver(*INDIVISIBLE))
        carpeta = self.carpeta / "indivisible"
        with self.assertRaises(motor.Desborde) as contexto:
            componer(arbol, carpeta)
        self.assertEqual(contexto.exception.cuantos, 1)
        self.assertEqual(contexto.exception.lugar, "Gradiente y derivada direccional")
        self.assertIn("«Gradiente y derivada direccional»", str(contexto.exception))
        self.assertFalse((carpeta / "documento.pdf").exists())
        # La consulta de diagnóstico sí los enumera, con su ancho frente al disponible.
        desborde, = motor.consultar(carpeta, "<desborde>")
        self.assertGreater(float(desborde["ancho"][:-2]) * 0.78, float(desborde["disponible"][:-2]))

    def test_el_flujo_real_no_anuncia_exito_ni_deja_descarga(self):
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto("Fórmulas")
        ejercicio = cuaderno.crear_ejercicio("Coeficientes enormes", proyecto=proyecto, numero="7")
        cuaderno.anadir([self.resolver(*INDIVISIBLE), self.resolver(*GRADIENTE)], ejercicio)
        datos = {"proyecto": proyecto, "titulo": "Fórmulas", "nivel": "completo", "diseno": "editorial",
                 "papel": "carta", "portada": "on", "indice": "on", "graficas": "on", "definidas": "True", "canal": "pdf01"}
        estado = self.cliente.post("/resoluciones/exportar/componer/", datos).json()
        inicio = time.monotonic()
        while estado["estado"] == "componiendo" and time.monotonic() - inicio < 120:
            time.sleep(0.2)
            estado = self.cliente.get(estado["estado_url"]).json()
        self.assertEqual(estado["estado"], "error")
        self.assertIn("«Ejercicio 7 · Coeficientes enormes · Gradiente y derivada direccional»", estado["motivo"])
        self.assertEqual(self.cliente.get(estado["pdf"]).status_code, 404)
        self.assertEqual(self.cliente.get(estado["descarga"]).status_code, 404)
        trabajo = trabajos.obtener(estado["huella"])
        self.assertEqual(trabajo.estado, "error")
        self.assertFalse(trabajo.carpeta.exists())
        # Sin JavaScript, la página dice el motivo en lugar de mostrar un PDF.
        pagina = self.cliente.get(f"/resoluciones/exportar/?proyecto={proyecto}&componer=1&nivel=completo"
                                  "&diseno=editorial&papel=carta&definidas=True&titulo=F")
        self.assertContains(pagina, "no cabe en el ancho del papel")
        self.assertNotContains(pagina, "documento.pdf#view=FitH")

    def test_documentos_historicos_se_exportan_sin_tocar_el_cuaderno(self):
        cuaderno = almacen()
        for area in ("ed", "av"):
            with self.subTest(area=area):
                texto = documento_historico(area)
                identificador = guardar_fixture(texto, json.loads(texto))
                for diseno, papel in DISENOS[:2]:
                    carpeta = self.carpeta / f"hist-{area}-{diseno}"
                    componer(fuente.resolucion(identificador), carpeta, diseno=diseno, papel=papel)
                    self.assertEqual(motor.consultar(carpeta, "<desborde>"), [])
                self.assertEqual(cuaderno.obtener(identificador)[1], texto)

    def test_ed_de_la_lectura_anterior_lo_advierte_en_cada_nivel_y_la_nueva_no(self):
        # La misma marca que usa la herramienta al reabrir (registro._edo_v1, #184): se advierte, no se recalcula.
        cuaderno = almacen()
        nueva = servicio.arbol("resolucion", self.resolver(*ED))
        for area in ("ed", "ed_coeficiente"):
            texto = documento_historico(area)
            identificador = guardar_fixture(texto, json.loads(texto))
            arbol = fuente.resolucion(identificador)
            for nivel in ("completo", "esencial", "respuestas"):
                with self.subTest(area=area, nivel=nivel):
                    preparado = servicio.preparar(arbol, opciones(nivel=nivel))
                    self.assertIn('#nota("historico")', preparado.fuente)
                    self.assertIn(analisis.LECTURA_EDO_ANTERIOR, preparado.fuente)
                    self.assertTrue(any("revisión anterior" in a for a in preparado.avisos))
                    self.assertNotIn(analisis.LECTURA_EDO_ANTERIOR, servicio.preparar(nueva, opciones(nivel=nivel)).fuente)
        carpeta = self.carpeta / "ed-historica-respuestas"
        _, pdf = componer(arbol, carpeta, nivel="respuestas")
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
        self.assertEqual(cuaderno.obtener(identificador)[1], texto)

class ReintentoTrasUnFallo(SimpleTestCase):
    """Sin Typst: el compilador se sustituye para fijar el orden entre la limpieza de un fallo y su reintento."""

    def test_reintentar_al_ver_el_error_no_pierde_la_carpeta_del_nuevo_trabajo(self):
        self.addCleanup(trabajos.limpiar)
        en_limpieza, seguir = threading.Event(), threading.Event()
        borrar = shutil.rmtree

        def borrar_despacio(ruta, *args, **kwargs):
            # La limpieza del trabajo fallido se detiene a medias hasta que la prueba decide.
            if threading.current_thread().name.startswith("PyGebra-pdf") and not en_limpieza.is_set():
                en_limpieza.set()
                seguir.wait(10)
            return borrar(ruta, *args, **kwargs)

        compilaciones = []

        def compilar(carpeta, cancelar, limite=180.0):
            compilaciones.append(carpeta)
            if len(compilaciones) == 1:
                raise motor.Desborde(1, "Ejercicio 1")
            fallido.terminado.wait(10)  # la limpieza del fallido ya terminó
            if not (carpeta / "documento.typ").exists():
                raise motor.ErrorDeComposicion("documento.typ desapareció")
            (carpeta / "documento.pdf").write_bytes(b"%PDF-1.7 /Type /Page")
            return motor.Medida(0.0, None)

        fuente_typ = "= Reintento"
        with mock.patch.object(trabajos.shutil, "rmtree", borrar_despacio), mock.patch.object(trabajos.motor, "compilar", compilar):
            fallido = trabajos.iniciar("reintento", fuente_typ, {}, "Reintento")
            self.assertTrue(en_limpieza.wait(10))
            # Lo que vería el sondeo de la página mientras la carpeta se borra: si ya dice «error», reintenta.
            reintento = trabajos.iniciar("reintento", fuente_typ, {}, "Reintento") if fallido.estado == "error" else None
            seguir.set()
            self.assertTrue(fallido.terminado.wait(10))
            self.assertEqual(fallido.estado, "error")
            nuevo = reintento or trabajos.iniciar("reintento", fuente_typ, {}, "Reintento")
            self.assertIsNot(nuevo, fallido)
            self.assertTrue(nuevo.terminado.wait(10))
        self.assertEqual(nuevo.estado, "listo", nuevo.error)
        self.assertTrue(nuevo.pdf.exists())
        self.assertEqual(compilaciones, [fallido.carpeta, nuevo.carpeta])
