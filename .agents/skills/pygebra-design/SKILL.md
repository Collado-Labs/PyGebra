---
name: pygebra-design
description: "Aporta el criterio artístico y didáctico de PyGebra para diseñar, rediseñar o revisar su interfaz sin perder su identidad. Debe usarse antes de modificar plantillas, CSS, animaciones, sonido, dioramas, navegación o gráficas de PyGebra; al integrar un área o herramienta nueva (Cálculo, Estadística, Ecuaciones diferenciales, Análisis vectorial); al adaptar una interacción a Estudio, Minimalista, ChocoLab, BelugaCalc o HeyAlgb; o al revisar un PR visual que funciona pero quizá no se siente PyGebra (PyGebra UI, design review, visual polish)."
metadata:
  proyecto: PyGebra
  alcance: identidad visual, movimiento, sonido, visualización didáctica
---

# Diseñar PyGebra

PyGebra es una calculadora que enseña: **«Aprende resolviendo»**. Su interfaz tiene dos obligaciones que no compiten: que la matemática se entienda y que estudiar ahí se sienta como estar en un lugar propio. Esta skill no describe cómo se ve PyGebra hoy, sino **por qué se siente así**, para que puedas hacerlo evolucionar con criterio.

No es una lista de reglas. Donde el texto da un valor concreto, trátalo como ejemplo de un principio; si encuentras una solución mejor que respete el principio, úsala y explica por qué.

## Lo esencial en una página

**Fundamental (cambia solo con una decisión explícita del propietario):**

- La matemática es el contenido principal: un único resultado, procedimiento plegable, notación real (`x₁`, `−`, fracciones), entrada → acción → resultado.
- **Estudio es un lugar, no un tema de colores.** Hay una habitación con cámara, luz, objetos y rincones. La navegación es moverse por ese espacio: acercarse, entrar, volver.
- Cada área es un **rincón** con un objeto que alude a su matemática y un **gesto** que la enseña en miniatura: el vector se duplica, la cuenta del ábaco se lleva, el intervalo se parte por la mitad.
- Movimiento, luz y sonido comunican **dirección y causa**: entrar se acerca y sube, volver se aleja y baja. Nunca son decoración que bloquee.
- Los cinco estilos comparten estructura, catálogo y motor. Cada uno cambia la **atmósfera y el lenguaje**, no la arquitectura.
- Funciona sin red, sin JavaScript en lo básico, con movimiento reducido, con colores forzados y en la app de escritorio (WebView2).

**Evolutivo (mejóralo cuando tengas un motivo):** colores concretos, duraciones, curvas, radios, la composición de cada pantalla, el dibujo de cada diorama, la cantidad de columnas y la forma de cada selector.

**Contratos que no se negocian en una tarea de diseño:** las pruebas existentes, el teclado y el foco, el movimiento reducido, lo básico sin JavaScript, el contraste AA, la ausencia de dependencias y recursos remotos, y los textos que fijó el propietario. Todo lo demás de esta skill es criterio, no norma.

**El esfuerzo es proporcional.** Una confirmación pequeña se traduce con el material de cada estilo y poco más. Un lugar nuevo, como una puerta o un rincón, merece metáfora, luz, sonido y cámara. No toda interacción necesita un gesto.

## Cómo trabajar

Copia esta lista y avanza en orden:

```
- [ ] 1. Observar: abrir la app real y recorrer lo que vas a tocar
- [ ] 2. Encontrar la metáfora: ¿qué es esto dentro de la habitación?
- [ ] 3. Diseñar en cinco estilos y dos temas antes de escribir CSS
- [ ] 4. Implementar reutilizando piezas y contratos existentes
- [ ] 5. Verificar en movimiento, no solo en capturas fijas
- [ ] 6. Comparar contra lo que había y explicar la diferencia
```

### 1. Observar

Ejecuta la app y recorre la zona afectada **antes** de leer el CSS: Inicio → área → herramienta → resultado, ida y vuelta con Atrás, en claro y oscuro. Fíjate en lo que la pantalla *hace sentir*: si la cámara te lleva a algún sitio, de dónde viene la luz, qué suena, qué queda quieto. Si existe una versión anterior (otra rama, una etiqueta), recórrela también: muchas pérdidas solo se ven al comparar.

Busca también si lo que te piden ya existe a medias (un aviso, un componente o una ilustración). Mejorar lo que hay suele ser mejor que añadir algo nuevo.

Si la tarea no te permite ejecutar la app (una propuesta, un entorno sin navegador), dilo. Apóyate en el código y en `docs/capturas/`, y deja la verificación visual como pendiente explícito.

### 2. Encontrar la metáfora

Antes de elegir un componente, pregunta qué *es* esa cosa en la habitación de Estudio. «Un listado de módulos» no tiene lugar en la habitación. «Una puerta a otras salas» sí, y esa respuesta decide la animación, la luz, el sonido y el texto alternativo. Si un elemento no encuentra su lugar, quizá no debería ser tan visible.

Si la respuesta honesta es «en la hoja de trabajo», la sobriedad es la decisión correcta.

Lee [references/estudio.md](references/estudio.md) para la gramática espacial completa: cámara, luz, rincones, gestos, la hoja de trabajo, sonido y cómo extenderlos.

### 3. Diseñar en todos los estilos

Una interacción nueva se piensa en los cinco estilos, de día y de noche, con un esfuerzo proporcional a su tamaño. No es una piel por estilo: es la misma intención en cinco lenguajes. Lee [references/estilos.md](references/estilos.md).

### 4. Implementar

