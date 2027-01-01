# Borradores de la interpretación

[Volver a la documentación](README.md) · [Tabla de frecuencias](estadistica-frecuencias.md)

Un envío que PyGebra rechaza (texto demasiado largo, cuaderno ocupado, ficha eliminada o
cuaderno reabierto) no guarda nada. El texto vuelve a la pantalla tal como se escribió, con sus
espacios y saltos. El recorte de los extremos solo se aplica a lo que sí se guarda.

## Con JavaScript

- La página de rechazo avisa antes de salir, aunque no escribas nada más.
- Si la ficha sigue identificada, el texto queda como borrador de esa pestaña y vuelve al
  reabrirla, con el aviso de que todavía no está en el cuaderno.
- Un guardado válido limpia el borrador.
- «Volver a la tabla sin este texto» lo descarta sin preguntar.
- Volver atrás o recargar no sustituye un borrador más nuevo ni recupera uno ya guardado.
- «Atrás» puede repintar una hoja antigua, con la nota de cuando se cargó. Que el borrador coincida
  con ella no dice que esté guardado: la hoja vuelve a pedir la nota de la ficha y retira el
  borrador solo si es la misma ficha, ya tiene ese texto y nada cambió mientras respondía. Sin
  respuesta, con error o con otra nota, el borrador, su partida y su aviso se quedan.
- Esa respuesta puede llegar tarde, cuando otra página de la pestaña ya escribió, guardó o descartó
  un borrador. Entonces no lo cambia ni lo recupera, aunque el nuevo diga exactamente lo mismo: cada
  cambio lleva su propio número.
- También puede llegar después de que sigas escribiendo en la misma hoja, aunque vuelvas a dejar el
  mismo texto. Esa respuesta es de antes de la edición: no cambia nada y la hoja pregunta otra vez.
  Solo la segunda respuesta puede retirar el borrador o decir de qué nota parte.
- Si el navegador guardó la hoja entera en su caché de retroceso y la restaura, ocurre lo mismo con
  lo que preguntó antes de dormir. Si no la guardó, la carga de nuevo y pregunta desde el principio.
- Abrir o reabrir la ficha solo lee: nunca guarda. Recargar la página de rechazo es distinto: el
  navegador pide confirmar el reenvío y, si lo confirmas, envía otra vez ese texto.
  - Si el motivo sigue, lo rechaza de nuevo, sin devolverlo a la ficha si ya lo guardaste o
    descartaste.
  - Si el cuaderno estaba ocupado y ya está libre, **lo guarda**, aunque lo hubieras descartado. Si
    la nota cambió entretanto, muestra las dos.
- Mientras una hoja antigua no confirme la nota de la ficha, todo lo que escribas en ella queda como
  borrador, aunque coincida con el texto que mostraba. Al reabrir la ficha se retira si ya está
  guardado.

El borrador pertenece a la marca de la ficha, no a su número: una ficha nueva con el mismo
número, aunque repita la pregunta y los datos, no lo recibe.

## Dos ventanas sobre la misma tabla

La marca dice de qué ficha es un texto; no dice sobre qué nota se escribió. Por eso la hoja lleva
además la **partida**: la huella (SHA-256) de la interpretación guardada que mostraba al empezar.
Al guardar, el almacén la compara con la que hay, en la misma transacción que escribe:

| Lo guardado ahora | Resultado |
|---|---|
| Es la nota de partida | Se guarda |
| Ya es el texto que envías | Se da por guardado: repetir un envío no es un conflicto |
| Es otra nota, también si está vacía | No se guarda nada y la página muestra las dos |

En esa página puedes editar la tuya, reemplazar la guardada o conservarla y descartar la tuya.
«Reemplazar» solo vale para la nota que la página enseñó: si llega otra mientras decides, vuelve a
preguntar. Un envío sin partida, o con una que no coincide, también pregunta.

El borrador guarda su partida. Si falta o no corresponde a ese texto (lo dejó otra versión o no cupo
en el navegador), el texto se conserva y «Guardar» pregunta. Uno recuperado, devuelto por un rechazo o repintado al aplicar
colores sigue siendo antiguo si la nota cambió: la hoja lo dice y «Guardar» compara. Salir de la
comparación no decide nada. Los colores no cuentan como otra nota y se guardan aparte.

Se compara el texto y no una fecha ni un contador. La fecha de uso solo distingue segundos y
cambia también con los colores. Un contador obligaría a cambiar los documentos y no vería lo que
guarde una compilación que no lo lleve. Así, el documento queda igual que antes y v0.22.0 abre el
cuaderno sin diferencias.

## Sin JavaScript

El rechazo devuelve el texto en el mismo cuadro. No hay borrador de pestaña ni aviso al salir. La
comparación de las dos notas funciona igual. Si guardas, vuelves atrás a una hoja que el navegador
no recargó y guardas de nuevo, puede preguntar por la nota que acabas de guardar tú.

## Límites

- Si la ficha se eliminó, el texto solo vive en la página de rechazo: cópialo antes de salir.
- El borrador dura lo que la pestaña. Si el navegador no permite guardarlo, queda el aviso al
  salir.
- La pestaña guarda un solo borrador por ficha: vale lo último que escribas, aunque sea en una hoja
  anterior a la que volviste.
- Si otra ventana guarda otra nota y después alguien repone la que tú leíste, no se avisa: al
  guardar hay exactamente el texto del que partiste, y el intermedio ya lo quitó quien lo repuso.
- Sin borrador, «Atrás» puede mostrar la hoja con la nota de antes y sin aviso. También si la restaura
  la caché de retroceso y no habías enviado nada desde ella ni quedaba una respuesta por llegar. Si
  escribes ahí, «Guardar» compara.
- Solo compara esta versión. Una compilación de desarrollo anterior puede sustituir una nota sin
  avisar, aunque lo que guarde sí se nota aquí. La v0.22.0 publicada no tiene Estadística y no edita
  notas.
- Los colores no se comparan: vale el último cambio.

## Pruebas

```bash
uv run --locked python -m unittest tests.test_estadistica_borrador tests.test_estadistica_concurrencia
```

La primera pide las páginas a Django y ejecuta `estadistica.js` en Node sobre un DOM mínimo
(`tests/estadistica_borrador_runner.mjs`). La segunda usa dos sesiones que envían lo que enviaría cada
página sin JavaScript, también a la vez y sobre conexiones distintas de SQLite. No sustituyen la
comprobación en un navegador de los avisos al salir ni de la caché de retroceso.
