# Tabla de frecuencias

[Volver a la documentación](README.md) · [Contrato del motor](estadistica.md)

Organiza las respuestas de **una** variable: cuántas veces aparece cada valor, qué parte
representa y cómo se ve en una gráfica de barras. Después escribes tu interpretación y todo
pasa junto al PDF. Está en «Otros» → Estadística, en `/estadistica/frecuencias/`, para la web
local y el escritorio. La consola todavía no la incluye.

## Uso

1. **Datos.** Nombra la variable y escribe una observación por línea. También puedes pegar una
   columna de una hoja de cálculo o abrir «Importar un CSV».
2. **Tipo.** Decide el orden de la tabla. PyGebra no lo deduce de los datos.

   | Tipo | Orden de las filas | Acumuladas |
   | --- | --- | --- |
   | Nominal | Primera aparición | No |
   | Ordinal | El que escribes, de menor a mayor | Sí |
   | Numérica | De menor a mayor | Sí |

3. **Resultado.** La hoja muestra la tabla y las barras, con las observaciones válidas (n) y
   las que están en blanco.
4. **Interpretación.** La escribe quien firma el trabajo. PyGebra no la redacta. «Guardar
   interpretación» la conserva en el cuaderno; «Guardar y preparar PDF» abre además la
   exportación con esta resolución elegida.

   El PDF siempre usa la interpretación **guardada**. «Exportar PDF» no guarda nada: con
   JavaScript, lo escrito sin guardar se conserva en esa pestaña y vuelve al reabrir la ficha
   en ella; sin JavaScript, el enlace abre otra pestaña y la hoja queda como estaba. Cerrar la
   pestaña (o la app) descarta el borrador.

   El borrador, «Guardar interpretación» y los colores de la gráfica pertenecen a una ficha
   concreta, no a su número. Si la borras, una ficha nueva no hereda su texto aunque reciba el mismo número, y un envío desde una
   página abierta antes del borrado se rechaza conservando lo escrito. Tampoco exporta ni añade
   a un ejercicio desde esa página: «Exportar PDF», «Guardar y preparar PDF» y «Añadir» avisan
   de que está desactualizada.

   Si otra ventana guardó una interpretación distinta después de que abrieras la hoja, «Guardar» no
   la sustituye: muestra las dos y decides cuál se queda. Los detalles están en
   [Borradores de la interpretación](estadistica-borradores.md#dos-ventanas-sobre-la-misma-tabla).

### Qué cuenta como dato

- Un tabulador indica un rango de varias columnas, aunque las celdas vecinas estén vacías: la
  hoja no lo cuenta y conserva el texto. Copia una sola columna o usa el importador.
- Una línea en blanco es una observación ausente. Suma en el total y **no** entra en las
  proporciones: todos los porcentajes se calculan sobre n, y la hoja y el PDF lo dicen.
- Se quitan los espacios de los extremos. `NA`, `0`, `Sí` y `sí` son respuestas distintas y se
  respetan como están escritas.
- En una variable numérica, `7`, `7.0` y `14/2` son el mismo valor.
- En una ordinal, las categorías sin respuestas no ocupan fila; aparecen debajo de la tabla
  como «Sin observaciones».

Las proporciones son fracciones exactas. Los porcentajes se redondean a dos decimales, así que
su suma visible puede ser 99.99 % o 100.01 %.

### Decimales

Elige punto o coma. Si un dato lleva el otro signo, la hoja señala la observación y no
calcula: `1,234` podría ser un decimal o un millar. Los millares van sin separar.

## Importar un CSV

El archivo se previsualiza antes de usarse. Importar solo rellena «Observaciones» (y el nombre
de la variable, si está vacío o sigue siendo el que puso la aplicación; un nombre escrito por
ti no se toca): desde ahí, escribir e importar siguen el mismo camino.

| Situación | Qué hace |
| --- | --- |
| Un solo separador (`,`, `;` o tabulador) da filas iguales | Lo usa y lo indica |
| Hay dos lecturas posibles, como una columna `6,5` | No elige: pide el separador |
| Una fila tiene más o menos campos | Indica la línea y cuántos esperaba |
| Comillas sin cerrar | Indica la línea donde empieza la fila |
| No es UTF-8 | Lo lee como Windows-1252 y pide revisar tildes y ñ |
| Libro de Excel, binario, vacío o solo encabezado | Lo rechaza y dice cómo guardarlo |
| Línea vacía | Con varias columnas se omite y se avisa; con una sola es un dato ausente |
| Salto de línea dentro de una celda | Rechaza la columna e indica la fila |

Un CSV con errores no cambia lo que ya había en la hoja.

El importador es un componente que otra hoja puede incluir:
[`importador_csv.py`](../frontend/web/calculadora/importador_csv.py) recibe los nombres de sus campos
de datos y de nombre, y [`importar_csv.html`](../frontend/web/calculadora/templates/calculadora/components/importar_csv.html)
recibe `destino_id` y `destino_rotulo`. Sus estilos siguen en `styles/estadistica.css`.

## Colores de la gráfica

Debajo de las barras, «Colores de la gráfica» cambia su aspecto sin volver a contar.

| Control | Qué hace |
| --- | --- |
| Un solo color / Un color por categoría | El mismo para todas las barras o la secuencia de la paleta |
| Paleta | PyGebra (la original), Informe, Presentación, Impresión (grises) o Daltonismo (Okabe-Ito) |
| Color de todas las barras | Uno elegido a mano; elegir otra paleta lo reemplaza |
| Color de una categoría | Fija el de esa barra y se conserva al cambiar de paleta |
| Restaurar colores originales | Vuelve al acento del estilo en pantalla y al verde de la marca en el PDF |

Cada cambio se guarda solo con la tabla (sin JavaScript, con «Aplicar colores»). Salir de la hoja
espera al último guardado; si falló, «Exportar PDF» y «Guardar y preparar PDF» lo reintentan y no
avanzan hasta lograrlo. Sin JavaScript, la interpretación a medio escribir vuelve a la pantalla tal
como estaba al aplicar, quitar o restaurar, pero no se archiva hasta guardarla. Si la ficha se
eliminó o sustituyó mientras la hoja se volvía a mostrar, solo vuelve ese texto, para copiarlo:
sin tabla, sin «Exportar PDF» y sin «Añadir a un ejercicio». Los colores no
entran en la huella: recalcular los mismos datos recupera los que había, y cambiar los datos crea
otra resolución con los originales. Las fichas anteriores se abren con los originales.

El color nunca es la única señal: cada barra lleva su categoría y su valor. Las paletas se repiten
cuando hay más categorías que colores, y un color elegido lleva un borde para que no desaparezca si
se parece al fondo. La regla está en
[`apariencia_grafica.py`](../frontend/web/calculadora/apariencia_grafica.py), que usan la hoja y el PDF.

## Límites

| Entrada | Máximo |
| --- | --- |
| Observaciones o filas de datos | 5000 |
| Valores distintos | 60 |
| Longitud de una observación | 80 caracteres |
| Longitud del nombre de la variable | 500 caracteres |
| Archivo CSV | 512 KB y 60 columnas |
| Definición e interpretación | 400 y 4000 caracteres |

Pasarse en observaciones, valores, archivo o interpretación produce un mensaje con el límite y
no recorta los datos. Los cuadros de nombre y definición no admiten más texto, y un encabezado de
CSV de más de 500 se propone recortado y con una marca calculada a partir del texto completo,
para que dos preguntas que empiezan igual no compartan ficha. En la columna de la tabla, un
nombre de más de 80 caracteres se sustituye por «Valor» (el título lo muestra entero) y en el
cuaderno se abrevia por el medio, con una marca corta que distingue dos preguntas que solo
cambian en la parte omitida.

## Cuaderno y PDF

Cada cálculo se guarda solo. Se archivan las observaciones una por una, incluidas las
ausentes, la escala, la tabla con sus fracciones exactas, los colores elegidos y la interpretación. Del CSV solo queda
la columna usada. Al reabrir se muestra lo guardado, sin volver a contar.

La interpretación pertenece a su resolución. Repetir el mismo cálculo recupera la que ya
estaba escrita; cambiar los datos crea otra resolución con la interpretación vacía.

### Fichas anteriores con el nombre recortado

Antes, el nombre importado se recortaba a 80 caracteres y dos preguntas que empezaban igual, con
las mismas respuestas, compartían ficha. Esas fichas se siguen abriendo tal cual. Importar ahora
la pregunta completa crea una ficha nueva y **no** hereda la nota antigua, porque no se puede
saber a cuál de las preguntas pertenecía: ábrela desde el cuaderno y copia el texto si es el
tuyo. Una nota que ya fue sustituida por otra no está en el cuaderno y PyGebra no puede
recuperarla; solo queda en un PDF exportado antes, o en una copia del archivo del cuaderno.

El PDF incluye la variable, su definición, la tabla, la figura y la interpretación. El nivel
«Completo» añade las primeras 100 observaciones; «Respuestas» omite la figura. Si falta la
interpretación, la exportación avisa y permite continuar.

## Fuera de alcance

Preguntas de respuesta múltiple, tablas de contingencia, intervalos de clase, medidas
descriptivas, probabilidad y un editor de informes (portada, objetivos, anexos).

## Verificación

Los datos de pruebas y ejemplos son inventados.

```bash
uv run --locked python -m unittest tests.test_estadistica tests.test_estadistica_web -v
uv run --locked python -m unittest tests.test_resoluciones tests.test_exportacion tests.test_navegacion
uv run --locked node tests/navegador.mjs estadistica
```

El runner recorre la hoja en un navegador real: escribe, importa el mismo conjunto y compara tabla
y gráfica, corrige un CSV ambiguo, ordena categorías, guarda la interpretación y mide los cinco
estilos, en claro y oscuro, a 320, 390, 820, 1280 y 1440 px.

Para probar a mano sin tocar tu cuaderno:

```powershell
$env:ALGEBRA_RESOLUCIONES = Join-Path $env:TEMP 'pygebra-estadistica.sqlite3'
uv run --locked python manage.py runserver 127.0.0.1:8177
```

Abre <http://127.0.0.1:8177/estadistica/frecuencias/?ejemplo=acuerdo>. La exportación necesita el
compilador que obtiene [`scripts/obtener_typst.py`](../scripts/obtener_typst.py).
