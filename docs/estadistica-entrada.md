# Cómo se lee cada etiqueta en Estadística

[Contrato del motor](estadistica.md) · [Uso de la tabla](estadistica-frecuencias.md) ·
[Pruebas](../tests/test_estadistica_entrada.py) ·
[en navegador](../tests/estadistica_entrada_browser.js)

Cada observación y cada categoría de la escala pasan por
[`normalizar_etiqueta`](../backend/estadistica.py) antes de contarse. Da igual
que se escriban, se peguen o vengan de una columna de un CSV, y la vista previa
del CSV muestra ya el resultado. El recuento bajo «Observaciones» y las fichas
para ordenar de [estadistica.js](../frontend/web/calculadora/static/calculadora/estadistica.js)
leen las líneas igual, con la salvedad de [Versiones de Unicode](#versiones-de-unicode).

1. El texto se normaliza a Unicode NFC: «Sí» compuesto y descompuesto son la
   misma categoría.
2. En los extremos se quitan los espacios Unicode, el espacio de ancho cero
   (U+200B) y la marca de orden de bytes (U+FEFF), en cualquier orden.

Una celda sin nada visible queda vacía y cuenta como **dato ausente**: sigue en
el total y no entra en los porcentajes. No se pierde ninguna fila.

El interior no se toca. Se siguen distinguiendo mayúsculas, tildes, ceros
iniciales (`01` y `1` en nominal), el espacio irrompible y U+200B o U+FEFF entre
letras, los emojis compuestos y las formas de compatibilidad (`Ａ` y `A`,
`①` y `1`: no se usa NFKC).

En una variable numérica el valor se lee después de este recorte, con el mismo
lector de números de antes. El separador decimal, los límites de tamaño y el
rechazo de tabuladores y caracteres de control no cambian; el máximo de 80
caracteres se mide sobre la etiqueta ya normalizada.

Un invisible no esconde una celda mal cortada. Si al quitar solo los espacios de
los lados una celda importada conserva un tabulador o un salto de línea dentro
(por ejemplo, U+200B, tabulador y `B`), no se recorta más y se rechaza igual que
escrita a mano. En un archivo separado por tabuladores, el tabulador sigue
siendo el separador.

## Versiones de Unicode

El servidor normaliza con las tablas de su Python; el navegador, con las suyas,
que pueden ser más nuevas. NFC da el mismo resultado en las dos mientras el texto
use solo caracteres que ambas conocen. Para que las fichas no ofrezcan una escala
que el servidor rechace, `estadistica.js` no normaliza los puntos de código que el
servidor no tiene asignados, ni compone a través de ellos. Con Python 3.13
(Unicode 15.1), U+105D2 seguido de U+0307 y U+105C9 siguen siendo dos categorías
aunque Unicode 16 las iguale.

La lista de esos puntos no está escrita en el código:
[`sin_asignar`](../frontend/web/calculadora/forms_estadistica.py) la saca del
`unicodedata` del Python en uso, una vez por proceso, y viaja en el atributo
`data-sin-asignar` del cuadro «Observaciones» (unos 4 KB). Al cambiar de Python,
el servidor y la lista cambian a la vez, sin editar nada.

Si la lista falta o llega incompleta, la hoja no propone categorías, lo dice y
deja escribir el orden a mano; el recuento y el cálculo siguen igual.

- Probado con Python 3.13, el que fijan `.python-version`, la CI y el instalador.
  `pyproject.toml` admite versiones posteriores; no se han probado.
- No está cubierto un navegador con un Unicode anterior al del servidor: podría
  no reordenar o no componer lo que el servidor sí.

## Resoluciones guardadas antes

Una ficha guardada no se reescribe: se reabre y se exporta con la entrada, el
resultado, la nota y los colores que tenía.

Al volver a calcular, el cuaderno compara la entrada ya normalizada:

- si la ficha anterior ya estaba limpia, una entrada equivalente la reutiliza,
  con su nota y sus colores;
- si la ficha anterior guardaba texto sin normalizar o con invisibles en los
  extremos, se crea otra ficha sin nota ni colores. Ocurre aunque el recuento
  coincida, por ejemplo con una columna escrita entera en forma descompuesta.

### Límite conocido: la continuidad de una ficha antigua

Una ficha antigua que escribía una etiqueta siempre igual, en forma
descompuesta o con U+200B al final, se ve y cuenta como la normalizada. Aun así:

1. se abre desde el cuaderno, con su nota y sus colores;
2. se pulsa «Crear tabla» sin cambiar nada;
3. aparece la misma tabla, pero guardada en una ficha nueva, sin la nota ni los
   colores.

La ficha original no cambia: conserva datos, resultado, nota, colores y huella,
y la nota se puede copiar desde ella. No se pierde ningún dato guardado; se
pierde la continuidad entre las dos fichas. Desde la segunda vez, el texto
descompuesto y el compuesto llegan a la misma ficha nueva.

Una escala antigua con dos niveles que ahora son el mismo se reabre tal cual,
junto a un aviso de categorías repetidas: para volver a contar hay que dejar uno.

## Límites

- Otros caracteres invisibles (U+2060, U+200E, U+00AD…) siguen formando parte
  de la etiqueta.
- El nombre de la variable, la definición y los encabezados del CSV no pasan
  por este contrato.
- Un texto de más de 4000 caracteres no se normaliza y tampoco se cuenta: el
  motor y la hoja lo rechazan, sea una observación o una categoría de la escala.
