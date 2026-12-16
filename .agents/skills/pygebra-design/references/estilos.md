# Una intención, cinco lenguajes

Contenido: [Qué es un estilo](#qué-es-un-estilo) · [Los cinco](#los-cinco) · [Método](#método) · [Ejemplo: el selector de «Otros»](#ejemplo-el-selector-de-otros) · [Trampas conocidas](#trampas-conocidas)

El detalle de cada homenaje (referencias originales, medidas, animaciones y contraste) está en `docs/temas-homenaje.md`. Aquí se explica cómo pensar en los cinco a la vez.

## Qué es un estilo

El **estilo** (Opciones → Apariencia) y el **tema** claro u oscuro son decisiones independientes, así que hay diez combinaciones. Todos los estilos comparten la estructura HTML, el catálogo, los formularios, el motor y la lectura del resultado. Un estilo cambia la atmósfera, la composición, la navegación y el movimiento.

Los tres homenajes honran los proyectos hermanos del curso. La idea es que, durante un momento, parezca que se usa otra calculadora, aunque siga siendo PyGebra. Los gráficos son originales, inspirados en el lenguaje de cada proyecto y no copiados de él, y cada uno conserva su crédito.

## Los cinco

| Estilo | Lugar | Materiales | Verbos de movimiento | Selección |
|---|---|---|---|---|
| **Estudio** | Una habitación acogedora, de día y de noche | Papel cálido, índigo nocturno, madera, luz con fuente | Acercarse, entreabrir, encender, desenfocar | Un objeto que hace su gesto; la cámara se acerca |
| **Minimalista** | Ninguno: la estructura desnuda | Neutros y un acento verde para acción, enlace, selección y foco | Aparecer con sobriedad | Acento y borde |
| **ChocoLab** | Un laboratorio cálido | Cacao, cobre, papel crema, cuadrícula sepia, serifa cursiva | Subir unos píxeles, derramarse en círculo | Borde cobre, relieve |
| **BelugaCalc** | Una aplicación de escritorio fluida | Agua clara y océano nocturno, cristal, píldoras, chips monoespaciados entre corchetes | Deslizar, flotar, viajar (la bola y su muesca) | Bola celeste, línea de acento |
| **HeyAlgb** | Un cartel intenso (fanzine de día, escenario de noche) | Rojo, negro y blanco, diagonales, placas trapezoidales, sombra dura | Estampar, cortar, saltar de golpe | Bloque rojo inclinado, salto lateral |

**Minimalista es la prueba de la estructura.** Si una interacción no funciona bien en Minimalista, sin ilustraciones ni efectos, el problema está en la estructura y no en el arte. Diséñala primero ahí y después vístela.

## Método

1. Escribe la intención en una frase sin nombrar estilos: «abrir otras áreas como quien cruza a otra sala».
2. Resuélvela en Minimalista: orden, foco, teclado, sin JavaScript, movimiento reducido.
3. Tradúcela a cada lenguaje con sus propios materiales y verbos. Pregunta qué haría *ese* proyecto, no cómo se pinta Estudio con otros colores.
4. Pon el arte en el archivo de su estilo (`estudio.css`, `homenaje-*.css`). La plantilla común solo añade los ganchos mínimos (una clase, un `data-*`, un `span` decorativo con `aria-hidden`) y los demás estilos los ocultan o reinterpretan.
5. Revisa las diez combinaciones. De noche, los homenajes cambian de carácter (ChocoLab pasa al cacao; HeyAlgb, del fanzine al escenario), no solo de luminosidad.

## Ejemplo: el selector de «Otros»

Una sola estructura (`<dialog>` con filas de módulos) y cinco lecturas:

- **Estudio:** una puerta del diorama se abre, la cámara entra y la luz de la puerta tiñe el fondo. Cada módulo aparece con su rincón.
- **Minimalista:** un panel sobrio con filas claras y estado «Próximamente» legible.
- **ChocoLab:** tarjetas cálidas en cuadrícula, con borde cobre.
- **BelugaCalc:** notaciones como chips monoespaciados entre corchetes, igual que en su menú de módulos.
- **HeyAlgb:** placas rojas inclinadas con sombra sólida, título como pegatina sesgada y mayúsculas en los nombres.

Ninguno cambia el contrato del selector: foco, historial, Escape, apertura sin JavaScript y movimiento reducido.

## Trampas conocidas

- **Mayúsculas en HeyAlgb:** nunca sobre notación matemática (`Ax = b` no es `AX = B`). Aplícalas a nombres de áreas y rótulos, no a herramientas ni fórmulas.
- **`clip-path` sobre un elemento enfocable** recorta su contorno de foco. Recorta un `::before` que haga de placa y deja el elemento intacto.
- **Pseudo-elementos en un contenedor `grid`** se apilan como filas; para unos corchetes alrededor de un chip, usa `inline-flex`.
- **Contraste:** todos los pares de texto y fondo cumplen AA en las diez combinaciones (ver «Verificación de contraste» en `docs/temas-homenaje.md`). Un color de homenaje que no lo cumple se ajusta sin perder su carácter.
- **Composición de bienvenida:** las portadas de los homenajes tienen su altura y su respiración. No las comprimas para que el catálogo suba.
- **Animaciones** solo dentro de `prefers-reduced-motion: no-preference`. `tests/test_temas_homenaje.py` y `tests/test_microinteracciones.py` fijan qué se puede animar y cómo.
