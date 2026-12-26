/* Cuaderno de resoluciones. Solo mejora lo que ya funciona sin JavaScript:
   - en una herramienta, coloca el aviso del cuaderno bajo el encabezado del resultado;
   - el selector de destino (components/destino.html) se ofrece por niveles: proyecto, sección y
     ejercicio con búsqueda; el menú de proyectos abiertos busca entre muchos;
   - en el cuaderno, envía las acciones sin recargar y conserva desplazamiento, foco, lo
     desplegado y la selección; confirma en un diálogo; cuenta lo marcado; Organizar muestra
     qué ejercicios elige un rango mientras se escribe; Mayús + clic marca un tramo; las asas
     ordenan arrastrando (con desplazamiento automático) o con ↑ ↓ Inicio Fin; las secciones y
     las resoluciones se pliegan y el mapa abre la sección del ejercicio. */
(() => {
    "use strict";

    const aviso = document.getElementById("resolucion-aviso");
    const encabezado = document.querySelector("[data-resultado] .results-heading");
    if (aviso && encabezado) encabezado.after(aviso);

    const normalizar = texto => texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();

    // ---- Selector de destino por niveles (components/destino.html) ----
    // El <select> de respaldo (agrupado por «Proyecto › Sección», con identidades) sigue siendo el campo que
    // se envía; aquí se lee como modelo y se ofrece por niveles: proyecto, sección solo si el
    // proyecto tiene secciones, y ejercicio con búsqueda por número o título.
    const opcion = (valor, texto) => Object.assign(document.createElement("option"), { value: valor, textContent: texto });
    function campo(rotulo, control, clase = "") {
        const label = Object.assign(document.createElement("label"), { className: `cuaderno-filtro ${clase}`.trim() });
        label.append(Object.assign(document.createElement("span"), { textContent: rotulo }), control);
        return label;
    }

    function mejorarDestino(caja) {
        if (caja.hasAttribute("data-mejorado")) return;
        const modoSeccion = caja.dataset.destino === "seccion";
        const original = caja.querySelector(modoSeccion ? "[data-destino-secciones]" : "[data-destino-ejercicios]");
        if (!original) return;
        caja.setAttribute("data-mejorado", "");
        const resumen = caja.querySelector("[data-destino-resumen]");
        const lugarNuevo = caja.querySelector("[data-destino-nuevo] [data-destino-secciones]");
        const proyectos = new Map();
        const proyecto = (clave, nombre) => {
            if (!proyectos.has(clave)) proyectos.set(clave, { nombre, secciones: new Map(), opciones: [] });
            return proyectos.get(clave);
        };
        for (const grupo of original.querySelectorAll("optgroup")) {
            const p = proyecto(grupo.dataset.p, grupo.dataset.pn);
            if (modoSeccion) {
                for (const o of grupo.children) p.secciones.set(o.dataset.s, { valor: o.value, texto: o.textContent.trim() });
                continue;
            }
            if (grupo.dataset.sn) p.secciones.set(grupo.dataset.s, { texto: grupo.dataset.sn });
            for (const o of grupo.children) {
                p.opciones.push({ valor: o.value, s: grupo.dataset.s, texto: o.textContent.trim(), n: (o.dataset.n || "").toLowerCase(), deshabilitado: o.disabled });
            }
        }
        if (!proyectos.size) return;
        const conNuevo = !modoSeccion && !!original.querySelector('option[value="nuevo"]');
        const niveles = Object.assign(document.createElement("div"), { className: "destino-niveles" });
        const selProyecto = Object.assign(document.createElement("select"), { className: "field-select" });
        proyectos.forEach((p, clave) => selProyecto.append(opcion(clave, p.nombre)));
        const selSeccion = Object.assign(document.createElement("select"), { className: "field-select" });
        let buscarProyecto = null;
        if (proyectos.size > 8) {
            buscarProyecto = Object.assign(document.createElement("input"), { type: "search", className: "field-input", placeholder: "Buscar proyecto…", autocomplete: "off" });
            niveles.append(campo("Buscar proyecto", buscarProyecto, "destino-buscar"));
        }
        const campoProyecto = campo("Proyecto", selProyecto, "destino-proyecto");
        const campoSeccion = campo("Sección", selSeccion, "destino-seccion");
        niveles.append(campoProyecto, campoSeccion);
        let buscar = null, selEjercicio = null;
        if (!modoSeccion) {
            buscar = Object.assign(document.createElement("input"), { type: "search", className: "field-input", placeholder: "Número o título", autocomplete: "off" });
            selEjercicio = Object.assign(document.createElement("select"), { className: "field-select" });
            niveles.append(campo("Buscar ejercicio", buscar, "destino-buscar"), campo("Ejercicio", selEjercicio, "destino-ejercicio"));
        }
        original.closest("label").hidden = true;
        if (lugarNuevo) lugarNuevo.closest("label").hidden = true;
        original.closest("label").after(niveles);

        const recordados = new Map();  // proyecto → último ejercicio elegido en él
        const actual = () => proyectos.get(selProyecto.value);
        const seccionElegida = () => (campoSeccion.hidden || selSeccion.value === "*" ? "" : selSeccion.value);
        const pintarSecciones = () => {
            const p = actual();
            selSeccion.replaceChildren();
            if (modoSeccion) {
                p.secciones.forEach(s => selSeccion.append(opcion(s.valor, s.texto)));
                campoSeccion.hidden = p.secciones.size < 2;
                return;
            }
            if (p.secciones.size) {
                selSeccion.append(opcion("*", "Todas las secciones"));
                p.secciones.forEach((s, clave) => selSeccion.append(opcion(clave, s.texto)));
            }
            campoSeccion.hidden = !p.secciones.size;
        };
        const pintarEjercicios = () => {
            if (modoSeccion) return;
            const p = actual();
            const s = campoSeccion.hidden ? "*" : selSeccion.value;
            const consulta = normalizar(buscar.value);
            const esNumero = /^\d+[a-z]?$/i.test(consulta);
            const previo = selEjercicio.value;
            let lista = p.opciones.filter(o => (s === "*" || o.s === s) && (!consulta || (esNumero
                ? o.n === consulta || o.n.startsWith(consulta)
                : consulta.split(/\s+/).every(t => normalizar(o.texto).includes(t)))));
            if (esNumero) lista = [...lista.filter(o => o.n === consulta), ...lista.filter(o => o.n !== consulta)];
            selEjercicio.replaceChildren();
            if (conNuevo) selEjercicio.append(opcion("nuevo", "＋ Un ejercicio nuevo aquí…"));
            lista.forEach(o => {
                const op = opcion(o.valor, o.texto);
                op.disabled = o.deshabilitado;
                op.dataset.s = o.s;
                selEjercicio.append(op);
            });
            if (!lista.length && !conNuevo) selEjercicio.append(Object.assign(opcion("", "Ningún ejercicio coincide"), { disabled: true }));
            const valida = v => v && [...selEjercicio.options].some(o => o.value === v && !o.disabled);
            const elegido = [consulta ? null : previo, recordados.get(selProyecto.value)].find(valida)
                ?? [...selEjercicio.options].find(o => !o.disabled && o.value !== "nuevo")?.value ?? (conNuevo ? "nuevo" : "");
            selEjercicio.value = elegido;
        };
        const sincronizar = () => {
            const p = actual();
            resumen.hidden = false;
            if (modoSeccion) {
                original.value = selSeccion.value || [...p.secciones.values()][0]?.valor || "";
                const texto = selSeccion.selectedOptions[0]?.textContent ?? "";
                resumen.textContent = `Destino: ${p.nombre}${!campoSeccion.hidden && texto !== p.nombre ? ` › ${texto}` : ""}`;
                original.dispatchEvent(new Event("change", { bubbles: true }));
                return;
            }
            original.value = selEjercicio.value;
            if (selEjercicio.value) recordados.set(selProyecto.value, selEjercicio.value);
            if (lugarNuevo) lugarNuevo.value = `p:${selProyecto.value}:s:${seccionElegida()}`;
            const elegido = selEjercicio.selectedOptions[0];
            const seccion = elegido?.dataset.s !== undefined ? p.secciones.get(elegido.dataset.s)?.texto : null;
            const nuevaEn = p.secciones.get(seccionElegida())?.texto;
            resumen.textContent = elegido?.value === "nuevo" ? `Nuevo ejercicio en ${p.nombre}${nuevaEn ? ` › ${nuevaEn}` : ""}`
                : elegido?.value ? `Destino: ${p.nombre}${seccion ? ` › ${seccion}` : ""} › ${elegido.textContent}` : "Elige un ejercicio.";
            original.dispatchEvent(new Event("change", { bubbles: true }));
        };

        // Al abrir: el ejercicio marcado en el respaldo, si lo hay; si no, el proyecto indicado.
        const marcado = [...original.options].find(o => o.defaultSelected && o.value !== "nuevo");
        const deInicio = marcado ?? [...lugarNuevo?.options ?? []].find(o => o.defaultSelected);
        let inicial = deInicio?.parentElement.dataset.p;
        if (!proyectos.has(inicial)) inicial = [...proyectos.keys()][0];
        selProyecto.value = inicial;
        pintarSecciones();
        if (modoSeccion) { if (marcado) selSeccion.value = marcado.value; }
        else {
            pintarEjercicios();
            if (marcado) selEjercicio.value = marcado.value;
        }
        sincronizar();

        selProyecto.addEventListener("change", () => { pintarSecciones(); pintarEjercicios(); sincronizar(); });
        selSeccion.addEventListener("change", () => { pintarEjercicios(); sincronizar(); });
        selEjercicio?.addEventListener("change", sincronizar);
        buscar?.addEventListener("input", () => { pintarEjercicios(); sincronizar(); });
        // Enter en una búsqueda elige la primera coincidencia; no envía el formulario.
        buscar?.addEventListener("keydown", evento => {
            if (evento.key !== "Enter") return;
            evento.preventDefault();
            const primera = [...selEjercicio.options].find(o => !o.disabled && o.value !== "nuevo");
            if (primera) { selEjercicio.value = primera.value; sincronizar(); selEjercicio.focus(); }
        });
        buscarProyecto?.addEventListener("input", () => {
            const consulta = normalizar(buscarProyecto.value);
            [...selProyecto.options].forEach(o => { o.hidden = !!consulta && !normalizar(o.textContent).includes(consulta); });
        });
        buscarProyecto?.addEventListener("keydown", evento => {
            if (evento.key !== "Enter") return;
            evento.preventDefault();
            const primera = [...selProyecto.options].find(o => !o.hidden);
            if (primera) { selProyecto.value = primera.value; selProyecto.dispatchEvent(new Event("change")); selProyecto.focus(); }
        });
    }

    // ---- Menú de proyectos abiertos: buscar entre muchos ----
    function iniciarMenu(raiz) {
        raiz.querySelectorAll("[data-destino]").forEach(mejorarDestino);
        const buscar = raiz.querySelector("[data-proyecto-activo] [data-buscar-abiertos]");
        if (!buscar) return;
        buscar.hidden = false;
        const filas = [...raiz.querySelectorAll("[data-lista-abiertos] > li")];
        buscar.querySelector("input").addEventListener("input", evento => {
            const consulta = normalizar(evento.target.value);
            filas.forEach(fila => { fila.hidden = !!consulta && !normalizar(fila.dataset.texto).includes(consulta); });
        });
    }
    // ---- Menú de proyectos: cambiar de proyecto (o cerrar uno) lo deja abierto ----
    // Cambiar de proyecto suele ser el paso previo a elegir otro ejercicio: el menú sigue abierto,
    // con «Cambiar de ejercicio» desplegado y el foco en el ejercicio. Elegir un ejercicio lo cierra.
    const sigueAbierto = (form, boton) => /^(activar|cerrar):/.test(boton?.value ?? "") || !!form.querySelector('select[name="proyecto"]');
    function reabrirMenu(menu) {
        if (!menu) return;
        menu.open = true;
        const cambio = menu.querySelector(".proyecto-activo-cambio");
        if (cambio) cambio.open = true;
        (cambio?.querySelector(".destino-ejercicio select") ?? menu.querySelector("summary"))?.focus({ preventScroll: true });
    }

    if (!document.body.hasAttribute("data-cuaderno")) {
        iniciarMenu(document);
        // Fuera del cuaderno (una herramienta con su resultado) no se recarga la página: se cambia
        // solo el menú y las acciones del aviso, que dependen del destino.
        document.addEventListener("submit", async evento => {
            const form = evento.target;
            const menu = form.closest?.("[data-proyecto-activo]");
            if (!menu || form.method !== "post" || evento.defaultPrevented) return;
            evento.preventDefault();
            const boton = evento.submitter;
            const abrir = sigueAbierto(form, boton);
            menu.setAttribute("aria-busy", "true");
            try {
                const respuesta = await fetch(form.action, { method: "POST", body: new FormData(form, boton || undefined), credentials: "same-origin" });
                const documento = new DOMParser().parseFromString(await respuesta.text(), "text/html");
                // Solo llega si no cambió nada (lo elegido ya no estaba): se dice aquí, sin salir de la página.
                document.querySelector("[data-hecho]")?.remove();
                const rechazo = documento.querySelector("[data-hecho]");
                if (rechazo) document.querySelector(".contexto-fila").after(rechazo);
                const nuevo = documento.getElementById("proyecto-activo");
                if (nuevo) {
                    nuevo.open = abrir;
                    menu.replaceWith(nuevo);
                    iniciarMenu(nuevo.parentElement);
                    if (abrir) reabrirMenu(nuevo); else nuevo.querySelector("summary")?.focus({ preventScroll: true });
                } else {
                    menu.remove();
                }
                const acciones = document.querySelector("#resolucion-aviso .resolucion-aviso-acciones");
                const otras = documento.querySelector("#resolucion-aviso .resolucion-aviso-acciones");
                // Si el número de esta ficha ya es de otra, sus acciones no sustituyen a las de la página.
                const ficha = caja => caja.querySelector('[name="ids"]')?.value;  // «número:marca»
                if (acciones && otras && ficha(acciones) === ficha(otras)) {
                    acciones.replaceWith(otras); iniciarMenu(otras);
                }
                document.dispatchEvent(new CustomEvent("cuaderno:menu"));
            } catch (error) {
                console.warn("Cuaderno: envío normal", error);
                const campos = boton?.name ? { [boton.name]: boton.value } : {};
                Object.entries(campos).forEach(([name, value]) => form.append(Object.assign(document.createElement("input"), { type: "hidden", name, value })));
                HTMLFormElement.prototype.submit.call(form);
            }
        });
        return;
    }
    const principal = document.getElementById("contenido");
    const anuncio = Object.assign(document.createElement("p"), { className: "cuaderno-anuncio", role: "status" });
    anuncio.setAttribute("aria-live", "polite");
    document.body.append(anuncio);

    // ---- Envío sin recarga con restauración del contexto ----
    const MENUS = "details.menu-panel, details.proyecto-activo, details.resolucion-agrupar";
    let ocupado = false;
    let pendiente = null;  // Contexto de la acción que abrió un diálogo de confirmación.

    function claveDetalles(detalles) {
        if (detalles.id) return detalles.id;
        const dueno = detalles.parentElement.closest("[id]");
        const hermanos = [...dueno.querySelectorAll("details")].filter(d => d.parentElement.closest("[id]") === dueno);
        return `${dueno.id}|${hermanos.indexOf(detalles)}`;
    }

    function buscarDetalles(clave) {
        if (!clave.includes("|")) return document.getElementById(clave);
        const [id, indice] = clave.split("|");
        const dueno = document.getElementById(id);
        return dueno && [...dueno.querySelectorAll("details")].filter(d => d.parentElement.closest("[id]") === dueno)[indice];
    }

    function capturar(origen, limpiar) {
        const ancla = origen?.closest?.("[data-orden], .proyecto-grupo[id], [id].hoja, [id].hoja-entrada, [id].proyecto-panel, [id]");
        const lote = principal.querySelector("[data-lote]");
        return {
            ancla: ancla?.id, alto: ancla?.getBoundingClientRect().top, desplazamiento: scrollY,
            // El menú desde el que se actuó se cierra; lo demás desplegado sigue igual.
            abiertos: [...principal.querySelectorAll("details[open]")].filter(d => !(d.matches(MENUS) && d.contains(origen))).map(claveDetalles),
            cerrado: origen?.closest?.(MENUS) ? claveDetalles(origen.closest(MENUS)) : null,
            foco: (document.activeElement?.closest("[data-clave]") || origen?.closest?.("[data-clave]"))?.dataset.clave,
            marcados: limpiar ? [] : [...principal.querySelectorAll("[data-marca-ejercicio]:checked, input[name=ids]:checked")].map(m => `${m.name}=${m.value}`),
            numeros: limpiar ? "" : lote?.elements.numeros.value,
        };
    }

    function restaurar(estado) {
        estado.abiertos.forEach(clave => { const d = buscarDetalles(clave); if (d) d.open = true; });
        principal.querySelectorAll("[data-marca-ejercicio], input[name=ids]").forEach(m => {
            m.checked = estado.marcados.includes(`${m.name}=${m.value}`);
        });
        const lote = principal.querySelector("[data-lote]");
        if (lote && estado.numeros !== undefined && !lote.querySelector("[data-confirmacion]")) lote.elements.numeros.value = estado.numeros;
        const ancla = estado.ancla && document.getElementById(estado.ancla);
        if (ancla && estado.alto !== undefined) scrollBy(0, ancla.getBoundingClientRect().top - estado.alto);
        else scrollTo(0, estado.desplazamiento);
        if (estado.soltado) {
            const soltado = principal.querySelector(`[data-orden="${estado.soltado.tabla}"][data-id="${CSS.escape(estado.soltado.id)}"]`);
            soltado?.setAttribute("data-soltado", "");
            setTimeout(() => soltado?.removeAttribute("data-soltado"), 700);
        }
        const foco = (estado.foco && principal.querySelector(`[data-clave="${CSS.escape(estado.foco)}"]`))
            || (estado.cerrado && buscarDetalles(estado.cerrado)?.querySelector("summary"));
        foco?.focus({ preventScroll: true });
    }

    function anunciar(texto) {
        if (!texto) return;
        anuncio.textContent = texto;
        anuncio.toggleAttribute("data-visible", true);
        clearTimeout(anunciar.temporizador);
        anunciar.temporizador = setTimeout(() => anuncio.removeAttribute("data-visible"), 4500);
    }

    async function enviar(form, boton, extra = {}, limpiar = false) {
        if (ocupado) return;
        const datos = new FormData(form, boton || undefined);
        Object.entries(extra).forEach(([clave, valor]) => datos.set(clave, valor));
        const estado = pendiente || capturar(boton || form, limpiar);
        ocupado = true;
        principal.setAttribute("aria-busy", "true");
        try {
            const respuesta = await fetch(form.action, { method: "POST", body: datos, credentials: "same-origin" });
            const destino = new URL(respuesta.url);
            if (destino.pathname !== location.pathname) { location.assign(respuesta.url); return; }
            const documento = new DOMParser().parseFromString(await respuesta.text(), "text/html");
            const nuevo = documento.getElementById("contenido");
            if (!nuevo) throw new Error("respuesta sin contenido");
            document.querySelector("dialog.cuaderno-dialogo")?.remove();
            principal.replaceChildren(...nuevo.childNodes);
            document.title = documento.title;
            ["hecho", "n", "ejercicio", "e"].forEach(clave => destino.searchParams.delete(clave));
            history.replaceState(null, "", destino.pathname + destino.search);
            pendiente = null;
            iniciar();
            const hecho = principal.querySelector("[data-hecho]");
            if (hecho) delete estado.soltado;  // ordenar solo responde con un mensaje si no se aplicó
            restaurar(estado);
            anunciar(hecho?.textContent || (respuesta.ok && estado.logro?.()));
            hecho?.remove();
            const confirmacion = principal.querySelector("[data-confirmacion]");
            if (confirmacion) { pendiente = estado; dialogo(confirmacion); }
            principal.dispatchEvent(new CustomEvent("cuaderno:actualizado"));
        } catch (error) {
            // Una respuesta inesperada: el envío normal (sin JavaScript) sigue funcionando.
            console.warn("Cuaderno: envío normal", error);
            const campos = { ...(boton?.name ? { [boton.name]: boton.value } : {}), ...extra };
            Object.entries(campos).forEach(([name, value]) => form.append(Object.assign(document.createElement("input"), { type: "hidden", name, value })));
            HTMLFormElement.prototype.submit.call(form);
        } finally {
            ocupado = false;
            principal.removeAttribute("aria-busy");
        }
    }

    function dialogo(formulario) {
        const ventana = document.createElement("dialog");
        ventana.className = "cuaderno-dialogo";
        ventana.setAttribute("aria-labelledby", formulario.getAttribute("aria-labelledby"));
        ventana.append(formulario);
        document.body.append(ventana);
        ventana.addEventListener("close", () => { ventana.remove(); pendiente = null; });
        formulario.querySelector("[data-cancelar]")?.addEventListener("click", evento => {
            evento.preventDefault();
            ventana.close();
        });
        ventana.showModal();
    }

    document.addEventListener("submit", async evento => {
        const form = evento.target;
        if (form.method !== "post" || evento.defaultPrevented) return;
        evento.preventDefault();
        const boton = evento.submitter;
        // getAttribute: el campo «id» de Editar tapa la propiedad form.id.
        const lote = form.matches("[data-lote], .proyecto-lote") || boton?.form?.getAttribute("id")?.endsWith("-lote");
        const menu = form.closest("[data-proyecto-activo]") && sigueAbierto(form, boton);
        await enviar(form, boton, {}, lote);
        if (menu) reabrirMenu(principal.querySelector("[data-proyecto-activo]"));
    });

    // ---- Selección de resoluciones en el cuaderno ----
    function iniciarSeleccion() {
        const form = document.getElementById("cuaderno-seleccion");
        const barra = form?.querySelector("[data-seleccion]");
        if (!form || !barra) return;
        form.setAttribute("data-mejorado", "");
        const cuenta = barra.querySelector("[data-seleccion-cuenta]");
        const marcas = () => [...form.querySelectorAll('input[name="ids"]')];
        const actualizar = () => {
            const n = marcas().filter(m => m.checked).length;
            barra.toggleAttribute("data-activa", n > 0);
            cuenta.textContent = n ? `${n} marcada${n === 1 ? "" : "s"}:` : "Marca resoluciones para añadirlas a un ejercicio o eliminarlas.";
            barra.querySelectorAll("[data-requiere-seleccion]").forEach(b => b.setAttribute("aria-disabled", String(n === 0)));
            form.querySelectorAll("[data-grupo]").forEach(grupo => {
                const propias = [...grupo.querySelectorAll('input[name="ids"]')];
                const todas = grupo.querySelector("[data-marcar-grupo]");
                if (!todas || !propias.length) return;
                const marcadas = propias.filter(m => m.checked).length;
                todas.checked = marcadas === propias.length;
                todas.indeterminate = marcadas > 0 && marcadas < propias.length;
            });
        };
        form.querySelectorAll("[data-marcar-grupo]").forEach(todas => {
            todas.hidden = !todas.closest("[data-grupo]").querySelector('input[name="ids"]');
            todas.addEventListener("change", () => {
                todas.closest("[data-grupo]").querySelectorAll('input[name="ids"]').forEach(m => { m.checked = todas.checked; });
                actualizar();
            });
        });
        form.addEventListener("change", actualizar);
        form.addEventListener("submit", evento => {
            if (evento.submitter?.hasAttribute("data-requiere-seleccion") && !marcas().some(m => m.checked)) {
                evento.preventDefault();
                cuenta.textContent = "Primero marca al menos una resolución.";
                marcas()[0]?.focus();
            }
        }, true);
        actualizar();
    }

    // ---- Organizar: vista previa de números y rangos, casillas y Mayús + clic ----
    let loteActual = null;
    let ultimaMarca = null;
    principal.addEventListener("click", evento => {
        const marca = evento.target.closest?.("[data-marca-ejercicio]");
        if (!marca || !loteActual) return;
        if (evento.shiftKey && ultimaMarca && ultimaMarca !== marca && ultimaMarca.isConnected) {
            const visibles = loteActual.marcas().filter(m => m.offsetParent !== null);
            const [a, b] = [visibles.indexOf(ultimaMarca), visibles.indexOf(marca)].sort((x, y) => x - y);
            visibles.slice(a, b + 1).forEach(m => { m.checked = marca.checked; });
        }
        ultimaMarca = marca;
        loteActual.pintar();
    });

    /* «20, 21, …, 29, 35, 3a» → «20-29, 35, 3a»: los enteros en tramos; el resto, tal cual. */
    function compactar(numeros) {
        const enteros = [...new Set(numeros.filter(n => /^\d+$/.test(n)).map(Number))].sort((a, b) => a - b);
        const tramos = [];
        enteros.forEach((n, i) => {
            if (i && n === enteros[i - 1] + 1) tramos[tramos.length - 1][1] = n;
            else tramos.push([n, n]);
        });
        const otros = numeros.filter(n => !/^\d+$/.test(n) && n !== "·");
        const partes = [...tramos.map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)), ...otros];
        return partes.length > 12 ? `${partes.slice(0, 11).join(", ")}, …` : partes.join(", ");
    }

    function iniciarLote() {
        loteActual = null;
        const form = principal.querySelector("[data-lote]");
        if (!form) return;
        const vista = form.querySelector("[data-lote-vista]");
        const aplicar = form.querySelector("[data-aplicar]");
        const operacion = form.elements.operacion;
        const marcas = () => [...principal.querySelectorAll("[data-marca-ejercicio]")];
        let porNumero = { ids: [], errores: [], avisos: [] };
        let peticion = 0;
        let temporizador;

        const elegidos = () => {
            const ids = new Set(porNumero.ids);
            marcas().forEach(m => { if (m.checked) ids.add(m.value); });
            return ids;
        };
        const pintar = () => {
            const ids = elegidos();
            principal.querySelectorAll("[data-orden=ejercicios]").forEach(f => f.toggleAttribute("data-elegido", ids.has(f.dataset.id)));
            principal.querySelectorAll("[data-mapa]").forEach(c => c.toggleAttribute("data-elegido", ids.has(c.dataset.mapa)));
            const etiquetas = [...principal.querySelectorAll("[data-orden=ejercicios][data-elegido] .ejercicio-numero")].map(n => n.textContent.trim());
            vista.replaceChildren();
            vista.classList.toggle("proyecto-organizar-error", porNumero.errores.length > 0);
            if (porNumero.errores.length) {
                vista.textContent = porNumero.errores.join(" ");
            } else if (ids.size) {
                const fuera = ids.size - etiquetas.length;
                const lista = compactar(etiquetas);
                vista.textContent = `${ids.size} ejercicio${ids.size === 1 ? "" : "s"}${lista ? `: ${lista}` : ""}${fuera > 0 ? ` (${fuera} oculto${fuera === 1 ? "" : "s"} por la vista)` : ""}.`;
                if (porNumero.avisos.length) vista.append(Object.assign(document.createElement("span"), { className: "proyecto-organizar-aviso", textContent: ` ${porNumero.avisos.join(" ")}` }));
            } else {
                vista.textContent = "Escribe números o rangos, o marca ejercicios en la lista (Mayús + clic marca un tramo).";
            }
            aplicar.textContent = ids.size && !porNumero.errores.length ? `Aplicar a ${ids.size}` : "Aplicar";
            const resumen = principal.querySelector("[data-lote-resumen]");
            if (resumen) resumen.textContent = ids.size ? ` · ${ids.size} elegido${ids.size === 1 ? "" : "s"}` : "";
            aplicar.setAttribute("aria-disabled", String(!ids.size || porNumero.errores.length > 0));
        };
        const consultar = async () => {
            const texto = form.elements.numeros.value.trim();
            const numero = ++peticion;
            if (!texto) { porNumero = { ids: [], errores: [], avisos: [] }; pintar(); return; }
            try {
                const respuesta = await fetch(`${form.dataset.seleccionUrl}?${new URLSearchParams({ numeros: texto })}`, { credentials: "same-origin" });
                const datos = await respuesta.json();
                if (numero === peticion) { porNumero = datos; pintar(); }
            } catch { /* Sin vista previa: Aplicar la mostrará antes de cambiar nada. */ }
        };
        form.elements.numeros.addEventListener("input", () => { clearTimeout(temporizador); temporizador = setTimeout(consultar, 180); });
        loteActual = { marcas, pintar };
        form.addEventListener("submit", evento => {
            if (aplicar.getAttribute("aria-disabled") === "true") {
                evento.preventDefault();
                evento.stopImmediatePropagation();
                vista.textContent = porNumero.errores.length ? porNumero.errores.join(" ") : "Primero elige ejercicios: escribe números como 3-22 o márcalos en la lista.";
                form.elements.numeros.focus();
                return;
            }
            // La vista previa ya está a la vista; eliminar se confirma siempre en un diálogo.
            form.querySelector("[data-confirmado]").value = operacion.value === "eliminar" ? "" : "1";
            form.querySelector("[data-vistos]").value = [...elegidos()].join(" ");
        }, true);
        if (form.elements.numeros.value.trim()) consultar(); else pintar();
    }

    // ---- Formularios auxiliares: envío al elegir (los campos condicionales los muestra el CSS) ----
    function iniciarFormularios() {
        principal.querySelectorAll("[data-sin-js]").forEach(b => { b.hidden = true; });
        principal.querySelectorAll("form[data-autoenviar]").forEach(form => {
            form.addEventListener("change", () => form.requestSubmit());
        });
    }

    // ---- Ordenar: arrastrar o mover con el teclado ----
    function hermanos(elemento) {
        return [...elemento.parentElement.children].filter(h => h.dataset.orden === elemento.dataset.orden && !h.hidden);
    }

    // Qué se anuncia al ordenar, leído en la página que devolvió el cuaderno: mientras tanto, otra ventana
    // pudo cambiar la lista. Si el elemento ya no está en ella, no hay movimiento que confirmar.
    function movimiento(tabla, id, alFinal) {
        const elemento = principal.querySelector(`[data-orden="${tabla}"][data-id="${CSS.escape(id)}"]`);
        if (!elemento) return "";
        const lista = hermanos(elemento);
        // Un filtro oculta ejercicios: su posición entre todos los de la sección es la de Editar.
        const campo = tabla === "ejercicios" && elemento.querySelector('[name="posicion"]');
        const [posicion, total] = campo ? [campo.value, campo.max] : [lista.indexOf(elemento) + 1, lista.length];
        const seccion = alFinal && posicion === total && elemento.closest(".proyecto-grupo").querySelector("[data-titulo-grupo]");
        return seccion ? `Movido al final de «${seccion.textContent.trim()}».` : `Movido a la posición ${posicion} de ${total}.`;
    }

    // «lista» es donde estaba al empezar a moverlo: al arrastrar, su padre ya es la lista donde queda.
    function colocar(elemento, opciones, lista = elemento.parentElement) {
        const form = document.getElementById("op");
        const datos = { accion: "colocar", tabla: elemento.dataset.orden, id: elemento.dataset.id };
        // La lista donde queda y la suya: si otra ventana se llevó al vecino o al propio ejercicio, no se coloca en otra.
        if (datos.tabla === "ejercicios") Object.assign(datos, { seccion: elemento.parentElement.dataset.seccion, lista: lista.dataset.seccion });
        const siguiente = elemento.nextElementSibling?.closest(`[data-orden="${elemento.dataset.orden}"]`);
        const anterior = elemento.previousElementSibling?.closest(`[data-orden="${elemento.dataset.orden}"]`);
        if (opciones) Object.assign(datos, opciones);
        else if (siguiente) datos.antes = siguiente.dataset.id;
        else if (anterior) datos.despues = anterior.dataset.id;
        pendiente = null;
        const estado = capturar(elemento.querySelector("[data-asa]"));
        estado.foco = `asa-${datos.tabla}-${datos.id}`;
        // Al arrastrar entre los demás (sin ``opciones``) el resultado está a la vista y no se anuncia.
        estado.logro = opciones && (() => movimiento(datos.tabla, datos.id, "seccion" in opciones));
        anuncio.textContent = "";  // el del movimiento anterior no vale para este
        anuncio.removeAttribute("data-visible");
        estado.soltado = { tabla: datos.tabla, id: datos.id };
        pendiente = estado;
        enviar(form, null, datos);
    }

    function iniciarAsas() {
        principal.querySelectorAll("[data-asa]").forEach(asa => {
            asa.hidden = false;
            asa.dataset.clave = `asa-${asa.dataset.asa}-${asa.dataset.id}`;
        });
    }

    principal.addEventListener("keydown", evento => {
        const asa = evento.target.closest?.("[data-asa]");
        if (!asa || !["ArrowUp", "ArrowDown", "Home", "End"].includes(evento.key)) return;
        evento.preventDefault();
        const elemento = asa.closest("[data-orden]");
        const lista = hermanos(elemento);
        const actual = lista.indexOf(elemento);
        const destino = { ArrowUp: actual - 1, ArrowDown: actual + 1, Home: 0, End: lista.length - 1 }[evento.key];
        if (destino < 0 || destino >= lista.length || destino === actual) return;
        const vecino = lista[destino];
        colocar(elemento, destino < actual ? { antes: vecino.dataset.id } : { despues: vecino.dataset.id });
    });

    // FLIP: se miden los vecinos antes y después de mover el elemento en el DOM y se anima la
    // diferencia (Web Animations). La posición real cambia al instante: el arrastre no espera.
    const sinMovimiento = matchMedia("(prefers-reduced-motion: reduce)");
    function conFlip(elemento, mover) {
        if (sinMovimiento.matches) { mover(); return; }
        const vecinos = [...elemento.parentElement.parentElement.querySelectorAll(`[data-orden="${elemento.dataset.orden}"]`)].filter(v => v !== elemento);
        const antes = new Map(vecinos.map(v => [v, v.getBoundingClientRect().top]));
        mover();
        vecinos.forEach(v => {
            const delta = antes.get(v) - v.getBoundingClientRect().top;
            if (Math.abs(delta) > 1) v.animate([{ transform: `translateY(${delta}px)` }, { transform: "none" }], { duration: 160, easing: "cubic-bezier(.2,.7,.3,1)" });
        });
    }

    // Arrastrar con el puntero. Los oyentes van en el documento, no en el asa: al reordenar en vivo,
    // mover el elemento en el DOM libera la captura del puntero (lostpointercapture) y, con oyentes
    // en el asa, pointermove y pointerup dejaban de llegar: el arrastre quedaba colgado.
    function bordeSuperior() {
        // La cabecera y la barra Organizar fijas tapan el borde de la ventana: el desplazamiento
        // automático empieza bajo ellas.
        return Math.max(0, ...[...document.querySelectorAll(".app-header, [data-organizar]")]
            .filter(e => ["sticky", "fixed"].includes(getComputedStyle(e).position))
            .map(e => e.getBoundingClientRect().bottom));
    }

    principal.addEventListener("pointerdown", evento => {
        const asa = evento.target.closest?.("[data-asa]");
        if (!asa || evento.button !== 0 || ocupado || !evento.isPrimary) return;
        evento.preventDefault();  // sin selección de texto ni arrastre nativo
        asa.focus({ preventScroll: true });
        const elemento = asa.closest("[data-orden]");
        const tabla = elemento.dataset.orden;
        const origen = { padre: elemento.parentElement, siguiente: elemento.nextSibling };
        const puntero = evento.pointerId;
        const inicio = evento.clientY;
        let arrastrando = false;
        let ultimaY = evento.clientY;
        let ultimaX = evento.clientX;
        let cuadro = 0;
        let plegada = null;  // sección contraída bajo el puntero: soltar ahí lleva al final de ella

        const permitido = lista => tabla === "ejercicios" ? lista.matches('[data-orden-lista="ejercicios"]')
            : tabla === "referencias" ? lista === origen.padre : lista.matches("[data-orden-raiz]");
        const marcarPlegada = grupo => {
            if (plegada !== grupo) plegada?.removeAttribute("data-soltar-aqui");
            plegada = grupo;
            grupo?.setAttribute("data-soltar-aqui", "");
        };
        const ubicar = () => {
            const debajo = document.elementFromPoint(ultimaX, ultimaY);
            if (!debajo) return;
            const grupo = debajo.closest(".proyecto-grupo[data-plegada]");
            if (tabla === "ejercicios" && grupo && !grupo.contains(elemento)) { marcarPlegada(grupo); return; }
            marcarPlegada(null);
            const objetivo = debajo.closest(`[data-orden="${tabla}"]`);
            if (objetivo && objetivo !== elemento && !objetivo.contains(elemento) && permitido(objetivo.parentElement)) {
                const caja = objetivo.getBoundingClientRect();
                const antes = ultimaY < caja.top + caja.height / 2;
                const referencia = antes ? objetivo : objetivo.nextSibling;
                if (referencia !== elemento && elemento.nextSibling !== referencia) conFlip(elemento, () => objetivo.parentElement.insertBefore(elemento, referencia));
                return;
            }
            const lista = tabla === "ejercicios" && debajo.closest(".proyecto-grupo")?.querySelector('[data-orden-lista="ejercicios"]');
            // Una sección vacía (desplegada) recibe el ejercicio aunque no tenga renglones.
            if (lista && permitido(lista) && !lista.contains(elemento) && !lista.querySelector('[data-orden="ejercicios"]')) conFlip(elemento, () => lista.append(elemento));
        };
        const desplazar = () => {
            const margen = 60;
            const arriba = bordeSuperior() + margen;
            const cerca = ultimaY < arriba ? -(arriba - ultimaY) : ultimaY > innerHeight - margen ? ultimaY - innerHeight + margen : 0;
            const velocidad = Math.sign(cerca) * Math.min(22, 2 + 20 * (Math.min(Math.abs(cerca), margen) / margen) ** 2);
            if (velocidad) { scrollBy(0, velocidad); ubicar(); }
            cuadro = requestAnimationFrame(desplazar);
        };
        const mover = e => {
            if (e.pointerId !== puntero) return;
            ultimaY = e.clientY;
            ultimaX = e.clientX;
            if (!arrastrando && Math.abs(ultimaY - inicio) < 5) return;
            if (!arrastrando) {
                arrastrando = true;
                elemento.setAttribute("data-arrastrando", "");
                principal.setAttribute("data-arrastre", tabla);
                cuadro = requestAnimationFrame(desplazar);
            }
            ubicar();
        };
        const terminar = cancelar => {
            document.removeEventListener("pointermove", mover);
            document.removeEventListener("pointerup", soltar);
            document.removeEventListener("pointercancel", anular);
            document.removeEventListener("keydown", escape);
            cancelAnimationFrame(cuadro);
            elemento.removeAttribute("data-arrastrando");
            principal.removeAttribute("data-arrastre");
            const destinoPlegado = plegada;
            marcarPlegada(null);
            const cambio = elemento.parentElement !== origen.padre || elemento.nextSibling !== origen.siguiente;
            if (cancelar || !arrastrando || destinoPlegado) {
                if (cambio) origen.padre.insertBefore(elemento, origen.siguiente);
                if (!cancelar && arrastrando && destinoPlegado) {
                    colocar(elemento, { seccion: destinoPlegado.querySelector("[data-orden-lista=ejercicios]").dataset.seccion });
                }
                return;
            }
            if (cambio) colocar(elemento, undefined, origen.padre);
        };
        const soltar = e => { if (e.pointerId === puntero) terminar(false); };
        const anular = e => { if (e.pointerId === puntero) terminar(true); };
        const escape = e => { if (e.key === "Escape") terminar(true); };
        document.addEventListener("pointermove", mover);
        document.addEventListener("pointerup", soltar);
        document.addEventListener("pointercancel", anular);
        document.addEventListener("keydown", escape);
    });

    // ---- Secciones y resoluciones plegables; mapa que lleva al ejercicio ----
    // Plegar es solo vista: no cambia el documento. El estado se guarda por proyecto en este
    // navegador y se conserva entre acciones y al volver al proyecto.
    const clavePlegado = () => `pygebra-cuaderno-plegado-${principal.querySelector("[data-proyecto]")?.dataset.proyecto}`;
    function leerPlegado() {
        try { return JSON.parse(localStorage.getItem(clavePlegado())) || {}; } catch { return {}; }
    }
    function guardarPlegado() {
        if (!principal.querySelector("[data-proyecto]")) return;
        const estado = {
            s: [...principal.querySelectorAll(".proyecto-grupo[data-plegada]")].map(g => g.dataset.grupoClave),
            e: [...principal.querySelectorAll("details.ejercicio-detalle[open]")].map(d => d.closest("[data-orden=ejercicios]").dataset.id),
            organizar: principal.querySelector("[data-organizar]")?.open ?? true,
        };
        try { localStorage.setItem(clavePlegado(), JSON.stringify(estado)); } catch { /* sin almacenamiento: solo esta vista */ }
    }
    function plegarGrupo(grupo, plegar) {
        const boton = grupo?.querySelector("[data-plegar]");
        if (!boton) return;
        document.getElementById(boton.getAttribute("aria-controls")).hidden = plegar;
        grupo.toggleAttribute("data-plegada", plegar);
        boton.setAttribute("aria-expanded", String(!plegar));
    }
    function iniciarPlegables() {
        if (!principal.querySelector("[data-proyecto]")) return;
        const estado = leerPlegado();
        principal.querySelectorAll("[data-plegar]").forEach(boton => {
            boton.hidden = false;
            const grupo = boton.closest(".proyecto-grupo");
            plegarGrupo(grupo, (estado.s ?? []).includes(grupo.dataset.grupoClave));
        });
        principal.querySelectorAll("details.ejercicio-detalle").forEach(detalle => {
            if ((estado.e ?? []).includes(detalle.closest("[data-orden=ejercicios]").dataset.id)) detalle.open = true;
        });
        principal.querySelector("[data-plegar-todo-grupo]")?.removeAttribute("hidden");
        const organizar = principal.querySelector("[data-organizar]");
        // Abierta salvo que se haya plegado (sin JavaScript empieza plegada: ningún <details> abre solo).
        if (organizar) organizar.open = estado.organizar !== false;
    }
    function localizar(fila) {
        const grupo = fila.closest(".proyecto-grupo");
        if (grupo?.hasAttribute("data-plegada")) { plegarGrupo(grupo, false); guardarPlegado(); }
        history.replaceState(null, "", `${location.pathname}${location.search}#${fila.id}`);
        fila.scrollIntoView({ block: "center" });
        fila.setAttribute("data-resaltado", "");
        setTimeout(() => fila.removeAttribute("data-resaltado"), 1800);
    }
    principal.addEventListener("click", evento => {
        const boton = evento.target.closest?.("[data-plegar]") || evento.target.closest?.("[data-titulo-grupo]")?.closest(".proyecto-grupo")?.querySelector("[data-plegar]:not([hidden])");
        if (boton) {
            const grupo = boton.closest(".proyecto-grupo");
            plegarGrupo(grupo, !grupo.hasAttribute("data-plegada"));
            guardarPlegado();
            return;
        }
        const todo = evento.target.closest?.("[data-plegar-todo]");
        if (todo) {
            const abrir = todo.dataset.plegarTodo === "abrir";
            principal.querySelectorAll(".proyecto-grupo").forEach(g => plegarGrupo(g, !abrir));
            principal.querySelectorAll("details.ejercicio-detalle").forEach(d => { d.open = abrir; });
            guardarPlegado();
            anunciar(abrir ? "Todo desplegado." : "Todo contraído.");
            return;
        }
        const enlace = evento.target.closest?.('a[href^="#ejercicio-"]');
        const fila = enlace && document.getElementById(enlace.getAttribute("href").slice(1));
        if (fila) { evento.preventDefault(); localizar(fila); }
    });
    // «toggle» no burbujea: se escucha en captura para recordar resoluciones y Organizar abiertos.
    principal.addEventListener("toggle", evento => {
        if (evento.target.matches?.("details.ejercicio-detalle, [data-organizar]")) guardarPlegado();
    }, true);

    function iniciar() {
        iniciarMenu(principal);
        document.querySelectorAll("dialog [data-destino]").forEach(mejorarDestino);
        iniciarPlegables();
        iniciarSeleccion();
        iniciarLote();
        iniciarFormularios();
        iniciarAsas();
    }
    iniciar();
    const hecho = principal.querySelector("[data-hecho]");
    if (hecho) { anunciar(hecho.textContent); hecho.remove(); }
    const confirmacion = principal.querySelector("[data-confirmacion]");
    if (confirmacion) dialogo(confirmacion);
    const pedida = location.hash.startsWith("#ejercicio-") && document.getElementById(location.hash.slice(1));
    if (pedida) localizar(pedida);
})();
