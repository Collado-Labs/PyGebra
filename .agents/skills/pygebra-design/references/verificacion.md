# Verificar la experiencia completa

Contenido: [Preparar](#preparar) · [Recorrido](#recorrido) · [Movimiento](#movimiento) · [Pruebas](#pruebas) · [Escritorio](#escritorio) · [Entregar evidencia](#entregar-evidencia)

Una pantalla de PyGebra no está terminada porque se renderice ni porque pasen las pruebas. Está terminada cuando alguien la recorrió en todas sus combinaciones y puede explicar qué siente un estudiante al usarla.

Para una propuesta sin código, basta con decir cómo se verificaría y qué riesgos se vigilarían. La lista completa es para una implementación.

## Preparar

- Trabaja en un worktree propio y con **datos aislados**: `ALGEBRA_RESOLUCIONES` apunta a un SQLite temporal. En la app de escritorio, además, apunta `LOCALAPPDATA` a una carpeta temporal, porque de ahí salen las preferencias. Nunca uses la instalación personal del propietario.
- Servidor: `uv run --locked python manage.py runserver 127.0.0.1:<puerto>`.
- Para comparar, sirve también la versión anterior (otra rama u otra etiqueta en su propio worktree) en otro puerto y recorre ambas en paralelo.
- El estilo y el tema se pueden fijar antes de cargar la página con `localStorage` (`pygebra-estilo`: `estudio`, `minimalista`, `chocolab`, `belugacalc` o `heyalgb`; `pygebra-tema`: `light` o `dark`).

## Recorrido

Para cada cambio visual:

- [ ] Los cinco estilos y los dos temas.
- [ ] Anchos representativos: escritorio grande (≈1440), portátil (1366 y 1280 × 720), tableta (≈820) y teléfono (390), incluido el umbral donde cambia la composición.
- [ ] Inicio → área → herramienta → resultado, y de vuelta con Atrás y Adelante.
- [ ] Solo con teclado: Tab, Mayús+Tab, Escape, flechas y foco visible en cada paso.
- [ ] Sin JavaScript: la estructura y los enlaces básicos siguen ahí.
- [ ] Con `prefers-reduced-motion: reduce`: los estados cambian al instante y conservan su significado.
- [ ] Con colores forzados: las escenas se ocultan y el contenido se mantiene.
- [ ] Con el sonido activado (Opciones): cada acción suena como corresponde y nada suena de más.
- [ ] Sin errores en la consola.

## Movimiento

Una captura fija no muestra una transición. Para revisarla:

- **Ralentízala.** Por CDP, `Animation.setPlaybackRate` con 0,1 ralentiza las transiciones CSS y las View Transitions, y permite capturar fotogramas con `Page.captureScreenshot`. `tests/navegador.mjs` muestra cómo lanzar Chrome o Edge sin ventana y hablar CDP sin dependencias.
- **Grábala** de principio a fin y mírala a velocidad real. Una animación WebP corta cabe en un PR.
- Pregunta en cada fotograma: ¿de dónde sale? ¿Hacia dónde va? ¿Qué queda quieto? ¿Hay un instante feo (un salto, un parpadeo, un contenido que asoma antes de tiempo)?
- Abre y cierra varias veces seguidas, interrumpe a mitad de camino y cambia de tema con el panel abierto.

## Pruebas

- Las de contrato visual: `tests/test_microinteracciones.py`, `test_estudio.py`, `test_temas_homenaje.py`, `test_identidad_visual.py`, `test_navegacion.py` y `test_interfaz_progresiva.py`.
- Los runners DOM en navegador: `uv run --locked node tests/navegador.mjs <nombres>` (ver `docs/pruebas.md`, «Navegador en CI»). Si Edge está abierto y no expone el puerto de depuración, usa `NAVEGADOR=<ruta de chrome.exe>`.
- La suite completa antes de abrir el PR: `uv run --locked python -m unittest discover`.
- Si una prueba de contrato te estorba, entiende primero qué protege. Ajustar el diseño casi siempre es mejor que ajustar la prueba.

## Escritorio

La app de escritorio usa WebView2 y difiere del navegador en detalles reales: autocompletado, historial, foco de ventana y caché. Compílala (`scripts/build_windows.ps1 -Target App`) o lánzala con `uv run --locked python desktop.py`, siempre con datos aislados, y recorre al menos la zona que cambiaste.

## Entregar evidencia

- Una comparación lado a lado de la versión anterior y la nueva, en claro y en oscuro, con el mismo viewport y la misma escala.
- Una grabación de cada transición nueva.
- Capturas de los cinco estilos donde el cambio sea visible.
- En el texto del PR, primero qué cualidad cambió y después cómo. Separa con claridad lo que verificaste en la app de lo que solo dedujiste del código.
