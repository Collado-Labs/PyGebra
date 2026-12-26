/* Cuaderno de resoluciones con los scripts y formularios de producción, en iframes. */
(async () => {
    const igual = (a, b, mensaje = "") => {
        if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${mensaje} ${JSON.stringify(a)} != ${JSON.stringify(b)}`);
    };
    const cierto = (valor, mensaje) => { if (!valor) throw new Error(mensaje); };
    const q = (w, selector) => w.document.querySelector(selector);
    const todos = (w, selector) => [...w.document.querySelectorAll(selector)];
    const texto = (w, selector) => q(w, selector)?.textContent.replace(/\s+/g, " ").trim() ?? "";
    const valor = (w, selector, v) => {
        const input = q(w, selector);
        input.value = String(v);
        input.dispatchEvent(new w.Event("input", {bubbles: true}));
    };
    const marcar = (w, selector, estado = true) => {
        const casilla = q(w, selector);
        if (casilla.checked !== estado) casilla.click();
    };
    // Espera la página siguiente del iframe tras una acción (clic, envío, enlace) o, en el cuaderno,
    // la actualización sin recarga que hace resoluciones.js (evento «cuaderno:actualizado»).
    const navegar = (frame, accion) => new Promise((resolve, reject) => {
        const limite = setTimeout(() => reject(new Error("La página no respondió")), 15000);
        const listo = () => { clearTimeout(limite); frame.onload = null; resolve(frame.contentWindow); };
        frame.onload = listo;
        frame.contentWindow.document.getElementById("contenido")?.addEventListener("cuaderno:actualizado", listo, {once: true});
        accion(frame.contentWindow);
    });
    const anuncio = w => texto(w, ".cuaderno-anuncio") || texto(w, ".cuaderno-hecho");
    const esperar = ms => new Promise(resolve => setTimeout(resolve, ms));
    const numeros = w => todos(w, ".ejercicio .ejercicio-numero").map(n => n.textContent.trim());
    const abrir = (frame, url) => navegar(frame, w => { w.location.href = url; });
    const calcularInversa = async (frame, filas) => {
        let w = await abrir(frame, "/matrices/inversa/");
        filas.forEach((fila, i) => fila.forEach((v, j) => valor(w, `[name="celda_A_${i}_${j}"]`, v)));
        return navegar(frame, w => q(w, "[data-calculo]").click());
    };
    const reiniciar = () => fetch("/__pruebas/reiniciar", {cache: "no-store"});
    const vigente = async () => (await fetch("/__pruebas/vigente")).json();
    // Preparar datos sin pasar por la interfaz: el mismo POST que harían los formularios.
    const enviar = async (ruta, datos) => {
        const token = document.cookie.match(/csrftoken=([^;]+)/)?.[1] ?? "";
        const cuerpo = new URLSearchParams(ruta.startsWith("/resoluciones/") ? {apertura: (await vigente()).apertura} : {});
        for (const [clave, v] of Object.entries(datos)) [].concat(v).forEach(x => cuerpo.append(clave, String(x)));
        return fetch(ruta, {method: "POST", body: cuerpo, headers: {"X-CSRFToken": token}, credentials: "same-origin"});
    };
    // Los formularios envían identidades («número:…»); las direcciones y los id de la página llevan solo el número.
    const numero = identidad => parseInt(identidad);
    const proyectos = async () => (await vigente()).proyectos;
    const proyectoDe = async id => (await proyectos()).find(p => numero(p) === id);
    const proyectoDePrueba = async (hasta = 12) => {
        await fetch("/resoluciones/");  // cookie CSRF
        await enviar("/resoluciones/", {accion: "crear_proyecto", nombre: "Práctica de matrices", objetivo: 64});
        const [proyecto] = await proyectos();
        await enviar("/resoluciones/", {accion: "crear_ejercicios", proyecto, numeros: `1-${hasta}`});
        return numero(proyecto);
    };

    const casos = [
        ["Calcular anota la resolución y el aviso queda bajo el encabezado del resultado", {}, async (w, frame) => {
            w = await calcularInversa(frame, [[2, 1], [5, 3]]);
            const aviso = q(w, "#resolucion-aviso");
            igual(aviso.dataset.estado, "guardada");
            igual(aviso.previousElementSibling, q(w, "[data-resultado] .results-heading"), "posición del aviso:");
            cierto(texto(w, "#resolucion-aviso").startsWith("Guardada en tu cuaderno."), texto(w, "#resolucion-aviso"));
            cierto(!texto(w, "#resolucion-aviso").includes("Desde tu cuaderno"), "recién guardada no es una consulta");
            w = await navegar(frame, w => q(w, "[data-calculo]").click());
            igual(q(w, "#resolucion-aviso").dataset.estado, "existente", "recalcular lo mismo:");
        }],
        ["Añadir a un ejercicio desde la herramienta vuelve a la resolución y dice dónde quedó", {}, async (w, frame) => {
            w = await calcularInversa(frame, [[1, 2], [3, 4]]);
            q(w, ".resolucion-agrupar > summary").click();
            cierto(q(w, ".resolucion-agrupar .destino-nuevo").getClientRects().length, "sin ejercicios, se ofrece crear uno y sus campos se ven");
            valor(w, '.resolucion-agrupar [name="nombre_ejercicio"]', "Tarea 3");
            w = await navegar(frame, w => q(w, ".resolucion-agrupar-form button").click());
            igual(new URL(w.location.href).searchParams.has("resolucion"), true);
            igual(q(w, "#resolucion-aviso").dataset.estado, "anadida");
            cierto(texto(w, "#resolucion-aviso").startsWith("Añadida a Tarea 3"), texto(w, "#resolucion-aviso"));
            igual(texto(w, ".resolucion-agrupar > summary"), "Añadir a un ejercicio", "otra referencia, no mover:");
        }],
        ["Reabrir desde el cuaderno muestra datos y resultado; editar lo marca desactualizado", {}, async (w, frame) => {
            w = await calcularInversa(frame, [[4, 7], [2, 6]]);
            w = await abrir(frame, "/resoluciones/");
            w = await navegar(frame, w => q(w, ".hoja-nombre a").click());
            igual(q(w, '[name="celda_A_0_1"]').value, "7");
            igual(q(w, "#resultado").dataset.resultado, "vigente");
            cierto(texto(w, "#resultado").includes("A es invertible"), "resultado restaurado");
            valor(w, '[name="celda_A_0_1"]', "8");
            igual(q(w, "#resultado").dataset.resultado, "desactualizado");
        }],
        ["Selección: recuento, marcar un día completo y acciones que piden algo marcado", {}, async (w, frame) => {
            await calcularInversa(frame, [[1, 1], [0, 1]]);
            await calcularInversa(frame, [[3, 1], [2, 1]]);
            w = await abrir(frame, "/resoluciones/");
            const barra = q(w, "[data-seleccion]");
            igual(barra.hasAttribute("data-activa"), false);
            w.document.querySelector('[data-requiere-seleccion][value="anadir"]').click();
            cierto(texto(w, "[data-seleccion-cuenta]").includes("Primero marca"), "aviso sin selección");
            const dia = q(w, ".hoja-dia [data-marcar-grupo]");
            igual(dia.hidden, false);
            dia.click();
            igual(texto(w, "[data-seleccion-cuenta]"), "2 marcadas:");
            igual(barra.hasAttribute("data-activa"), true);
            igual(getComputedStyle(barra).position, "sticky");
            todos(w, '.hoja-dia input[name="ids"]')[0].click();
            igual(dia.indeterminate, true);
            dia.click();
            w = await navegar(frame, w => q(w, '[data-requiere-seleccion][value="anadir"]').click());
            cierto(anuncio(w).startsWith("Añadiste 2 resoluciones a «Ejercicio 1»"), anuncio(w));
            igual(todos(w, "ol.hoja-pasos > .hoja-entrada").length, 2);
            cierto(w.getComputedStyle(q(w, "ol.hoja-pasos .hoja-nombre"), "::before").content.includes("counter(paso"), "pasos numerados");
        }],
        ["Renombrar con Enter solo envía su propio formulario", {}, async (w, frame) => {
            await calcularInversa(frame, [[5, 2], [2, 1]]);
            w = await abrir(frame, "/resoluciones/");
            q(w, ".hoja-entrada .hoja-editar > summary").click();
            const campo = q(w, '.hoja-entrada [name="nombre"]');
            valor(w, '.hoja-entrada [name="nombre"]', "Inversa de la tarea");
            w = await navegar(frame, () => campo.form.requestSubmit());
            igual(anuncio(w), "Cambiaste el nombre de la resolución.");
            igual(texto(w, ".hoja-nombre"), "Inversa de la tarea");
        }],
        ["Eliminar pide confirmación y Cancelar no borra nada", {}, async (w, frame) => {
            await calcularInversa(frame, [[6, 1], [5, 1]]);
            w = await abrir(frame, "/resoluciones/");
            marcar(w, '.hoja-entrada input[name="ids"]');
            w = await navegar(frame, w => q(w, '[data-requiere-seleccion][value="eliminar"]').click());
            const dialogo = q(w, "dialog.cuaderno-dialogo");
            cierto(dialogo?.open, "la confirmación se abre en un diálogo, sin perder el sitio");
            cierto(texto(w, ".confirmation").includes("¿Eliminar esta resolución del cuaderno?"), texto(w, ".confirmation"));
            q(w, ".confirmation [data-cancelar]").click();
            cierto(!q(w, "dialog.cuaderno-dialogo")?.open, "Cancelar cierra el diálogo");
            igual(todos(w, ".hoja-entrada").length, 1);
            marcar(w, '.hoja-entrada input[name="ids"]');
            w = await navegar(frame, w => q(w, '[data-requiere-seleccion][value="eliminar"]').click());
            w = await navegar(frame, w => q(w, '.confirmation [value="eliminar_confirmado"]').click());
            igual(anuncio(w), "Eliminaste 1 resolución del cuaderno.");
            cierto(q(w, ".cuaderno-blanco"), "vuelve el cuaderno en blanco");
        }],
        ["Sin JavaScript: la barra se ve siempre y reunir funciona con el formulario", {sinJS: true}, async (w, frame) => {
            await reiniciar();
            w = await abrir(frame, "/resoluciones/");
            cierto(q(w, ".cuaderno-blanco"), "en blanco al empezar");
            w = await abrir(frame, "/romanos/conversion/");
            valor(w, '[name="numero"]', "1963");
            w = await navegar(frame, w => q(w, 'form[action$="#resultado"] [type="submit"]:not([formnovalidate])').click());
            igual(q(w, "#resolucion-aviso").dataset.estado, "guardada");
            w = await abrir(frame, "/resoluciones/");
            igual(getComputedStyle(q(w, "[data-seleccion]")).display, "flex");
            igual(q(w, "[data-marcar-grupo]").hidden, true);
            marcar(w, '.hoja-entrada input[name="ids"]');
            w = await navegar(frame, w => q(w, '[data-requiere-seleccion][value="anadir"]').click());
            cierto(texto(w, ".cuaderno-hecho").startsWith("Añadiste 1 resolución"), texto(w, ".cuaderno-hecho"));
        }],
    ];

    // Dos ventanas: SQLite reutiliza el número de la última ficha borrada; la página vieja no debe alcanzar a la nueva.
    const leer = async ruta => new DOMParser().parseFromString(await (await fetch(ruta)).text(), "text/html");
    const vigentes = async (ruta = "/resoluciones/") => [...new Set([...(await leer(ruta)).querySelectorAll('.hoja [name="ids"], form [name="ids"]')]
        .map(i => i.value))].sort((a, b) => parseInt(b) - parseInt(a));
    const anotar = numero => enviar("/romanos/conversion/", {direccion: "decimal_a_romano", numero});
    for (const sinJS of [false, true]) {
        casos.push([`Página vieja${sinJS ? " sin JavaScript" : ""}: borrar, añadir y renombrar no alcanzan a la ficha que heredó el número`, {sinJS}, async (w, frame) => {
            // La otra ventana: elimina la última ficha y anota otra.
            const reemplazar = async numero => {
                const [vieja] = await vigentes();
                await enviar("/resoluciones/", {accion: "eliminar_confirmado", ids: vieja});
                await anotar(numero);
                igual(parseInt((await vigentes())[0]), parseInt(vieja), "número reutilizado:");
            };
            const intactas = (w, verbo, ...romanos) => {
                cierto(anuncio(w).startsWith(`No se ${verbo} nada`), `aviso: ${anuncio(w)}`);
                igual(todos(w, ".hoja-entrada .hoja-respuesta").map(r => romanos.find(x => r.textContent.includes(x))).sort(), romanos.sort(), "fichas:");
                igual(todos(w, ".ejercicio, ol.hoja-pasos").length, 0, "ejercicios creados:");
                igual(todos(w, '.hoja-entrada input[name="ids"]:checked').length, 0, "la ficha nueva no hereda la marca de selección:");
            };
            const ultima = w => todos(w, '.hoja-entrada input[name="ids"]').sort((a, b) => parseInt(b.value) - parseInt(a.value))[0];
            const elegir = (w, accion) => { ultima(w).click(); return navegar(frame, w => q(w, `[data-requiere-seleccion][value="${accion}"]`).click()); };
            await fetch("/resoluciones/");  // cookie CSRF
            await anotar(7);
            await anotar(14);
            w = await abrir(frame, "/resoluciones/");
            w = await elegir(w, "eliminar");
            await reemplazar(2026);
            w = await navegar(frame, w => q(w, '.confirmation [value="eliminar_confirmado"]').click());
            intactas(w, "eliminó", "VII", "MMXXVI");
            await reemplazar(19);
            w = await elegir(w, "anadir");
            intactas(w, "añadió", "VII", "XIX");
            await reemplazar(30);
            const nombre = ultima(w).closest(".hoja-entrada").querySelector('[name="nombre"]');
            nombre.value = "Nombre viejo";
            w = await navegar(frame, () => q(w, `button[form="${nombre.form.id}"]`).click());
            intactas(w, "cambió", "VII", "XXX");
            cierto(!q(w, "#contenido").textContent.includes("Nombre viejo"), "renombró la ficha nueva");
            // La página ya está al día: la misma acción legítima funciona.
            w = await elegir(w, "eliminar");
            w = await navegar(frame, w => q(w, '.confirmation [value="eliminar_confirmado"]').click());
            igual(anuncio(w), "Eliminaste 1 resolución del cuaderno.");
        }]);
    }

    // Lo mismo dentro de un proyecto: 7 y 14 en el Ej. 1; la otra ventana cambia 14 por 2026, que va al Ej. 2 con su
    // número de ficha y de referencia, o lleva la propia 14 al Ej. 2.
    const enProyecto = async frame => {
        await reiniciar();
        const id = await proyectoDePrueba(2);
        const url = `/resoluciones/proyectos/${id}/`;
        const [uno, dos] = (await (await fetch(`${url}seleccion/?numeros=1-2`)).json()).ids;
        await anotar(7);
        await anotar(14);
        await enviar(url, {accion: "anadir", ids: (await vigentes()).reverse(), ejercicio: uno});
        const w = await abrir(frame, url);
        q(w, `#ejercicio-${numero(uno)} details.ejercicio-detalle`).open = true;
        return {
            w, dos, fila: romano => todos(w, ".hoja-entrada").find(f => f.querySelector(".hoja-respuesta").textContent.trim().endsWith(romano)),
            sustituir: async () => {
                await enviar(url, {accion: "eliminar_confirmado", ids: (await vigentes(url))[0]});
                await anotar(2026);
                await enviar(url, {accion: "anadir", ids: (await vigentes())[0], ejercicio: dos});
            },
            trasladar: async () => {
                const menu = [...(await leer(url)).querySelectorAll('form[id^="ubicar-"]')].at(-1);
                await enviar(url, {accion: "mover_referencia", ids: menu.elements.ids.value, ref: menu.elements.ref.value, ejercicio: dos});
            },
            anteponer: async valor => {
                await anotar(valor);
                await enviar(url, {accion: "anadir", ids: (await vigentes())[0], ejercicio: uno});
                const lugares = [...(await leer(url)).querySelectorAll(".hoja-entrada")].map(f => f.dataset.id);
                await enviar(url, {accion: "colocar", tabla: "referencias", id: lugares.at(-1), antes: lugares[0]});
            },
            // Cada ejercicio con sus resoluciones en orden: «VII XIV» · «».
            lugares: async () => [...(await leer(url)).querySelectorAll(".ejercicio")].map(e => [...e.querySelectorAll(".hoja-entrada")].map(f =>
                f.querySelector(".hoja-respuesta").textContent.trim().split(" ").at(-1) + (f.hasAttribute("data-excluida") ? " fuera" : "")).join(" ")),
        };
    };
    const tecla = (fila, key) => {
        const asa = fila.querySelector("[data-asa]");
        asa.focus();
        asa.dispatchEvent(new asa.ownerDocument.defaultView.KeyboardEvent("keydown", {key, bubbles: true, cancelable: true}));
    };
    const arrastrarSobre = (fila, otra) => {
        fila.scrollIntoView({block: "center"});
        const asa = fila.querySelector("[data-asa]"), caja = asa.getBoundingClientRect(), hasta = otra.getBoundingClientRect().top + 3;
        const puntero = (tipo, y) => asa.dispatchEvent(new asa.ownerDocument.defaultView.PointerEvent(tipo,
            {bubbles: true, button: 0, pointerId: 7, isPrimary: true, clientX: caja.left + 4, clientY: y}));
        puntero("pointerdown", caja.top + 4);
        puntero("pointermove", hasta + 12);
        puntero("pointermove", hasta);
        puntero("pointerup", hasta);
    };
    const opcion = (fila, rotulo) => [...fila.querySelectorAll("button")].find(b => b.textContent.trim().startsWith(rotulo)).click();
    const CONJS = {
        "↑ en 14": p => tecla(p.fila("XIV"), "ArrowUp"), "↓ en 7": p => tecla(p.fila("VII"), "ArrowDown"),
        "Arrastrar 14": p => arrastrarSobre(p.fila("XIV"), p.fila("VII")),
    };
    const SINJS = {"Subir 14": p => opcion(p.fila("XIV"), "Subir"), "Bajar 7": p => opcion(p.fila("VII"), "Bajar")};
    const AMBOS = {
        "Excluir 14": p => p.fila("XIV").querySelector(".incluir").click(),
        "Desvincular 14": p => opcion(p.fila("XIV"), "Desvincular"), "Mover 14": p => opcion(p.fila("XIV"), "Mover a otro"),
    };
    for (const sinJS of [false, true]) {
        const modo = sinJS ? " sin JavaScript" : "";
        casos.push([`Página vieja de un proyecto${modo}: ordenar, excluir, mover y quitar no alcanzan otro lugar`, {sinJS}, async (w, frame) => {
            await fetch("/resoluciones/");  // cookie CSRF
            const acciones = {...(sinJS ? SINJS : CONJS), ...AMBOS};
            // Con la 14 trasladada basta una orden y quitarla: test_resoluciones_identidad cruza todas las acciones.
            for (const [cambio, esperado, nombres] of [["sustituir", ["VII", "MMXXVI"], Object.keys(acciones)],
                ["trasladar", ["VII", "XIV"], [sinJS ? "Bajar 7" : "↓ en 7", "Desvincular 14"]]]) {
                for (const nombre of nombres) {
                    const accion = acciones[nombre], p = await enProyecto(frame);
                    await p[cambio]();
                    igual(await p.lugares(), esperado, "la otra ventana:");
                    let antes = "";
                    w = await navegar(frame, () => { accion(p); antes = sinJS ? "" : texto(p.w, ".cuaderno-anuncio"); });
                    igual(await p.lugares(), esperado, `${nombre} tras ${cambio}:`);
                    igual(antes, "", `${nombre}: no anuncia un éxito antes de saberlo:`);
                    cierto(/^No (cambió|se (movió|quitó)) nada: la página estaba desactualizada/.test(anuncio(w)), `${nombre} tras ${cambio}: ${anuncio(w)}`);
                    cierto(!q(w, "[data-confirmacion]"), `${nombre}: abre un diálogo sobre otro lugar`);
                    const enfocada = w.document.activeElement?.closest?.(".hoja-entrada");
                    cierto(!enfocada || nombre === "↓ en 7" && enfocada.querySelector(".hoja-respuesta").textContent.trim().endsWith(" VII"),
                        `${nombre}: el foco pasa a otra resolución`);
                }
            }
        }]);
        casos.push([`Proyecto${modo}: ordenar, excluir, mover y quitar una resolución vigente`, {sinJS}, async (w, frame) => {
            await fetch("/resoluciones/");
            for (const [nombre, accion] of Object.entries(sinJS ? SINJS : CONJS)) {
                const p = await enProyecto(frame);
                w = await navegar(frame, () => accion(p));
                igual(await p.lugares(), ["XIV VII", ""], `${nombre}:`);
                if (!sinJS && nombre !== "Arrastrar 14") {
                    igual(anuncio(w), `Movido a la posición ${nombre.startsWith("↑") ? "1" : "2"} de 2.`);
                    igual(w.document.activeElement.closest(".hoja-entrada")?.id, p.fila(nombre.startsWith("↑") ? "XIV" : "VII").id, "el foco sigue al asa:");
                }
            }
            const p = await enProyecto(frame);
            w = await navegar(frame, () => AMBOS["Excluir 14"](p));
            igual(await p.lugares(), ["VII XIV fuera", ""]);
            const fila = () => todos(w, ".hoja-entrada").find(f => f.querySelector(".hoja-respuesta").textContent.trim().endsWith("XIV"));
            w = await navegar(frame, () => opcion(fila(), "Mover a otro"));
            const forma = q(w, "[data-confirmacion]");
            forma.elements.ejercicio.value = p.dos;
            w = await navegar(frame, () => forma.querySelector('[value="mover_referencia"]').click());
            igual(await p.lugares(), ["VII", "XIV fuera"], "mover por el menú conserva la inclusión:");
            w = await navegar(frame, () => opcion(fila(), "Desvincular"));
            igual(await p.lugares(), ["VII", ""]);
        }]);
    }

    // Ejercicios, secciones y proyectos: otra ventana borra uno y crea otro, que hereda su número.
    const CADUCADA = "No cambió nada: la página estaba desactualizada y algo de lo que elegiste se eliminó, se sustituyó o cambió de lugar. "
        + "Revisa la lista y vuelve a elegir.";
    const sustituirEjercicio = async (url, viejo, proyecto) => {
        await enviar(url, {accion: "eliminar_ejercicios_confirmado", sel: viejo});
        await enviar(url, {accion: "crear_ejercicio", proyecto, numero: "2", nombre: "Sustituta"});
    };
    const nombres = async url => [...(await leer(url)).querySelectorAll(".ejercicio")].map(e => e.querySelector(".ejercicio-numero").textContent.trim()
        + (e.textContent.includes("Sustituta") ? " Sustituta" : "") + (e.hasAttribute("data-excluida") ? " fuera" : ""));
    for (const sinJS of [false, true]) {
        const modo = sinJS ? " sin JavaScript" : "";
        casos.push([`Página vieja de un proyecto${modo}: nada de lo que ofrece alcanza al ejercicio que heredó el número`, {sinJS}, async (w, frame) => {
            await fetch("/resoluciones/");  // cookie CSRF
            const de = (p, forma) => q(w, `button[form="${p.id}-${forma}"]`);
            const acciones = {
                "Eliminar": p => de(p, "eliminar").click(), "Quitar del proyecto": p => de(p, "lote").click(),
                "Editar": p => { q(w, `[form="${p.id}-editar"][name="nombre"]`).value = "De la vieja"; de(p, "editar").click(); },
                "Excluir": p => p.querySelector(".incluir").click(), "Trabajar en él": p => p.querySelector(".hoja-activar").click(),
                ...(sinJS ? {"Subir": p => opcion(p, "Subir")} : {"↑": p => tecla(p, "ArrowUp"), "Arrastrar": p => arrastrarSobre(p, todos(w, ".ejercicio")[0])}),
            };
            for (const [nombre, accion] of Object.entries(acciones)) {
                await reiniciar();
                const id = await proyectoDePrueba(2), url = `/resoluciones/proyectos/${id}/`;
                const [dos] = (await (await fetch(`${url}seleccion/?numeros=2`)).json()).ids;
                w = await abrir(frame, url);
                const fila = q(w, `#ejercicio-${numero(dos)}`), destino = texto(w, ".proyecto-activo-resumen");
                await sustituirEjercicio(url, dos, await proyectoDe(id));
                igual(await nombres(url), ["1", "2 Sustituta"], "la otra ventana:");
                w = await navegar(frame, () => accion(fila));
                igual(await nombres(url), ["1", "2 Sustituta"], `${nombre}:`);
                igual(anuncio(w), CADUCADA, `${nombre}:`);
                cierto(!q(w, "[data-confirmacion]"), `${nombre}: pregunta por otro ejercicio`);
                igual(texto(w, ".proyecto-activo-resumen"), destino, `${nombre}: no cambia el destino:`);
            }
        }]);
        casos.push([`Página vieja de un proyecto${modo}: el ejercicio que otra ventana llevó a otra lista no se ordena ni se elimina`, {sinJS}, async (w, frame) => {
            await fetch("/resoluciones/");  // cookie CSRF
            const guardar = (p, campo, dato) => { q(w, `[form="${p.id}-editar"][name="${campo}"]`).value = dato; q(w, `button[form="${p.id}-editar"]`).click(); };
            const ordenar = {"Editar la posición": p => guardar(p, "posicion", 1),
                ...(sinJS ? {"Subir": p => opcion(p, "Subir")} : {"↑": p => tecla(p, "ArrowUp"), "Arrastrar": p => arrastrarSobre(p, todos(w, ".ejercicio")[0])})};
            const deLaPagina = {"Trabajar en él": p => p.querySelector(".hoja-activar").click(), "Eliminar": p => q(w, `button[form="${p.id}-eliminar"]`).click()};
            for (const adonde of ["otra sección", "otro proyecto"]) {
                for (const [nombre, accion] of Object.entries({...ordenar, ...(adonde === "otro proyecto" ? deLaPagina : {}), "Renombrar": p => guardar(p, "nombre", "Renombrado")})) {
                    await reiniciar();
                    const otro = await proyectoDePrueba(2), id = await proyectoDePrueba(2), url = `/resoluciones/proyectos/${id}/`;
                    const [dos] = (await (await fetch(`${url}seleccion/?numeros=2`)).json()).ids;
                    await enviar(url, {accion: "crear_seccion", proyecto: await proyectoDe(id), nombre: "Guía"});
                    w = await abrir(frame, url);
                    const fila = q(w, `#ejercicio-${numero(dos)}`), destino = texto(w, ".proyecto-activo-resumen");
                    const guia = q(w, ".proyecto-grupo[data-id]").dataset.id, contexto = `${nombre} · a ${adonde}:`;
                    const lugar = adonde === "otra sección" ? `p:${await proyectoDe(id)}:s:${guia}` : `p:${await proyectoDe(otro)}:s:`;
                    await enviar(url, {accion: "lote", proyecto: await proyectoDe(id), sel: dos, operacion: "mover", destino_mover: lugar, confirmado: 1});
                    const orden = async () => [await nombres(`/resoluciones/proyectos/${otro}/`), await nombres(url)];
                    const antes = await orden();
                    igual(antes, adonde === "otra sección" ? [["1", "2"], ["1", "2"]] : [["1", "2", "2"], ["1"]], `${contexto} la otra ventana:`);
                    w = await navegar(frame, () => accion(fila));
                    igual(await orden(), antes, contexto);
                    igual(anuncio(w), nombre === "Renombrar" ? "Guardaste los cambios del ejercicio." : CADUCADA, contexto);
                    cierto(!q(w, "[data-confirmacion]"), `${contexto} pregunta por él`);
                    igual(texto(w, ".proyecto-activo-resumen"), destino, `${contexto} no cambia el destino:`);
                }
            }
        }]);
        casos.push([`Confirmación vieja${modo}: «Eliminar» no alcanza al proyecto que heredó el número y la vigente elimina el suyo`, {sinJS}, async (w, frame) => {
            for (const caducada of [true, false]) {
                await reiniciar();
                const id = await proyectoDePrueba(1);
                w = await abrir(frame, "/resoluciones/");
                w = await navegar(frame, w => q(w, `[form="tarjeta-${id}"][value^="eliminar_proyecto"]`).click());
                cierto(texto(w, "#eliminar-proyecto-titulo").includes("«Práctica de matrices»"), "el diálogo dice cuál");
                if (caducada) {
                    await enviar("/resoluciones/", {accion: "eliminar_proyecto_confirmado", proyecto: await proyectoDe(id)});
                    await enviar("/resoluciones/", {accion: "crear_proyecto", nombre: "Sustituto"});
                    igual((await proyectos()).map(numero), [id], "hereda el número:");
                }
                w = await navegar(frame, w => q(w, '.confirmation [value="eliminar_proyecto_confirmado"]').click());
                igual((await proyectos()).length, caducada ? 1 : 0);
                cierto(caducada ? anuncio(w) === CADUCADA : anuncio(w).startsWith("Eliminaste el proyecto"), anuncio(w));
                if (caducada) cierto(texto(w, ".proyecto-tarjeta").includes("Sustituto"), "la sustituta sigue");
            }
        }]);
        casos.push([`Página de antes de reiniciar la aplicación${modo}: no cambia nada, lo dice y la siguiente vez funciona`, {sinJS}, async (w, frame) => {
            const id = await proyectoDePrueba(2), url = `/resoluciones/proyectos/${id}/`;
            const [, dos] = (await (await fetch(`${url}seleccion/?numeros=1-2`)).json()).ids;
            const excluir = () => q(w, `#ejercicio-${numero(dos)} .incluir`).click();
            w = await abrir(frame, url);
            await fetch("/__pruebas/reabrir");
            w = await navegar(frame, excluir);
            igual(await nombres(url), ["1", "2"], "no cambia nada:");
            cierto(anuncio(w).startsWith("No cambió nada: el cuaderno se volvió a abrir"), anuncio(w));
            w = await navegar(frame, excluir);
            igual(await nombres(url), ["1", "2 fuera"], "la página ya es la actual:");
        }]);
        casos.push([`Página vieja de una herramienta${modo}: «Añadir a Ej. 2» no llega al ejercicio que heredó el número`, {sinJS}, async (w, frame) => {
            const id = await proyectoDePrueba(2), url = `/resoluciones/proyectos/${id}/`;
            const [dos] = (await (await fetch(`${url}seleccion/?numeros=2`)).json()).ids;
            await enviar(url, {accion: "activar", ejercicio: dos});
            await anotar(7);
            const ficha = numero((await vigentes())[0]);
            for (const cual of ["Añadir", "Cambiar de proyecto"]) {
                w = await abrir(frame, `/romanos/conversion/?resolucion=${ficha}`);
                const vieja = w;
                const [vigente] = (await (await fetch(`${url}seleccion/?numeros=2`)).json()).ids;
                await sustituirEjercicio(url, vigente, await proyectoDe(id));
                await enviar(url, {accion: "activar", ejercicio: (await (await fetch(`${url}seleccion/?numeros=1`)).json()).ids[0]});
                const aviso = () => texto(w, "[data-hecho]") || anuncio(w);
                if (cual === "Añadir") w = await navegar(frame, () => q(vieja, ".resolucion-anadir button").click());
                else {
                    const forma = q(vieja, ".proyecto-activo-cambio form");
                    forma.elements.ejercicio.value = vigente;
                    if (sinJS) w = await navegar(frame, () => forma.querySelector('[type="submit"]').click());
                    else await new Promise(resolve => { w.document.addEventListener("cuaderno:menu", resolve, {once: true}); forma.requestSubmit(); });
                    igual(texto(w, ".proyecto-activo-ejercicio"), "Ej. 1", "el destino sigue donde lo dejó la otra ventana:");
                }
                cierto(aviso().includes(CADUCADA), `${cual}: ${aviso()}`);
                igual((await leer(url)).querySelectorAll(".hoja-entrada").length, 0, `${cual}: la resolución no llega a la sustituta:`);
                await enviar(url, {accion: "activar", ejercicio: (await (await fetch(`${url}seleccion/?numeros=2`)).json()).ids[0]});
            }
        }]);
    }

    // El aviso de ordenar cuenta lo que devolvió el cuaderno, no lo que esperaba la página.
    casos.push(["Ordenar resoluciones: ni éxito sin respuesta ni la posición de una lista anterior", {}, async (w, frame) => {
        await fetch("/resoluciones/");
        const p = await enProyecto(frame);
        await p.anteponer(21);
        w = await navegar(frame, () => tecla(p.fila("XIV"), "ArrowUp"));
        igual(await p.lugares(), ["XXI XIV VII", ""]);
        igual(anuncio(w), "Movido a la posición 2 de 3.", "la otra ventana puso 21 delante:");
        igual(w.document.activeElement.closest(".hoja-entrada")?.id, p.fila("XIV").id, "el foco sigue al asa:");
        await fetch("/__pruebas/ocupar");
        try { w = await navegar(frame, () => tecla(p.fila("XIV"), "ArrowUp")); } finally { await fetch("/__pruebas/soltar"); }
        cierto(q(w, "#no-disponible-titulo"), "la página dice que no pudo abrir el cuaderno");
        igual(texto(w, ".cuaderno-anuncio"), "", "ni el éxito que no hubo ni el del movimiento anterior:");
        igual(await p.lugares(), ["XXI XIV VII", ""], "nada cambió:");
    }]);
    casos.push(["Ordenar ejercicios: posición real con un filtro y sección donde quedó de verdad", {}, async (w, frame) => {
        const id = await proyectoDePrueba(3), url = `/resoluciones/proyectos/${id}/`;
        const [uno, dos, tres] = (await (await fetch(`${url}seleccion/?numeros=1-3`)).json()).ids;
        for (const [valor, ejercicio] of [[7, dos], [14, tres]]) {
            await anotar(valor);
            await enviar(url, {accion: "anadir", ids: (await vigentes())[0], ejercicio});
        }
        const fila = ejercicio => q(w, `#ejercicio-${numero(ejercicio)}`);
        w = await abrir(frame, `${url}?ver=con`);
        igual(numeros(w), ["2", "3"]);
        w = await navegar(frame, () => tecla(fila(tres), "ArrowUp"));
        igual(numeros(w), ["3", "2"]);
        igual(anuncio(w), "Movido a la posición 2 de 3.", "el 1 está oculto por el filtro:");
        for (const nombre of ["Guía 1", "Guía 2"]) await enviar(url, {accion: "crear_seccion", proyecto: await proyectoDe(id), nombre});
        w = await abrir(frame, url);
        const [guia1, guia2] = todos(w, ".proyecto-grupo[data-id]").map(g => g.dataset.id);
        const soltarEn = (ejercicio, seccion) => navegar(frame, () => {
            const grupo = q(w, `#seccion-${numero(seccion)}`);
            if (!grupo.hasAttribute("data-plegada")) grupo.querySelector("[data-plegar]").click();
            arrastrarSobre(fila(ejercicio), grupo.querySelector(".proyecto-seccion-cabecera"));
        });
        const seccionDe = ejercicio => texto({document: fila(ejercicio).closest(".proyecto-grupo")}, "[data-titulo-grupo]");
        w = await soltarEn(uno, guia2);
        igual([seccionDe(uno), anuncio(w)], ["Guía 2", "Movido al final de «Guía 2»."]);
        await enviar(url, {accion: "eliminar_seccion", id: guia1});
        w = await soltarEn(dos, guia1);
        igual([seccionDe(dos), anuncio(w)], ["Sin sección", CADUCADA], "la otra ventana quitó Guía 1:");
        await enviar(url, {accion: "lote", proyecto: await proyectoDe(id), sel: tres, operacion: "independiente", confirmado: 1});
        w = await soltarEn(tres, guia2);
        igual([fila(tres), anuncio(w)], [null, CADUCADA], "la otra ventana lo quitó del proyecto:");
    }]);

    // Ni las áreas ni la marca quedan debajo de los botones de la cabecera.
    const cabeceraSinSolapes = (w, contexto = "") => {
        const acciones = q(w, ".header-actions").getBoundingClientRect();
        const inicio = q(w, ".header-start").getBoundingClientRect();
        cierto(inicio.right <= acciones.left + 1, `${contexto} la marca queda bajo las acciones`);
        for (const enlace of todos(w, ".nav-areas a").filter(a => a.getClientRects().length)) {
            cierto(enlace.getBoundingClientRect().right <= acciones.left + 1,
                `${contexto} «${enlace.textContent.trim()}» queda bajo las acciones`);
        }
    };

    casos.push(["Proyecto: crear, preparar ejercicios, trabajar en uno y añadir con un clic tras calcular", {}, async (w, frame) => {
        w = await abrir(frame, "/resoluciones/");
        q(w, ".cuaderno-nuevo > summary").click();
        valor(w, '.cuaderno-nuevo-form [name="nombre"]', "Práctica de matrices");
        valor(w, '.cuaderno-nuevo-form [name="objetivo"]', 64);
        w = await navegar(frame, w => q(w, ".cuaderno-nuevo-form [type=submit]").click());
        cierto(anuncio(w).startsWith("Creaste el proyecto"), anuncio(w));
        cierto(q(w, "#proyecto-activo"), "el proyecto nuevo queda activo");
        const preparar = todos(w, ".cuaderno-nuevo").find(d => d.textContent.includes("Preparar varios"));
        igual(preparar.open, true, "en blanco, «Preparar varios» se ofrece abierto:");
        valor(w, '#preparar [name="numeros"]', "1-12");
        w = await navegar(frame, () => preparar.querySelector("form").requestSubmit());
        igual(todos(w, ".mapa-celda").length, 64, "12 creados + 52 por preparar:");
        igual(todos(w, '.mapa-celda[data-estado="por-crear"]').length, 52);
        const tercero = todos(w, ".ejercicio")[2];
        w = await navegar(frame, () => tercero.querySelector(".hoja-activar").click());
        igual(texto(w, ".proyecto-activo-ejercicio"), "Ej. 3");
        w = await calcularInversa(frame, [[3, 1], [5, 2]]);
        const anadir = q(w, ".resolucion-anadir button");
        cierto(anadir && texto(w, ".resolucion-anadir button").startsWith("Añadir a Ej. 3"), "botón de un clic");
        w = await navegar(frame, () => anadir.click());
        igual(q(w, "#resolucion-aviso").dataset.estado, "anadida");
        cierto(texto(w, "#resolucion-aviso").startsWith("Añadida a Ej. 3 · Práctica de matrices"), texto(w, "#resolucion-aviso"));
        // Cambiar de ejercicio desde el menú con el selector jerárquico (buscando su número).
        q(w, ".proyecto-activo-resumen").click();
        q(w, ".proyecto-activo-cambio > summary").click();
        const menu = q(w, ".proyecto-activo-cambio");
        cierto(menu.querySelector(".destino-respaldo").hidden, "el <select> de respaldo se sustituye por niveles");
        cierto(menu.querySelector(".destino-seccion").hidden, "un proyecto sin secciones no pide sección");
        const buscar = menu.querySelector(".destino-buscar input");
        buscar.value = "5";
        buscar.dispatchEvent(new w.Event("input", {bubbles: true}));
        buscar.dispatchEvent(new w.KeyboardEvent("keydown", {key: "Enter", bubbles: true}));
        igual(menu.querySelector(".destino-ejercicio select").selectedOptions[0].textContent, "Ejercicio 5");
        igual(texto(w, ".proyecto-activo-cambio [data-destino-resumen]"), "Destino: Práctica de matrices › Ejercicio 5");
        cierto(w.document.documentElement.scrollWidth <= w.innerWidth, "el menú no desborda");
        const panel = q(w, ".proyecto-activo-panel");
        igual(panel.scrollWidth <= panel.clientWidth, true, "sin barra horizontal en el panel:");
        // En una herramienta no se recarga la página: cambian el menú y las acciones del aviso.
        await new Promise(resolve => { w.document.addEventListener("cuaderno:menu", resolve, {once: true}); menu.querySelector("form").requestSubmit(); });
        igual(texto(w, ".proyecto-activo-ejercicio"), "Ej. 5");
        igual(q(w, "#proyecto-activo").open, false, "elegir un ejercicio cierra el menú:");
        igual(new URL(w.location.href).searchParams.has("resolucion"), true, "sigue en la resolución:");
        cierto(q(w, "[data-resultado]"), "el resultado sigue a la vista");
        w = await abrir(frame, "/resoluciones/proyectos/" + new URL(q(w, ".proyecto-activo-destino a").href).pathname.split("/")[3] + "/");
        igual(q(w, '.mapa-celda[data-estado="resuelto"] [aria-hidden]').textContent.trim(), "3");
    }]);
    casos.push(["Proyecto: dejar fuera del documento sin borrar, reordenar con teclado y arrastre, ordenar por número", {}, async (w, frame) => {
        const id = await proyectoDePrueba(4);
        w = await abrir(frame, `/resoluciones/proyectos/${id}/`);
        igual(texto(w, ".proyecto-borrador-cifras").startsWith("4 ejercicios"), true, texto(w, ".proyecto-borrador-cifras"));
        w = await navegar(frame, w => todos(w, ".ejercicio .incluir")[1].click());
        igual(todos(w, ".ejercicio")[1].hasAttribute("data-excluida"), true);
        igual(todos(w, ".ejercicio")[1].querySelector(".incluir").getAttribute("aria-pressed"), "false");
        cierto(texto(w, ".proyecto-borrador-cifras").startsWith("3 ejercicios"), texto(w, ".proyecto-borrador-cifras"));
        igual(todos(w, ".ejercicio").length, 4, "excluir no borra:");
        // Teclado: el asa con el foco y ↓ baja un puesto; el foco sigue en su asa.
        const asa = todos(w, ".ejercicio [data-asa]")[0];
        cierto(!asa.hidden, "el asa aparece con JavaScript");
        asa.focus();
        w = await navegar(frame, () => asa.dispatchEvent(new w.KeyboardEvent("keydown", {key: "ArrowDown", bubbles: true})));
        igual(numeros(w), ["2", "1", "3", "4"]);
        igual(w.document.activeElement?.dataset.clave, todos(w, ".ejercicio [data-asa]")[1].dataset.clave, "foco en el asa movida:");
        igual(new URL(w.location.href).pathname, `/resoluciones/proyectos/${id}/`, "sigue en el proyecto:");
        // Arrastre con el puntero: el 2 se suelta bajo el 4.
        const origen = todos(w, ".ejercicio [data-asa]")[0];
        const destino = todos(w, ".ejercicio")[3].getBoundingClientRect();
        const puntero = (tipo, y) => origen.dispatchEvent(new w.PointerEvent(tipo, {bubbles: true, button: 0, pointerId: 7, isPrimary: true, clientX: destino.left + 40, clientY: y}));
        w = await navegar(frame, () => {
            puntero("pointerdown", origen.getBoundingClientRect().top + 5);
            puntero("pointermove", destino.top + 10);
            puntero("pointermove", destino.bottom - 4);
            puntero("pointerup", destino.bottom - 4);
        });
        igual(numeros(w), ["1", "3", "4", "2"]);
        w = await navegar(frame, w => q(w, '[form="ordenar-proyecto"]').click());
        igual(numeros(w), ["1", "2", "3", "4"]);
    }]);
    casos.push(["Organizar por rangos: vista previa, aplicar en una operación y confirmar al eliminar", {}, async (w, frame) => {
        const id = await proyectoDePrueba(64);
        await enviar(`/resoluciones/proyectos/${id}/`, {accion: "crear_seccion", proyecto: await proyectoDe(id), nombre: "Sistemas"});
        w = await abrir(frame, `/resoluciones/proyectos/${id}/`);
        valor(w, '#lote [name="numeros"]', "20-29, 35, 40-44");
        await esperar(700);
        igual(texto(w, "[data-lote-vista]"), "16 ejercicios: 20-29, 35, 40-44.");
        igual(todos(w, ".mapa-celda[data-elegido]").length, 16, "el mapa muestra la selección:");
        igual(texto(w, "[data-aplicar]"), "Aplicar a 16");
        valor(w, '#lote [name="numeros"]', "22-3, 99");
        await esperar(700);
        cierto(texto(w, "[data-lote-vista]").includes("al revés") && texto(w, "[data-lote-vista]").includes("99"), texto(w, "[data-lote-vista]"));
        igual(q(w, "[data-aplicar]").getAttribute("aria-disabled"), "true");
        valor(w, '#lote [name="numeros"]', "3-22");
        await esperar(700);
        // Mayús + clic suma un tramo marcado en la lista.
        const marcas = todos(w, "[data-marca-ejercicio]");
        marcas[59].click();
        marcas[61].dispatchEvent(new w.MouseEvent("click", {bubbles: true, shiftKey: true}));
        igual(marcas.slice(59, 62).map(m => m.checked), [true, true, true]);
        igual(texto(w, "[data-aplicar]"), "Aplicar a 23");
        // Mover a: proyecto y sección con el selector jerárquico (la sección solo aparece al elegir «Mover a…»).
        const operacion = q(w, '#lote [name="operacion"]');
        operacion.value = "mover";
        operacion.dispatchEvent(new w.Event("change", {bubbles: true}));
        cierto(q(w, ".proyecto-organizar-destino").getClientRects().length, "el destino aparece con «Mover a…»");
        const seccion = q(w, ".proyecto-organizar-destino .destino-seccion select");
        seccion.value = [...seccion.options].find(o => o.textContent === "Sistemas").value;
        seccion.dispatchEvent(new w.Event("change", {bubbles: true}));
        igual(texto(w, ".proyecto-organizar-destino [data-destino-resumen]"), "Destino: Práctica de matrices › Sistemas");
        w = await navegar(frame, w => q(w, "[data-aplicar]").click());
        igual(anuncio(w), "Moviste 23 ejercicios a «Práctica de matrices › Sistemas».");
        igual(todos(w, "#" + q(w, ".proyecto-grupo[data-id]").id + " .ejercicio").length, 23);
        igual(q(w, '#lote [name="numeros"]').value, "", "la selección aplicada se limpia:");
        // Eliminar siempre confirma en un diálogo con los ejercicios elegidos.
        valor(w, '#lote [name="numeros"]', "63-64");
        await esperar(700);
        q(w, '#lote [name="operacion"]').value = "eliminar";
        w = await navegar(frame, w => q(w, "[data-aplicar]").click());
        cierto(q(w, "dialog.cuaderno-dialogo")?.open, "diálogo de confirmación");
        igual(texto(w, ".proyecto-lote-lista"), "Ej. 63Ej. 64");
        w = await navegar(frame, w => q(w, '.proyecto-lote [name="confirmado_eliminar"]').click());
        igual(todos(w, ".ejercicio").length, 62);
    }]);
    casos.push(["Contexto: excluir una resolución del ejercicio 56 no devuelve arriba y los controles no se mueven", {}, async (w, frame) => {
        const id = await proyectoDePrueba(64);
        await calcularInversa(frame, [[2, 1], [7, 4]]);
        w = frame.contentWindow;
        const ejercicio = (await (await fetch(`/resoluciones/proyectos/${id}/seleccion/?numeros=56`)).json()).ids[0];
        await enviar("/resoluciones/", {accion: "anadir", ids: q(w, '.resolucion-anadir [name="ids"], .resolucion-agrupar [name="ids"]').value, ejercicio});
        w = await abrir(frame, `/resoluciones/proyectos/${id}/`);
        const fila = q(w, `#ejercicio-${numero(ejercicio)}`);
        fila.querySelector("details.ejercicio-detalle").open = true;
        fila.scrollIntoView({block: "center"});
        const alto = fila.getBoundingClientRect().top;
        cierto(w.scrollY > 2000, `lejos del principio: ${w.scrollY}`);
        w = await navegar(frame, () => fila.querySelector(".hoja-entrada .incluir").click());
        const despues = q(w, `#ejercicio-${numero(ejercicio)}`);
        cierto(Math.abs(despues.getBoundingClientRect().top - alto) < 3, `misma posición: ${alto} → ${despues.getBoundingClientRect().top}`);
        igual(despues.querySelector("details.ejercicio-detalle").open, true, "sigue desplegado:");
        igual(despues.querySelector(".hoja-entrada .incluir").getAttribute("aria-pressed"), "false");
        cierto(texto(w, ".proyecto-borrador-cifras").includes("0 resoluciones"), texto(w, ".proyecto-borrador-cifras"));
        // Desplegar Editar o Preparar varios no mueve los controles de su fila ni de la barra.
        const editar = despues.querySelector(".hoja-controles > .hoja-editar > summary");
        const incluir = despues.querySelector(".hoja-controles > .incluir");
        const antes = [editar, incluir].map(e => JSON.stringify(e.getBoundingClientRect()));
        editar.click();
        igual([editar, incluir].map(e => JSON.stringify(e.getBoundingClientRect())), antes, "Editar abierto:");
        const preparar = q(w, "#preparar > summary");
        const botones = todos(w, ".proyecto-herramientas-botones > *").map(e => JSON.stringify(e.getBoundingClientRect()));
        preparar.click();
        igual(todos(w, ".proyecto-herramientas-botones > *").map(e => JSON.stringify(e.getBoundingClientRect())), botones, "Preparar varios abierto:");
    }]);

    casos.push(["Secciones plegables, mapa que abre la sección, Organizar plegado y arrastre a una sección contraída", {}, async (w, frame) => {
        const id = await proyectoDePrueba(12);
        for (const nombre of ["Guía 1", "Guía 2"]) await enviar(`/resoluciones/proyectos/${id}/`, {accion: "crear_seccion", proyecto: await proyectoDe(id), nombre});
        const guia1 = (await (await fetch(`/resoluciones/proyectos/${id}/seleccion/?numeros=1`)).json()).ids[0];
        w = await abrir(frame, `/resoluciones/proyectos/${id}/`);
        const grupo = clave => q(w, `[data-grupo-clave="${clave}"]`);
        const claves = todos(w, ".proyecto-grupo").map(g => g.dataset.grupoClave);
        igual(claves[0], "sin", "«Sin sección» encabeza cuando hay secciones:");
        cierto(!q(w, "[data-plegar]").hidden, "el chevrón aparece con JavaScript");
        // Contraer «Sin sección» oculta sus 12 ejercicios sin tocar el documento.
        const documento = texto(w, ".proyecto-borrador-cifras");
        q(w, '[data-grupo-clave="sin"] [data-plegar]').click();
        igual(grupo("sin").querySelector(".proyecto-grupo-cuerpo").hidden, true);
        igual(q(w, '[data-grupo-clave="sin"] [data-plegar]').getAttribute("aria-expanded"), "false");
        cierto(texto(w, '[data-grupo-clave="sin"] .proyecto-seccion-cuenta').startsWith("12 ejercicios"), "la cuenta sigue visible");
        igual(texto(w, ".proyecto-borrador-cifras"), documento, "plegar no cambia el documento:");
        // Las acciones conservan lo plegado; el mapa abre la sección del ejercicio.
        w = await navegar(frame, w => q(w, '[data-grupo-clave="sin"] ~ * .incluir, .proyecto-grupo[data-id] .incluir').click());
        igual(grupo("sin").hasAttribute("data-plegada"), true, "sigue plegada tras actuar:");
        q(w, `.mapa-celda[data-mapa="${guia1}"]`).click();
        igual(grupo("sin").hasAttribute("data-plegada"), false, "el mapa la despliega:");
        cierto(q(w, `#ejercicio-${numero(guia1)}`).hasAttribute("data-resaltado"), "y resalta el ejercicio");
        // Contraer todo y reordenar secciones contraídas (con el teclado en su asa).
        q(w, '[data-plegar-todo="cerrar"]').click();
        igual(todos(w, ".proyecto-grupo").every(g => g.hasAttribute("data-plegada")), true);
        const asa = q(w, '.proyecto-grupo[data-id] [data-asa]');
        asa.focus();
        w = await navegar(frame, () => asa.dispatchEvent(new w.KeyboardEvent("keydown", {key: "ArrowDown", bubbles: true})));
        igual(todos(w, ".proyecto-grupo[data-id] [data-titulo-grupo]").map(h => h.textContent.trim()), ["Guía 2", "Guía 1"]);
        igual(todos(w, ".proyecto-grupo").every(g => g.hasAttribute("data-plegada")), true, "siguen contraídas:");
        // Soltar un ejercicio sobre una sección contraída lo lleva al final de ella.
        q(w, '[data-grupo-clave="sin"] [data-plegar]').click();
        const origen = q(w, '[data-grupo-clave="sin"] .ejercicio:last-child [data-asa]');
        origen.scrollIntoView({block: "center"});
        const cabecera = q(w, '.proyecto-grupo[data-id] .proyecto-seccion-cabecera').getBoundingClientRect();
        cierto(cabecera.bottom < w.innerHeight, `la sección contraída está a la vista: ${cabecera.top}`);
        const puntero = (tipo, x, y) => origen.dispatchEvent(new w.PointerEvent(tipo, {bubbles: true, button: 0, pointerId: 8, isPrimary: true, clientX: x, clientY: y}));
        const caja = origen.getBoundingClientRect();
        w = await navegar(frame, () => {
            puntero("pointerdown", caja.left + 4, caja.top + 4);
            puntero("pointermove", cabecera.left + 120, cabecera.top + 12);
            puntero("pointermove", cabecera.left + 120, cabecera.top + 14);
            puntero("pointerup", cabecera.left + 120, cabecera.top + 14);
        });
        igual(texto(w, '.proyecto-grupo[data-id] .proyecto-seccion-cuenta').startsWith("1 ejercicio"), true, texto(w, '.proyecto-grupo[data-id] .proyecto-seccion-cuenta'));
        // Organizar se pliega y conserva lo escrito.
        valor(w, '#lote [name="numeros"]', "2-4");
        q(w, "#organizar > summary").click();
        igual(q(w, "#organizar").open, false);
        q(w, "#organizar > summary").click();
        igual(q(w, '#lote [name="numeros"]').value, "2-4");
    }]);
    casos.push(["Mover una resolución a otro proyecto con el selector jerárquico (números repetidos)", {}, async (w, frame) => {
        const id = await proyectoDePrueba(3);
        await enviar("/resoluciones/", {accion: "crear_proyecto", nombre: "Métodos numéricos"});
        const otro = (await proyectos()).find(p => numero(p) !== id);
        await enviar(`/resoluciones/proyectos/${numero(otro)}/`, {accion: "crear_ejercicios", proyecto: otro, numeros: "1-3"});
        const ejercicio = (await (await fetch(`/resoluciones/proyectos/${id}/seleccion/?numeros=2`)).json()).ids[0];
        await calcularInversa(frame, [[1, 2], [2, 5]]);
        w = frame.contentWindow;
        await enviar("/resoluciones/", {accion: "anadir", ids: q(w, '.resolucion-agrupar [name="ids"]').value, ejercicio});
        w = await abrir(frame, `/resoluciones/proyectos/${id}/`);
        const fila = q(w, `#ejercicio-${numero(ejercicio)}`);
        fila.querySelector("details.ejercicio-detalle").open = true;
        fila.querySelector(".hoja-entrada .hoja-editar > summary").click();
        w = await navegar(frame, () => fila.querySelector('.hoja-entrada [value="elegir_mover"]').click());
        const dialogo = q(w, "dialog.cuaderno-dialogo");
        cierto(dialogo?.open, "elegir el destino en un diálogo");
        cierto(texto(w, ".cuaderno-elegir-que").includes("ahora en Práctica de matrices › Ejercicio 2"), texto(w, ".cuaderno-elegir-que"));
        const proyecto = dialogo.querySelector(".destino-proyecto select");
        proyecto.value = otro;
        proyecto.dispatchEvent(new w.Event("change", {bubbles: true}));
        const ejercicios = dialogo.querySelector(".destino-ejercicio select");
        ejercicios.value = [...ejercicios.options].find(o => o.textContent === "Ejercicio 2").value;
        ejercicios.dispatchEvent(new w.Event("change", {bubbles: true}));
        igual(texto(w, "dialog [data-destino-resumen]"), "Destino: Métodos numéricos › Ejercicio 2");
        w = await navegar(frame, w => q(w, 'dialog [value="mover_referencia"]').click());
        cierto(anuncio(w).startsWith("Moviste la resolución a «Ejercicio 2»"), anuncio(w));
        igual(todos(w, `#ejercicio-${numero(ejercicio)} .hoja-entrada`).length, 0, "ya no está en el de origen:");
    }]);

    casos.push(["Proyecto a 320 px sin JS: la ficha conserva todas las cifras", {ancho: 320, sinJS: true}, async (w, frame) => {
        const id = await proyectoDePrueba(2);
        const entero = "1234567890123456789012345678901234567890123456789";
        await enviar("/calculo/derivadas/", {funcion: entero + "*x"});
        w = await abrir(frame, "/resoluciones/");
        const ids = q(w, '.hoja-entrada input[name="ids"]').value;
        const ejercicio = (await (await fetch(`/resoluciones/proyectos/${id}/seleccion/?numeros=1`)).json()).ids[0];
        await enviar("/resoluciones/", {accion: "anadir", ids, ejercicio});
        w = await abrir(frame, `/resoluciones/proyectos/${id}/`);
        igual(texto(w, ".ejercicio-respuesta"), "f′(x) = " + entero);
        const linea = q(w, ".ejercicio-respuesta").parentElement;
        cierto(linea.scrollWidth <= linea.clientWidth, "la cifra cabe en el renglón de respuesta");
        cierto(w.document.documentElement.scrollWidth <= w.innerWidth, "el proyecto cabe en la pantalla");
    }]);

    // Coherencia en los cinco estilos y los dos temas: la cabecera no se solapa y el cuaderno no se desborda.
    for (const estilo of ["estudio", "minimalista", "chocolab", "belugacalc", "heyalgb"]) {
        for (const tema of ["light", "dark"]) {
            casos.push([`${estilo} · ${tema}: cabecera sin solapes, aviso, proyecto y hoja legibles`, {estilo, tema, ancho: 1280}, async (w, frame) => {
                const id = await proyectoDePrueba(6);
                await calcularInversa(frame, [[2, 0], [0, 2]]);
                w = frame.contentWindow;
                igual(w.document.documentElement.dataset.estilo, estilo);
                cabeceraSinSolapes(w);
                const aviso = q(w, "#resolucion-aviso");
                cierto(getComputedStyle(aviso).color !== getComputedStyle(aviso).backgroundColor, "texto del aviso visible");
                cierto(q(w, "#proyecto-activo").getBoundingClientRect().right <= w.innerWidth, "indicador dentro de la página");
                w = await abrir(frame, "/resoluciones/");
                igual(q(w, ".header-resoluciones").getAttribute("aria-current"), "page");
                cierto(w.document.documentElement.scrollWidth <= w.innerWidth, "sin desbordamiento horizontal");
                w = await abrir(frame, `/resoluciones/proyectos/${id}/`);
                cierto(w.document.documentElement.scrollWidth <= w.innerWidth, "proyecto sin desbordamiento");
                const celda = q(w, ".mapa-celda");
                cierto(getComputedStyle(celda).color !== getComputedStyle(celda).backgroundColor, "casilla legible");
            }]);
        }
    }
    casos.push(["Cabecera sin solapes de 481 a 1600 px en los cinco estilos", {}, async (w, frame) => {
        for (const ancho of [481, 600, 768, 1180, 1240, 1366, 1440, 1600]) {
            for (const estilo of ["estudio", "minimalista", "chocolab", "belugacalc", "heyalgb"]) {
                localStorage.setItem("pygebra-estilo", estilo);
                frame.style.width = `${ancho}px`;
                w = await abrir(frame, "/matrices/inversa/");
                cabeceraSinSolapes(w, `${estilo} a ${ancho} px:`);
            }
        }
    }]);
    casos.push(["Móvil (390 px): el proyecto y su indicador caben sin desbordar", {ancho: 390}, async (w, frame) => {
        const id = await proyectoDePrueba(64);
        w = await abrir(frame, `/resoluciones/proyectos/${id}/`);
        cierto(w.document.documentElement.scrollWidth <= w.innerWidth, `desborda: ${w.document.documentElement.scrollWidth}`);
        q(w, ".proyecto-activo-resumen").click();
        const panel = q(w, ".proyecto-activo-panel").getBoundingClientRect();
        cierto(panel.left >= 0 && panel.right <= w.innerWidth, "panel del proyecto activo dentro de la pantalla");
        q(w, ".proyecto-activo-resumen").click();
        q(w, ".ejercicio .hoja-editar > summary").click();
        const editar = q(w, ".ejercicio .hoja-editar-cuerpo").getBoundingClientRect();
        cierto(editar.left >= 0 && editar.right <= w.innerWidth && editar.bottom <= w.innerHeight, "Editar se abre dentro de la pantalla");
    }]);
    casos.push(["Móvil (390 px): filtros, hoja y barra caben sin desbordar", {ancho: 390}, async (w, frame) => {
        await calcularInversa(frame, [[1, 3], [2, 7]]);
        w = await abrir(frame, "/resoluciones/");
        cierto(w.document.documentElement.scrollWidth <= w.innerWidth, `desborda: ${w.document.documentElement.scrollWidth}`);
        marcar(w, '.hoja-entrada input[name="ids"]');
        const barra = q(w, "[data-seleccion]").getBoundingClientRect();
        cierto(barra.right <= w.innerWidth && barra.left >= 0, "barra dentro de la pantalla");
    }]);

    let pasadas = 0;
    for (const [nombre, opciones, prueba] of casos) {
        await reiniciar();
        // Los ids de proyecto se repiten entre casos: lo plegado de uno no debe pasar al siguiente.
        Object.keys(localStorage).filter(k => k.startsWith("pygebra-cuaderno-plegado")).forEach(k => localStorage.removeItem(k));
        localStorage.setItem("pygebra-estilo", opciones.estilo ?? "estudio");
        localStorage.setItem("pygebra-tema", opciones.tema ?? "light");
        const frame = document.createElement("iframe");
        frame.style.width = `${opciones.ancho ?? 1100}px`;
        frame.style.height = "800px";
        if (opciones.sinJS) frame.setAttribute("sandbox", "allow-same-origin allow-forms");
        frame.src = "/resoluciones/";
        const cargado = new Promise(resolve => { frame.onload = resolve; });
        document.body.append(frame);
        await cargado;
        const item = document.createElement("li");
        const inicio = performance.now();
        const duracion = () => `${((performance.now() - inicio) / 1000).toFixed(1)} s`;
        try { await prueba(frame.contentWindow, frame); pasadas++; item.textContent = `PASS · ${nombre} (${duracion()})`; }
        catch (error) { item.textContent = `FAIL · ${nombre}: ${error.message} (${duracion()})`; }
        document.querySelector("#resultados").append(item);
        frame.remove();
    }
    localStorage.removeItem("pygebra-estilo");
    localStorage.removeItem("pygebra-tema");
    document.querySelector("#total").textContent = `${pasadas}/${casos.length} PASS`;
})();
