# Estudio: la habitación como gramática

Contenido: [La idea](#la-idea) · [Cámara y profundidad](#cámara-y-profundidad) · [Rincones y gestos](#rincones-y-gestos) · [Luz](#luz) · [Movimiento](#movimiento) · [Sonido](#sonido) · [La hoja de trabajo](#la-hoja-de-trabajo) · [Proporción y ritmo](#proporción-y-ritmo) · [Extender la habitación](#extender-la-habitación)

La descripción técnica completa, con sus archivos, está en `docs/interfaz.md` (sección «Estudio»). Aquí se explica qué significa cada pieza y cómo seguir construyendo con ella.

## La idea

Estudio es una habitación acogedora con referencias geek originales, de día y de noche. Quien usa PyGebra no navega entre páginas: **se mueve por un lugar**. Inicio es la vista general de la habitación. Un área es acercarse a uno de sus rincones. Una herramienta es sentarse a la mesa, con la sala desenfocada detrás.

Esa metáfora es la razón de casi todas las decisiones visuales de Estudio. Cuando dudes, pregúntate qué haría una persona en esa habitación.

## Cámara y profundidad

- La habitación (`components/escena.html`) es un SVG fijo y decorativo. La cámara (`.escena-camara`) se desplaza y escala según dónde estés (`body[data-vista]`, `data-area`).
- **Profundidad es jerarquía.** Cuanto más adentro estás, más tranquila queda la sala: más desenfoque, un velo más opaco y nada de animación ambiental. En la mesa de trabajo la hoja cuadriculada manda y la habitación solo se intuye.
- La cámara se acerca **porque** bajas: el desplazamiento vertical forma parte del relato. Por eso no conviene comprimir una portada para que todo quepa en la primera pantalla.
- Entre documentos, la cámara viaja de un encuadre a otro (`@starting-style` más el estado guardado en la sesión) y el rincón del canal se convierte en el del área (View Transitions). Si el navegador no puede, la página simplemente aparece.

## Rincones y gestos

- Cada área tiene un rincón (`components/diorama.html`), y todos comparten el mismo lienzo y la misma línea de suelo. Así funcionan como habitaciones vecinas y no como ilustraciones sueltas.
- Un rincón contiene **un objeto que alude a la matemática del área** y **un gesto** que reproduce su operación central en miniatura al enfocarlo o pasar el cursor. El vector se duplica, la cuenta del ábaco se lleva, el extremo b salta al punto medio, un peón entra en A ∩ B.
- Un buen gesto se entiende sin texto y dura poco. Si hay que explicarlo, sobra.
- **«Otros» es una puerta**, porque lleva a otras habitaciones. Se entreabre al acercarse y se abre del todo mientras el selector está abierto.
- Un área sin rincón propio recibe una sala **«por estrenar»**: cajas rotuladas con su notación, un cuadro aún sin colgar y una lámpara. Comunica «está llegando», no «está vacía». Así, añadir un área nunca deja un hueco feo.
- No repitas dentro de un rincón un objeto que ya está en la habitación (estanterías, ventana, escritorio): rompe la ilusión de que el rincón es una parte de esa sala.

## Luz

- La luz tiene **fuente**: el sol entra de día; de noche se encienden la lámpara, la pantalla y las luces de cordel. El tema oscuro es la misma habitación de noche, no una paleta invertida.
- La luz señala causa y destino. Al abrir «Otros», la luz cálida de la puerta se derrama sobre el fondo desde el lugar de la tarjeta.
- Usa la luz para enfatizar, no los bordes ni las sombras gruesas. Un velo con una luz dirigida comunica más que un gris uniforme.

## Movimiento

- **Dirección:** avanzar se acerca y volver se aleja. `html[data-dir]` decide la dirección antes del primer pintado.
- **Origen:** lo que se abre nace desde lo que lo abrió (el panel crece desde la tarjeta) y vuelve hacia allí al cerrarse.
- **Anticipación y compromiso:** el hover anticipa (la puerta se entreabre) y la activación consuma (la puerta se abre). Son dos estados del mismo objeto, no dos animaciones distintas.
- **Brevedad:** los gestos y las entradas duran décimas de segundo; solo la cámara viaja algo más. Los cierres son más rápidos que las aperturas. Las entradas escalonadas tienen un tope corto.
- **Nunca se espera a una animación.** Las capas de transición no reciben el puntero y ningún contenido depende de que algo termine de moverse.
- **Ambiente con mesura:** los bucles (luces, vapor) solo se mueven en la bienvenida y se pausan al bajar o entrar. Animar el SVG cuesta pintura en cada fotograma (ver `docs/rendimiento-estudio.md`).
- Con `prefers-reduced-motion: reduce` todo cambia de estado al instante, pero el significado se conserva: la puerta sigue abierta mientras el selector está abierto, solo que sin recorrido.

## Sonido

- `sonido.js` sintetiza notas breves de «madera tibia» en la pentatónica de Re. Está apagado por defecto y nunca transporta información que no esté en pantalla.
- Recorrer opciones sube de altura según la posición. Un grupo que continúa a otro **continúa su escala**: los módulos de «Otros» siguen la escala de las portadas.
- Entrar sube y volver baja. Abrir un lugar suena como entrar a él. Un error suena grave, nunca como una alarma.
- Un sonido nuevo debe encajar en esa familia: el mismo timbre, la misma escala y la misma brevedad.

## La hoja de trabajo

- En una herramienta, la sala queda desenfocada detrás y manda la **hoja cuadriculada**. La nota «Para curiosos» es un papelito adhesivo sobre ella. Aquí rige la estructura común de `docs/interfaz.md`: entrada, acción, procedimiento plegable y un único resultado.
- **El arte de la hoja es la claridad:** la alineación de la notación, el espacio entre bloques y la jerarquía del resultado. No hay gestos ambientales, y cualquier movimiento explica un cambio de estado.
- **Las confirmaciones, avisos y errores nacen junto a su causa,** dentro de la hoja. Llevan un texto que se entiende sin color, `role="status"` o el anuncio que corresponda, y no mueven el foco. No hay notificaciones flotantes que crucen la pantalla. Si ya existe un aviso para esa situación, dale carácter en lugar de crear otro.
- El sonido de la hoja es el de un cálculo resuelto o el de algo que corregir; no hacen falta efectos nuevos para cada estado.
- **Una hoja se reconoce por su vocabulario,** no por su color: el campo común (`field-input`, que ya dan los formularios de `forms_feedback.py`), los ejemplos con su título, el formato numérico (`numeric_format.html`) y la notación real. La notación del motor (`x^2`, `3·x`, `√(5)`) se traduce al presentarla; lo archivado y el PDF conservan su texto.
- Las reglas de las tarjetas («escena antes que texto», escena apaisada) son de Inicio y del selector, no de la hoja.

## Proporción y ritmo

- **Un eje de lectura.** La bienvenida, los títulos y la primera columna de contenido comparten el borde izquierdo. Centrar un bloque aislado lo separa del relato.
- **Espacio negativo es habitación.** El contenido son hojas y tarjetas apoyadas sobre la sala. Si los bloques ocupan todo, la habitación desaparece y Estudio se vuelve Minimalista con colores.
- **Escena antes que texto.** En una tarjeta de área, el rincón va arriba y la notación (el chip) se monta sobre su borde, como una etiqueta pegada al lugar. Después vienen el título, la descripción y los temas.
- **Ritmo vertical:** bienvenida amplia, desplazamiento y acercamiento, luego las áreas. Cada nivel tiene su altura y no se aplasta para adelantar el siguiente.
- Las proporciones de los rincones son estables (escena apaisada) para que las tarjetas vecinas se lean como una fila de ventanas iguales.

## Extender la habitación

Para un área nueva (Cálculo, Estadística, Ecuaciones diferenciales, Análisis vectorial), parte de estas preguntas, no de una lista de dibujos:

1. ¿Qué objeto físico, de una habitación real, contiene la idea central del área?
2. ¿Qué operación de esa área puede verse en un gesto de menos de un segundo?
3. ¿Cómo se ve de noche? ¿De dónde viene su luz?
4. ¿Encaja con los rincones vecinos: mismo suelo, misma escala, misma paleta cálida?
5. ¿Qué muestra cuando el panel destacado del área lo reencuadra hacia cada tema?

Cuando un área se habilita con su primera herramienta, también merece su rincón. La sala «por estrenar» es un puente digno, no un destino: en un área ya disponible, «está llegando» deja de ser verdad. Revisa también las cajas de la puerta de «Otros», que rotulan las áreas que aún no han llegado. El ejemplo del panel destacado del área va en `components/muestra.html`.

Algunos ejemplos ayudan a pensar, pero no están decididos: una tetera que se enfría o un frasco de canicas; un tablero de Galton para estadística. Cálculo ya tiene una montaña rusa (el vagón se detiene donde la pendiente se anula), Ecuaciones diferenciales un reloj de pie cuyo péndulo oscila amortiguado y Análisis vectorial un molinete que gira con el rotacional. El telescopio de v0.21.0 se retiró porque nadie lo asociaba con Cálculo: un objeto vale si alguien que no conoce el área puede adivinar a qué alude. Mientras un área no tenga su rincón, la sala «por estrenar» basta.

Para una pantalla o interacción nueva, responde antes de diseñar: ¿dónde está esto en la habitación? ¿Desde dónde llega? ¿Hacia dónde mira la cámara? ¿Qué se ilumina? ¿Qué suena? Si la respuesta honesta es «en ningún sitio», puede ser una pieza de la hoja de trabajo, y entonces la sobriedad es la decisión correcta.
