# Caso de estudio: la navegación modular (PR #175)

Contenido: [El encargo](#el-encargo) · [Tres versiones](#tres-versiones) · [Qué se perdió y por qué](#qué-se-perdió-y-por-qué) · [Lo que hizo bien la primera implementación](#lo-que-hizo-bien-la-primera-implementación) · [Cómo se recuperó](#cómo-se-recuperó) · [Principios transferibles](#principios-transferibles)

Las capturas comparativas están en `docs/capturas/navegacion-modular/`, en particular `comparacion-tarjetas-estudio.webp` (las tres versiones, en claro y en oscuro) y `selector-otros.webp` (la apertura animada).

## El encargo

PyGebra pasaba de mostrar todas sus áreas en Inicio a organizarse por módulos: tres tarjetas (Álgebra lineal, Métodos numéricos y «Otros») y un selector que reúne el resto de las áreas y deja sitio a las que vendrán. El requisito era arquitectónico: un catálogo único, áreas que se habilitan solas y un selector accesible.

## Tres versiones

1. **v0.21.0:** cinco canales en fila, cada uno con su rincón (pizarra, ábaco, bisección, Venn, telescopio), bajo la bienvenida. La cámara se acercaba al bajar.
2. **Primera implementación modular** (Codex): arquitectura sólida y garantías completas. Visualmente, tres tarjetas centradas en una franja estrecha, «Otros» con una estantería ilustrada y, al abrirlo, un panel centrado sobre un velo gris.
3. **Refinamiento:** la misma arquitectura y los mismos textos. «Otros» se convierte en una puerta de la habitación; las tarjetas vuelven al eje de la bienvenida y cada módulo del selector recupera su rincón.

## Qué se perdió y por qué

| Cualidad | Qué pasó | Por qué era insuficiente |
|---|---|---|
| **Lugar** | «Otros» se abría como un modal genérico sobre gris. | Funcionaba, pero no ocurría en ningún sitio. En una interfaz que es una habitación, un modal sin origen ni luz parece de otra aplicación. |
| **Rincones** | Sistemas numéricos y Conjuntos se quedaron sin diorama dentro del selector. | Se perdió la asociación entre área y objeto, una forma de recordar y de enseñar. |
| **Coherencia de la escena** | La estantería de «Otros» repetía la estantería de la sala. | Un rincón que duplica la habitación deja de leerse como parte de ella. |
| **Eje y proporción** | Las tarjetas se centraron en una franja estrecha. | Separadas del eje de la bienvenida, parecían un bloque pegado encima y no la continuación del relato. |
| **Ritmo vertical** | Las bienvenidas de los homenajes se comprimieron para que el catálogo cupiera en la primera pantalla. | Optimizaba una métrica (todo visible) a costa del carácter. El desplazamiento forma parte del recorrido. |
| **Personalidad de los homenajes** | El selector se veía casi igual en HeyAlgb que en los demás estilos. | Un homenaje que en un punto vuelve al componente genérico rompe la ilusión de «otra calculadora». |

Ninguna de estas pérdidas rompía una prueba. Todas se veían en cuanto se abría la aplicación junto a la versión anterior.

## Lo que hizo bien la primera implementación

Se conservó todo esto sin cambios, y conviene imitarlo:

- **Un catálogo como única fuente.** Las áreas, su disponibilidad, la cabecera, el selector, el explorador, las migas, el buscador y la consola salen de `catalogo.py`. Un área se habilita con su primera herramienta.
- **Plataforma antes que JavaScript.** Un `<dialog>` nativo que se abre con `commandfor` incluso sin JavaScript.
- **Historial honesto.** `/#otros`, Atrás y Adelante abren y cierran el selector como si fuera una página.
- **Garantías auditadas** (NAV-01 a NAV-05): un modal real con foco gestionado, fragmentos sincronizados, movimiento reducido, un contrato para incorporar módulos y validación de rutas canónicas, todas con pruebas.
- **Contratos de movimiento** respetados (`test_microinteracciones.py`) y la documentación de cómo incorporar un módulo.

El refinamiento cambió plantillas de presentación, CSS, el sonido y la documentación. No tocó la lógica del selector.

## Cómo se recuperó

- **Encontrar la metáfora:** «Otros» lleva a otras habitaciones, así que es una puerta. De esa respuesta salieron todas las decisiones visuales:
  - el hover la entreabre y abrirla la abre del todo;
  - la cámara entra hacia ella con más desenfoque;
  - la luz cálida de la puerta tiñe el velo;
  - el panel nace desde la tarjeta;
  - suena como entrar a un área, y al cerrar, como volver.
- **Dar a cada módulo su rincón** dentro del selector y crear la sala «por estrenar» para las áreas futuras. El sistema escala sin dibujar nada nuevo.
- **Volver al eje** de la bienvenida con escenas apaisadas, y **devolver su altura** a las bienvenidas.
- **Traducir, no repintar,** el selector a cada homenaje: placas y pegatinas en HeyAlgb, corchetes en BelugaCalc.
- **Verificar en movimiento:** fotogramas a velocidad reducida, cinco estilos y dos temas, móvil, movimiento reducido, sonido y la aplicación de escritorio.

No se volvió a la fila de cinco canales de v0.21.0: el propietario había decidido tener tres tarjetas. Se recuperaron las **cualidades**, no la forma anterior.

## Principios transferibles

1. **Una garantía técnica no es una experiencia.** Pasar la auditoría y el CI es la condición de entrada, no el resultado.
2. **Pregunta qué es la cosa en el mundo de PyGebra antes de elegir el componente.** La metáfora decide el movimiento, la luz y el sonido de una sola vez y los vuelve coherentes entre sí.
3. **Compara siempre con lo que había.** Las pérdidas de carácter rara vez se ven en una captura aislada.
4. **Recupera cualidades, no píxeles.** Una evolución natural respeta las decisiones nuevas del propietario y recupera lo que hacía sentir PyGebra.
5. **Diseña para el área que aún no existe.** Un caso por defecto digno (la sala «por estrenar») vale más que una excepción por área.
6. **Conserva lo que el otro hizo bien y dilo.** La separación entre arquitectura y presentación de la primera versión permitió rehacer el arte sin riesgo.
