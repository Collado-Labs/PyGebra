# Frecuencias de una variable sin agrupar

[Motor](../backend/estadistica.py) · [Pruebas sintéticas](../tests/test_estadistica.py)

## Entrada

`tabla_frecuencias(celdas, *, tipo, orden=None)` recibe una columna ordenada
de observaciones, una por celda. Acepta listas, tuplas y generadores de texto
o `None`. Consume la columna una sola vez. El tipo se elige explícitamente.

```python
import csv
from fractions import Fraction
from io import StringIO

from backend.estadistica import tabla_frecuencias

escala = ["Bajo", "Medio", "Alto"]
datos = [" Alto ", "", "Bajo", "Alto"]
tabla = tabla_frecuencias(datos, tipo="ordinal", orden=escala)

archivo = StringIO("id,nivel\n1,Alto\n2,\n3,Bajo\n4,Alto\n")
columna = (fila["nivel"] for fila in csv.DictReader(archivo))
assert tabla == tabla_frecuencias(columna, tipo="ordinal", orden=escala)
assert tabla["validos"] == 3 and tabla["ausentes"] == 1
assert tabla["filas"][0]["relativa"] == Fraction(1, 3)
```

Quien importa o pega selecciona la columna y conserva los campos vacíos.
Debe resolver encabezado, delimitador, comillas, filas incompletas y límites
de tamaño antes del cálculo. Una línea vacía que el lector CSV omite no llega
al motor. Evita convertir códigos a números o decimales a `float`.

Se recortan espacios exteriores. Solo `None` y el texto que queda vacío son
ausentes. Los textos `NA` y `0` carecen de tratamiento especial.

| `tipo` | Valor y orden de las filas | Acumuladas |
| --- | --- | --- |
| `nominal` | Texto en orden de primera aparición. Distingue `01`, `1`, mayúsculas, acentos y espacios interiores. | No |
| `ordinal` | Texto según la secuencia explícita `orden`. Solo aparecen los niveles observados. | Sí |
| `numerico` | Enteros o racionales exactos en orden ascendente. `01`, `1.0` y `2/2` cuentan juntos. | Sí |

Solo el tipo ordinal acepta y requiere una escala. Sus etiquetas se recortan
igual que los datos y deben ser únicas y no vacías. Una categoría ajena a la
escala invalida el cálculo. El tipo numérico usa
`convertir_a_numero(..., limitar_entrada=True)` con los límites de PyGebra.
Admite enteros, fracciones y decimales con punto. Rechaza la coma decimal,
la notación científica y los valores no finitos.

Una configuración o dato inválido genera `ValueError` sin tabla parcial.
Los errores de celda indican su posición desde 1 en la columna entregada.
El importador conserva la correspondencia con las filas del archivo.

## Salida y precisión

El diccionario contiene `tipo`, `total`, `validos`, `ausentes` y `filas`.
Se cumple `total == validos + ausentes`. Cada fila es un diccionario.

| Campo | Significado |
| --- | --- |
| `valor` | Etiqueta de texto o número exacto (`int` o `Fraction`). |
| `absoluta` | Conteo entero del valor. |
| `relativa` | `Fraction(absoluta, validos)`. |
| `absoluta_acumulada` | Suma de los conteos hasta la fila inclusive, solo con orden significativo. |
| `relativa_acumulada` | `Fraction(absoluta_acumulada, validos)`, solo con orden significativo. |

Sin válidos, `filas` queda vacía y no se calcula ninguna proporción.
Con válidos, las relativas suman exactamente 1. El motor nunca redondea.
Para mostrar porcentajes a dos decimales, usar el [redondeo al par](../backend/redondeo.py)
sobre `10000 * proporcion.numerator` y `proporcion.denominator` y presentar
el entero resultante en centésimas de porcentaje. Tres tercios se muestran
como 33,33 % cada uno y suman visualmente 99,99 %. La acumulada final
se calcula desde los conteos y se muestra como 100,00 %.

## Integración posterior

La tabla es un resultado Python. Para JSON, conservar los racionales como
numerador y denominador exactos y mantener las etiquetas como texto.
Guardar por separado la escala completa y el texto editable del autor.
La tabla por sí sola pierde la correspondencia entre registros que exigiría
un cruce. Las tablas agrupadas necesitarán intervalos y la multirrespuesta
deberá distinguir personas de selecciones al definir su denominador.
Esos análisis, las descriptivas y la presentación en interfaz, cuaderno o
PDF quedan fuera de este contrato.

Reproducir con `uv run --locked python -m unittest tests.test_estadistica`.