- Reutiliza antes de crear: el catálogo (`catalogo.py`), los layouts, los componentes de `templates/calculadora/components/`, los tokens y los gestos de `estudio.css`.
- El arte de Estudio vive en `estudio.css` y el de cada homenaje en `homenaje-*.css`. La estructura común no debe saber de estilos.
- Sin dependencias nuevas ni recursos remotos. CSS antes que JavaScript. SVG en línea antes que imágenes.
- Las pruebas de `tests/test_microinteracciones.py`, `test_estudio.py` y `test_temas_homenaje.py` fijan contratos de movimiento. Léelas antes de editar y no las debilites para que pase tu cambio.

### 5. Verificar en movimiento

Una captura fija no muestra una transición. Graba o ralentiza las animaciones, prueba el teclado, el movimiento reducido, el sonido y la app de escritorio. Lee [references/verificacion.md](references/verificacion.md).

### 6. Comparar y explicar

Presenta lado a lado la versión anterior y la tuya, en ambos temas. Si lo que haces es nuevo, compáralo con su vecino más cercano (la herramienta o la pantalla más parecida) para comprobar que pertenece a la misma familia. Explica qué cualidad se ganó o se recuperó, no solo qué propiedades cambiaron.

## Señales de que algo correcto quedó artísticamente peor

Si notas alguna de estas señales, detente y vuelve al paso 2:

- **Sustituye un lugar por un widget.** Un modal genérico sobre un velo gris, una cuadrícula de tarjetas o un menú desplegable donde antes había un rincón, una cámara o una puerta.
- **Pierde el eje.** El bloque se centra o se estrecha solo porque «cabe mejor», y se separa de la línea de lectura de la bienvenida y el contenido.
- **Comprime para que todo quepa en la primera pantalla.** PyGebra respira con el desplazamiento vertical. La cámara se acerca *porque* bajas.
- **Duplica un objeto que ya está en la habitación,** por ejemplo otra estantería dentro de un diorama.
- **Usa el mismo movimiento para causas distintas,** o el movimiento no tiene origen: el panel aparece en el centro y no desde lo que lo abrió.
- **Llega a un estilo homenaje como un parche de Estudio,** o como el componente sin estilo.
- **Decora la matemática:** la animación o el dibujo no enseñan nada sobre el concepto.
- **La hoja nueva no se parece a su vecina.** Campos nativos, notación del motor o una gráfica sin la marca delatan un área construida aparte. Abre la herramienta madura más cercana al *empezar*, no solo al comparar al final.
- **Pasa las pruebas, pero nadie lo abrió en la app.**

Si revisas un PR visual o rediseñas la navegación, lee [references/caso-pr175.md](references/caso-pr175.md): una navegación modular que pasó auditoría y CI, perdió estas cualidades y luego las recuperó.

## Visualizaciones didácticas

Una gráfica o un diagrama en PyGebra es un instrumento para razonar. Debe mostrar la idea que el procedimiento explica con palabras, usar los datos ya calculados y dejar que el estudiante actúe sobre ella. Lee [references/visualizaciones.md](references/visualizaciones.md) antes de diseñar una gráfica, un diagrama o una herramienta de las áreas nuevas.

## Interpretar al propietario

Erving describe intenciones más que especificaciones. «Que vuelva a sentirse como PyGebra» pesa más que cualquier medida que acompañe la petición.

- **Restricciones literales:** los textos, las decisiones de producto que fijó (por ejemplo, cuántas áreas hay en Inicio y en qué orden), la arquitectura, las garantías, las pruebas existentes y lo que pide expresamente no tocar.
- **Invitaciones:** composición, metáfora, movimiento y luz. Ahí se espera tu criterio, no una copia de la versión anterior.
- Si una instrucción literal contradice la identidad, no la ignores: hazla funcionar o explica el conflicto con una comparación visual.
- La meta nunca es hacer PyGebra más llamativo. La meta es que se entienda mejor y que se sienta suyo.

## Mapa del repositorio

Las rutas son relativas a la raíz del repositorio. `components/` y `static/` abrevian `frontend/web/calculadora/templates/calculadora/components/` y `frontend/web/calculadora/static/`.

| Tema | Dónde |
|---|---|
| Decisiones de interfaz, Estudio, movimiento y sonido | `docs/interfaz.md` (secciones «Estudio» y «Movimiento funcional») |
| Personalidad de los homenajes | `docs/temas-homenaje.md` |
| Marca y acento | `docs/identidad-visual.md` |
| Coste de la habitación y de las transiciones | `docs/rendimiento-estudio.md` |
| Incorporar un área o una herramienta | `docs/desarrollo.md` («Incorporar un módulo», «Añadir una herramienta») |
| Zona de estudio de raíces: gráfica, reproductor y tabla | `docs/newton-raphson.md` («Zona de estudio compartida»), `docs/biseccion.md` |
| Venn editable | `docs/conjuntos.md` |
| Habitación, rincones, portadas y selector de «Otros» | `frontend/web/calculadora/templates/calculadora/components/` (`escena.html`, `diorama.html`, `canal.html`, `selector_modulos.html`, `modulo_fila.html`, `homenaje_portada.html`) |
| Estilos | `frontend/web/calculadora/static/calculadora/styles/` (`tokens.css`, `estudio.css`, `homenajes.css`, `homenaje-*.css`) |
| Ejemplo del panel destacado de cada área | `components/muestra.html` |
| Comportamiento | `static/calculadora/` (`explorador.js`, `sonido.js` con `window.Sonido?.tocar(nombre)`, `opciones.js`, `selector_modulos.js`) y `components/tema_inicial.html` |
