"""Casos sintéticos para el contrato de frecuencias de una columna."""

import csv
from fractions import Fraction
from io import StringIO
import unittest

from backend.estadistica import tabla_frecuencias


class PruebasFrecuencias(unittest.TestCase):
    def test_sin_validos_no_hay_proporciones(self):
        for datos in ([], [None, "", " \t"]):
            tabla = tabla_frecuencias(datos, tipo="ordinal", orden=["Sí", "No"])
            self.assertEqual(tabla, {
                "tipo": "ordinal", "total": len(datos), "validos": 0,
                "ausentes": len(datos), "filas": [],
            })

    def test_nominal_conserva_codigos_y_primera_aparicion_sin_acumular(self):
        datos = [" 01 ", "1", "01", "", "NA", "na", None, "0"]
        self.assertEqual(tabla_frecuencias(datos, tipo="nominal"), {
            "tipo": "nominal", "total": 8, "validos": 6, "ausentes": 2,
            "filas": [
                {"valor": "01", "absoluta": 2, "relativa": Fraction(1, 3)},
                *[{"valor": codigo, "absoluta": 1, "relativa": Fraction(1, 6)}
                  for codigo in ("1", "NA", "na", "0")],
            ],
        })

    def test_ordinal_solo_niveles_observados_en_orden_de_la_escala(self):
        tabla = tabla_frecuencias(
            ["Alto", None, " Bajo ", "Alto", " "],
            tipo="ordinal", orden=[" Bajo", "Medio", "Alto"],
        )
        self.assertEqual(tabla["filas"], [
            {"valor": "Bajo", "absoluta": 1, "relativa": Fraction(1, 3),
             "absoluta_acumulada": 1, "relativa_acumulada": Fraction(1, 3)},
            {"valor": "Alto", "absoluta": 2, "relativa": Fraction(2, 3),
             "absoluta_acumulada": 3, "relativa_acumulada": Fraction(1)},
        ])

    def test_numeros_exactos_ordenados_sin_redondeo(self):
        datos = ["10", "2", "-0.1", "02.00", "", "2.0000000000000001", "-1/10"]
        filas = tabla_frecuencias(datos, tipo="numerico")["filas"]
        self.assertEqual([f["valor"] for f in filas], [
            Fraction(-1, 10), 2, Fraction(20000000000000001, 10**16), 10,
        ])
        self.assertEqual([f["absoluta"] for f in filas], [2, 2, 1, 1])
        self.assertEqual([f["absoluta_acumulada"] for f in filas], [2, 4, 5, 6])
        self.assertEqual([f["relativa_acumulada"] for f in filas],
                         [Fraction(n, 6) for n in (2, 4, 5, 6)])
        self.assertEqual(sum(f["relativa"] for f in filas), 1)

    def test_csv_y_celdas_dan_la_misma_tabla(self):
        archivo = StringIO('id,dato\n1,"A,B"\n2,\n3,01\n4,"A,B"\n')
        columna = (fila["dato"] for fila in csv.DictReader(archivo))
        self.assertEqual(tabla_frecuencias(columna, tipo="nominal"),
                         tabla_frecuencias(["A,B", "", "01", "A,B"], tipo="nominal"))

    def test_rechaza_orden_ambiguo_o_incompatible(self):
        for orden in (None, [], "AB", {"A", "B"}, ["A", " A"], [" "], [1]):
            with self.subTest(orden=orden), self.assertRaises(ValueError):
                tabla_frecuencias([], tipo="ordinal", orden=orden)
        for tipo in ("nominal", "numerico", "otro"):
            with self.subTest(tipo=tipo), self.assertRaises(ValueError):
                tabla_frecuencias([], tipo=tipo, orden=["A"])
        with self.assertRaisesRegex(ValueError, "Celda 2"):
            tabla_frecuencias(["A", "B"], tipo="ordinal", orden=["A"])

    def test_rechaza_datos_invalidos_sin_contarlos_como_ausentes(self):
        for dato in ("NaN", "inf", "1,2", "1 2", "1/0", "1e999999", "9" * 101, False, 0):
            with self.subTest(dato=dato), self.assertRaisesRegex(ValueError, "Celda 3"):
                tabla_frecuencias(["1", None, dato], tipo="numerico")
        for columna in ("AB", {"A", "B"}, {"A": 2}, None, [["A", "B"]]):
            with self.subTest(columna=columna), self.assertRaises(ValueError):
                tabla_frecuencias(columna, tipo="nominal")
