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
- «Atrás» puede repintar la hoja de antes de guardar. La hoja vuelve a pedir la nota de la
  ficha y retira el borrador solo si es la misma ficha, ya tiene ese texto y nada cambió
  mientras respondía. Sin respuesta, con error o con otra nota, el borrador y su aviso se quedan.

El borrador pertenece a la marca de la ficha, no a su número: una ficha nueva con el mismo
número, aunque repita la pregunta y los datos, no lo recibe.

## Sin JavaScript

El rechazo devuelve el texto en el mismo cuadro. No hay borrador de pestaña ni aviso al salir.

## Límites

- Si la ficha se eliminó, el texto solo vive en la página de rechazo: cópialo antes de salir.
- El borrador dura lo que la pestaña. Si el navegador no permite guardarlo, queda el aviso al
  salir.
- Dos ventanas sobre la misma ficha no se comparan: un borrador recuperado puede cubrir una
  nota que otra ventana guardó después, y guardarlo la sustituye.

## Pruebas

```bash
uv run --locked python -m unittest tests.test_estadistica_borrador
```

Piden las páginas a Django y ejecutan `estadistica.js` en Node sobre un DOM mínimo
(`tests/estadistica_borrador_runner.mjs`). No sustituyen la comprobación en un navegador de
los avisos al salir ni de la caché de retroceso.
