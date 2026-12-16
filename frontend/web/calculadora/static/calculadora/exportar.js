// Exportar PDF (views_exportacion, docs/exportacion.md). Cada cambio de opciones recompone en segundo plano;
// el visor muestra el PDF real y solo cambia cuando el nuevo está listo. Guardar (escritorio) o Descargar
// usan los mismos bytes que se ven. Sin este archivo, el formulario funciona igual recargando la página.
(() => {
    const raiz = document.querySelector("[data-exportar]");
    const form = raiz?.querySelector("[data-exportar-form]");
    if (!raiz || !form) return;

    const $ = (selector) => raiz.querySelector(selector);
    const lienzo = $("[data-exportar-lienzo]");
    const visor = $("[data-exportar-pdf]");
    const capa = $("[data-exportar-componiendo]");
    const mensaje = $("[data-exportar-mensaje]");
    const progreso = $("[data-exportar-progreso]");
    const botonCancelar = $("[data-exportar-cancelar]");
    const estado = $("[data-exportar-estado]");
    const avisos = $("[data-exportar-avisos]");
    const guardar = $("[data-exportar-guardar]");
    const descargar = $("[data-exportar-descargar]");
    const resumen = $("[data-exportar-resumen]");
    const escritorio = raiz.dataset.escritorio === "1";
    const token = document.querySelector("[data-exportar-token] [name=csrfmiddlewaretoken]")?.value || "";
    let actual = null;        // el trabajo cuya respuesta se espera
    let listo = null;         // el último trabajo listo (lo que muestra el visor)
    let espera = null;
    let pedido = 0;

    raiz.querySelectorAll("[data-sin-js]").forEach((el) => { el.hidden = true; });
    if (!lienzo || !visor) return;

    const tamano = (bytes) => bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1).replace(".", ",")} MB`
        : `${Math.max(1, Math.round(bytes / 1024))} KB`;

    const post = (url, datos = new FormData()) => {
        datos.set("csrfmiddlewaretoken", token);
        return fetch(url, { method: "POST", body: datos, headers: { "X-CSRFToken": token }, credentials: "same-origin" });
    };

    function avisar(clase, titulo, cuerpo, acciones = []) {
        avisos.querySelectorAll("[data-exportar-temporal]").forEach((n) => n.remove());
        const caja = document.createElement("section");
        caja.className = `confirmation ${clase}`;
        caja.dataset.exportarTemporal = "";
        caja.setAttribute("role", clase.includes("problema") ? "alert" : "status");
        const contenido = document.createElement("div");
        contenido.className = "confirmation-body";
        const h = document.createElement("h2");
        h.className = "confirmation-title";
        h.textContent = titulo;
        contenido.append(h);
        for (const linea of cuerpo) {
            const p = document.createElement("p");
            if (typeof linea === "string") p.textContent = linea; else p.append(linea);
            contenido.append(p);
        }
        if (acciones.length) {
            const fila = document.createElement("div");
            fila.className = "confirmation-actions";
            fila.append(...acciones);
            contenido.append(fila);
        }
        caja.append(contenido);
        avisos.prepend(caja);
        return caja;
    }

    const boton = (texto, accion, primario = false) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = `btn ${primario ? "btn-primary" : "btn-secondary"} btn-compacto`;
        b.textContent = texto;
        b.addEventListener("click", accion);
        return b;
    };

    function antesDeGuardar(lista) {
        avisos.querySelector("[data-exportar-antes]")?.remove();
        if (!lista?.length) return;
        const caja = document.createElement("section");
        caja.className = "confirmation exportar-antes";
        caja.dataset.exportarAntes = "";
        const cuerpo = document.createElement("div");
        cuerpo.className = "confirmation-body";
        const h = document.createElement("h2");
        h.className = "confirmation-title";
        h.textContent = "Antes de guardar";
        const ul = document.createElement("ul");
        ul.className = "exportar-lista-avisos";
        for (const texto of lista) {
            const li = document.createElement("li");
            li.textContent = texto;
            ul.append(li);
        }
        const nota = document.createElement("p");
        nota.className = "field-help";
        nota.textContent = "El documento lo dice en cada lugar, tal como se calculó.";
        cuerpo.append(h, ul, nota);
        caja.append(cuerpo);
        avisos.append(caja);
    }

    function permitirGuardar(si) {
        if (guardar) guardar.disabled = !si;
        if (descargar) {
            if (si && listo) { descargar.href = listo.descarga; descargar.removeAttribute("aria-disabled"); }
            else { descargar.removeAttribute("href"); descargar.setAttribute("aria-disabled", "true"); }
        }
    }

    function componiendo(texto) {
        capa.hidden = false;
        if (progreso) progreso.hidden = false;
        botonCancelar.hidden = false;
        mensaje.textContent = texto;
        lienzo.dataset.componiendo = "";
        estado.innerHTML = "<strong>Vista previa</strong> · componiendo…";
        permitirGuardar(false);
    }

    function mostrar(trabajo) {
        listo = trabajo;
        delete lienzo.dataset.componiendo;
        capa.hidden = true;
        botonCancelar.hidden = true;
        if (progreso) progreso.hidden = true;
        visor.hidden = false;
        const destino = `${trabajo.pdf}#view=FitH`;
        if (visor.getAttribute("src") !== destino) visor.setAttribute("src", destino);
        raiz.dataset.trabajo = trabajo.huella;
        const paginas = `${trabajo.paginas} página${trabajo.paginas === 1 ? "" : "s"}`;
        estado.innerHTML = "";
        const fuerte = document.createElement("strong");
        fuerte.textContent = "Vista previa";
        estado.append(fuerte, ` · ${paginas} · ${tamano(trabajo.bytes)}`);
        antesDeGuardar(trabajo.avisos);
        permitirGuardar(true);
    }

    function detenido(texto) {
        delete lienzo.dataset.componiendo;
        botonCancelar.hidden = true;
        if (progreso) progreso.hidden = true;
        if (listo) {
            // Sigue a la vista el último documento completo; se avisa de que no corresponde a las opciones.
            capa.hidden = true;
            estado.innerHTML = "<strong>Vista previa</strong> · de las opciones anteriores";
        } else {
            capa.hidden = false;
            mensaje.textContent = texto;
        }
    }

    async function seguir(trabajo, numero) {
        while (numero === pedido && trabajo.estado === "componiendo") {
            await new Promise((r) => setTimeout(r, 250));
            if (numero !== pedido) return;
            const respuesta = await fetch(trabajo.estado_url, { credentials: "same-origin" });
            if (!respuesta.ok) { trabajo = { ...trabajo, estado: "error", error: "El documento dejó de estar disponible." }; break; }
            trabajo = { ...trabajo, ...(await respuesta.json()) };
        }
        if (numero !== pedido) return;
        actual = null;
        if (trabajo.estado === "listo") { avisos.querySelectorAll("[data-exportar-temporal]").forEach((n) => n.remove()); mostrar(trabajo); }
        else if (trabajo.estado === "cancelado") detenido("Composición cancelada. Cambia una opción o pulsa «Componer de nuevo».");
        else {
            detenido("No se pudo componer el documento.");
            const detalle = document.createElement("details");
            detalle.className = "exportar-detalle";
            detalle.innerHTML = "<summary>Detalle técnico</summary><pre></pre>";
            detalle.querySelector("pre").textContent = trabajo.error || "";
            avisar("exportar-problema", "No se pudo componer el documento",
                trabajo.motivo ? [trabajo.motivo] : ["Nada se guardó y el cuaderno sigue intacto.", detalle],
                trabajo.motivo ? [] : [boton("Reintentar", componer)]);
        }
    }

    async function componer() {
        const numero = ++pedido;
        componiendo(listo ? "Actualizando la vista previa…" : "Componiendo el documento…");
        const datos = new FormData(form);
        let respuesta;
        try {
            respuesta = await post(raiz.dataset.componer, datos);
        } catch {
            if (numero === pedido) { detenido("No se pudo contactar con PyGebra."); }
            return;
        }
        if (numero !== pedido) return;
        const trabajo = await respuesta.json().catch(() => ({ estado: "error", error: `HTTP ${respuesta.status}` }));
        actual = trabajo;
        if (trabajo.estado === "invalido") { detenido("Revisa las opciones: alguna no es válida."); return; }
        seguir(trabajo, numero);
    }

    function pedirComposicion() {
        clearTimeout(espera);
        espera = setTimeout(componer, 350);
    }

    function actualizarResumen() {
        if (!resumen) return;
        const diseno = form.querySelector("[name=diseno]:checked")?.closest("label")?.textContent.trim() || "";
        const papel = form.querySelector("[name=papel]:checked")?.closest("label")?.textContent.trim() || "";
        resumen.textContent = [diseno, papel].filter(Boolean).join(" · ");
    }

    form.addEventListener("input", (evento) => {
        if (evento.target.matches("input[type=text], input:not([type])")) pedirComposicion();
    });
    form.addEventListener("change", (evento) => {
        actualizarResumen();
        if (!evento.target.matches("input[type=text], input:not([type])")) pedirComposicion();
    });
    form.addEventListener("submit", (evento) => { evento.preventDefault(); componer(); });

    botonCancelar.addEventListener("click", async () => {
        const trabajo = actual;
        pedido++;  // ninguna respuesta pendiente cambia ya la vista
        detenido("Composición cancelada. Cambia una opción o pulsa «Componer de nuevo».");
        if (!listo) {
            const otra = boton("Componer de nuevo", componer, true);
            capa.querySelector("[data-exportar-otra]")?.remove();
            otra.dataset.exportarOtra = "";
            capa.append(otra);
        }
        if (trabajo?.cancelar) await post(trabajo.cancelar).catch(() => {});
    });

    async function guardarComo() {
        if (!listo) return;
        guardar.disabled = true;
        let resultado;
        try {
            resultado = await (await post(listo.guardar)).json();
        } catch {
            resultado = { estado: "error", error: "No se pudo contactar con PyGebra." };
        }
        guardar.disabled = false;
        if (resultado.estado === "guardado") {
            const ruta = document.createElement("span");
            ruta.className = "exportar-guardado-ruta";
            ruta.textContent = resultado.ruta;
            const indice = new FormData();
            indice.set("indice", String(resultado.indice));
            const base = listo.guardar.replace(/guardar\/$/, "");
            avisar("exportar-guardado", "PDF guardado", [ruta, `${resultado.paginas} páginas · ${tamano(resultado.bytes)} · el mismo documento de la vista previa.`],
                [boton("Abrir", () => post(`${base}abrir/`, indice), true), boton("Mostrar en la carpeta", () => post(`${base}carpeta/`, indice))]);
        } else if (resultado.estado === "cancelado") {
            avisar("exportar-nota", "No se guardó", ["Cerraste la ventana de destino sin elegir un archivo. La vista previa sigue lista."]);
        } else {
            avisar("exportar-problema", "No se pudo guardar", [resultado.error || "Error desconocido."], [boton("Elegir otra ubicación…", guardarComo, true)]);
        }
    }

    guardar?.addEventListener("click", guardarComo);
    if (raiz.dataset.trabajo && !visor.hidden) {
        // La página llegó con un PDF ya compuesto (ruta sin JavaScript): se adopta como vista previa.
        fetch(`${raiz.dataset.componer.replace(/componer\/$/, "")}${raiz.dataset.trabajo}/`, { credentials: "same-origin" })
            .then((r) => (r.ok ? r.json() : null)).then((t) => { if (t?.estado === "listo") mostrar(t); });
    } else if (!$("[data-exportar-vacio]")) {
        componer();
    }
})();
