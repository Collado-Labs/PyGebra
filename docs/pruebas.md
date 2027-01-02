# Pruebas y verificaciones

[Índice de documentación](README.md) · [Portada](../README.md)

Desde la raíz del repositorio:

```bash
uv lock --check
uv sync --locked
uv run --locked python -m unittest discover -v
uv run --locked python manage.py check
uv run --locked python -m compileall -q actualizador backend frontend tests main.py manage.py desktop.py
git diff --check
```

Para cambios en Markdown, `uv run --locked python -m unittest tests.test_documentacion`
comprueba rutas relativas, imágenes, anclas y cierre de los bloques de código.
Revisa en GitHub los recursos y fragmentos que cambiaste.

El [registro de pruebas por hito](registro-pruebas.md) conserva las validaciones con
fecha de cada versión y de cada PR. No hace falta leerlo para verificar un cambio;
consúltalo cuando toques esa área.

## Suite de Windows en dos grupos

En CI, la suite de Windows se reparte entre dos ejecutores y Ubuntu la corre completa.
[`scripts/reparto_pruebas.py`](../scripts/reparto_pruebas.py) hace el descubrimiento
habitual, asigna módulos completos al grupo menos cargado y deja en
`build/pruebas-windows/` lo que cada grupo descubrió y ejecutó. Para reproducirlo:

```bash
uv run --locked python -m unittest discover -v                 # la suite en serie
uv run --locked python -m scripts.reparto_pruebas 1            # grupo 1
uv run --locked python -m scripts.reparto_pruebas 2            # grupo 2
uv run --locked python -m scripts.reparto_pruebas verificar    # ambos equivalen a la serie
```

`Suite Python de Windows` solo pasa si pasan ambos grupos y la verificación: mismo SHA,
entorno y descubrimiento, cada prueba ejecutada una sola vez y con el resultado que
declara (`ok`, `@skip` con su motivo o `@expectedFailure`). Un módulo nuevo entra solo.
En el CI se añade `--ci`, que exige además el SHA del evento, Windows, el Python de
`.python-version` y Typst obligatorio.

El reparto rechaza lo que no puede garantizar, aunque la serie lo admita:

- una `unittest.TestSuite` con ejecución propia en `load_tests` (la ordinaria sí vale);
- dos pruebas con el mismo identificador, por ejemplo al importar una clase de pruebas;
- un módulo que lanza `SkipTest` al importarse: usa `@skipUnless` en sus clases;
- una omisión decidida al ejecutar, con `skipTest()` o en `setUpClass`.

La tabla `SEGUNDOS` del script únicamente equilibra los grupos; actualízala si sus
tiempos, que imprime la verificación, se separan.

Medido el 2027-01-01 en cuatro pares sobre el commit `c7ab7ea`, el último control requerido
terminó entre 3:21 y 7:15 min antes que en serie (mediana 6:14, 46 %), sin más minutos
de máquina apreciables. El límite actual es el grupo más lento, seguido de Ubuntu.

Para volver a la serie, revierte el PR que introdujo el reparto
([#220](https://github.com/Collado-Labs/PyGebra/pull/220)): los nombres de los checks
no cambian y no hay que tocar las reglas de las ramas.

## Navegador en CI

Cada runner DOM (`tests/<nombre>_browser.py` + `.js`) sirve la app real con una
página de pruebas que escribe un caso por fila en `#resultados` y el recuento
`a/b` en `#total`. [`tests/navegador.mjs`](../tests/navegador.mjs) los ejecuta sin
ventana por CDP (Node 22, sin dependencias):

```bash
uv run --locked node tests/navegador.mjs                       # la selección de CI
uv run --locked node tests/navegador.mjs secante conjuntos     # runners concretos
```

Usa Chrome o Edge (o la ruta de `NAVEGADOR`), un perfil nuevo por runner, foco
emulado y reproducción de audio sin gesto de usuario. Un runner falla si `a ≠ b`,
si no escribe `#total` en `NAVEGADOR_LIMITE_MS` (240 s por defecto) o si su
servidor muere, por ejemplo porque otro proceso ya ocupa su puerto. Ante un fallo
imprime los casos fallidos y la consola, y deja en `build/navegador/` (o
`NAVEGADOR_SALIDA`) las filas, la consola, la salida del servidor y una captura.
En CI ese directorio se publica como artefacto `navegador-diagnostico`. No hay
reintentos: un caso que falla hace fallar el job.

### Selección

El job `navegador` (Ubuntu, Chrome) ejecuta un runner por área prioritaria:

| Área | Runners |
|---|---|
| Navegación | `escritorio`, `buscador` (incluye explorador del área y música) |
| Edición matricial y teclado | `entradas`, `operandos`, `teclado` |
| Formato numérico | `claridad` |
| Gráficas de raíces | `biseccion`, `secante` |
| Raíces reabiertas desde el cuaderno | `cuaderno_raices` (muestras guardadas y zoom histórico) |
| Cálculo | `calculo` (límites, derivadas, integrales y recuperación de la gráfica) |
| Resultados de ED y Análisis vectorial | `medidas` (fracciones y radicales enormes a 320, 390, 820 y 1280 px en los cinco estilos, claro y oscuro: sin desborde ni recorte, √ junto a su radicando, ∫ junto a sus límites y desplazamiento local con teclado) |
| Estadística | `estadistica` (escribir e importar dan la misma tabla y gráfica, CSV ambiguo, orden ordinal, interpretación y cinco estilos, claro y oscuro, de 320 a 1440 px) |
| Métodos iterativos | `iterativos` |
| Conjuntos | `conjuntos` |
| Independencia lineal | `independencia` |
| Cuaderno de resoluciones | `resoluciones` (organizar por rangos, arrastre y teclado, contexto conservado, cinco estilos, claro y oscuro, móvil y sin JavaScript) |
| Exportar PDF | `exportacion` (PDF real en la vista previa, recomposición, cambios rápidos, cancelación; necesita el compilador de `scripts/obtener_typst.py`) |
| Movimiento | `movimiento` (con `prefers-reduced-motion: reduce` emulado por CDP: la puerta de «Otros» y los rincones de Cálculo, ED y AV cambian de estado sin transiciones) y `movimiento_normal` (el mismo runner sin esa preferencia: la puerta conserva su rebote y el gesto del panel destacado corre al llegar al área y se repite al cambiar de tema) |

Quedan fuera por coste o solapamiento, y se ejecutan a mano cuando su área
cambia: `resultado` (184 s, el más lento; cubre Exacto/Decimal como `claridad`),
`entrada_edicion` y `menu_edicion` (portapapeles: su comportamiento nativo solo
es fiel en WebView2), `newton_raphson` y `regla_falsa` (misma gráfica que
`biseccion` y `secante`), `determinantes`, `inversa`, `feedback`, `presentacion`,
`pulido` y `residual`. `fluidez` mide tiempos con Playwright y no tiene recuento.
Las verificaciones de WebView2 (portapapeles nativo, menú contextual, preferencias
en archivo, ventana de pywebview) siguen siendo manuales sobre el ejecutable.

### Limitaciones investigadas (2026-11-26)

Medido en Edge 158 sin ventana, en serie: los 21 runners con recuento pasan en una
primera vuelta (≈ 530 s en total).

- **Música del buscador.** El caso «pausar antes de preparar las muestras» espera
  `AudioContext.resume()`. Sin ventana no hay gesto de usuario y esa promesa no se
  resuelve nunca: sin la bandera el runner se detiene en el caso 17 de 21. Con
  `--autoplay-policy=no-user-gesture-required` (equivale al clic real que da el
  usuario) pasa 11 de 11 veces. El caso conserva todas sus aserciones.
- **Explorador del área.** Sin fallos en 16 ejecuciones: 11 en serie y 5 con
  otros cuatro runners y un build de PyInstaller en paralelo. No se reprodujo. La
  intermitencia anterior se vio con un driver sin la bandera de audio, en el que el
  buscador nunca terminaba y se relanzaba junto a otros runners; queda como no
  confirmada, no como corregida.
- **`resultado` bajo carga.** 111/111 en serie (184 s) y 111/111 con cuatro
  procesos de runners y el build en paralelo (231 s): el bloqueo no se reprodujo.
  Si vuelve a ocurrir, el límite de tiempo del driver lo convierte en un fallo con
  las filas ya escritas, que señalan el caso detenido. CI no lo incluye y ejecuta
  los runners de uno en uno.
- **`escritorio`: modo web en el primer caso.** Al repetirlo falló 12 de 12 veces
  en «Alt+←/→ recorren GET y POST» (`data-desktop` ausente). El servidor de pruebas
  cambia `DESKTOP_MODE` con `override_settings`, que modifica los ajustes globales y
  no los del hilo. El navegador pidió `/` dos veces a la vez y, en la primera
  renderización (la más lenta), una petición restauró los ajustes mientras la otra
  renderizaba. Un candado alrededor de esos ajustes lo corrige: 12 de 12 correctas.
  La aplicación no usa `override_settings`; el defecto era del runner.
- **Driver.** En Windows el perfil del navegador queda bloqueado un instante tras
  cerrarlo (`EBUSY`); su borrado ya no puede tumbar los runners siguientes.

### Lo que no cubre ninguna prueba automatizada

Los runners comprueban el DOM, el foco, el orden y los atributos ARIA, pero no lo
que **oye** un usuario de lector de pantalla ni lo que hace un **dedo** real. Los
eventos táctiles son sintéticos (`pointerType` asignado por la prueba), y Chrome
sin ventana no emite gestos. Siguen pendientes de validación manual con NVDA o
Narrador y en una pantalla táctil física:

| Requiere | Qué falta comprobar |
|---|---|
| Lector de pantalla | Que las regiones `aria-live` (presentes en 13 plantillas: buscador en vivo, resultado desactualizado, estado de Actualizaciones, recta y Venn de Conjuntos, entre otras) se anuncien una vez y sin cortar la lectura en curso |
| Lector de pantalla | La lectura de fórmulas y sustituciones de los métodos de raíces y de los valores redondeados («redondeado; valor almacenado …») |
| Lector de pantalla | La navegación por tablas de matrices, por las cuadrículas `celda_<matriz>_<i>_<j>` y por los campos del diagrama de Venn con la barra de símbolos |
| Lector de pantalla | Los pasos de Actualizaciones (`aria-current="step"`) y el menú de edición abierto con Shift+F10 o la tecla Menú |
| Pantalla táctil | Explorador del área: el primer toque muestra la herramienta y el segundo la abre |
| Pantalla táctil | Conjuntos: escribir en las regiones pequeñas del diagrama de tres conjuntos y proponer un punto de la recta con un toque sin arrastre |
| Pantalla táctil | Gráficas de raíces: arrastrar las líneas de x₀, x₁ o del intervalo y acercar con pellizco |
| Pantalla táctil | Menú de edición con pulsación larga (el código distingue `touch` y `pen` del ratón) y teclado matemático sin teclado físico |
