/* Ayudas de la tabla de frecuencias: números de línea, recuento, fichas para ordenar y borrador de la
   interpretación, y vista inmediata de los colores de la gráfica. Nada de esto es necesario para
   calcular ni para guardar. */
(() => {
    "use strict";
    const datos = document.querySelector("#id_datos");
    if (datos) {
        const numeros = document.querySelector("[data-numeros]");
        const recuento = document.querySelector("[data-recuento]");
        const fichas = document.querySelector("[data-fichas]");
        const escala = document.querySelector("#id_escala");
        const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
        // Como normalizar_etiqueta en el servidor. Los espacios de los dos lenguajes no coinciden: aquí \s
        // no incluye U+001C a U+001F ni U+0085, y sí incluye U+FEFF.
        const borde = /[\s\x1c-\x1f\x85\u200b]/;
        // Puntos de código que el Python del servidor no tiene asignados, en pares «salto longitud» hexadecimales
        // (sin_asignar() en forms_estadistica.py). Un navegador con un Unicode más nuevo podría componerlos o
        // reordenarlos y el servidor no, así que NFC no los toca. Sin la lista entera no se normaliza nada.
        const barreras = (dato = "") => {
            if (!/^[0-9a-f]+( [0-9a-f]+)*$/.test(dato)) return null;
            const cifras = dato.split(" ").map(cifra => parseInt(cifra, 16));
            let punto = 0, clase = "";
            for (let i = 0; i < cifras.length; i += 2) {
                const inicio = punto += cifras[i];
                clase += `\\u{${inicio.toString(16)}}-\\u{${(punto += cifras[i + 1]).toString(16)}}`;
            }
            // U+10FFFF no se asignará nunca: una lista entera termina justo ahí.
            return punto === 0x10ffff ? new RegExp(`([${clase}]+)`, "u") : null;
        };
        const sinAsignar = barreras(datos.dataset.sinAsignar);
        if (!sinAsignar) {
            const aviso = document.createElement("span");
            aviso.className = "field-help";
            aviso.textContent = "No se pueden proponer las categorías. Escribe el orden a mano, una por línea.";
            fichas.setAttribute("role", "status");
            fichas.replaceChildren(aviso);
        }
        const etiqueta = linea => {
            let inicio = 0, fin = linea.length;
            while (inicio < fin && borde.test(linea[inicio])) inicio += 1;
            while (fin > inicio && borde.test(linea[fin - 1])) fin -= 1;
            const limpia = linea.slice(inicio, fin);
            // El servidor cuenta caracteres, no unidades UTF-16, y rechaza lo que pasa de 4000.
            if (!sinAsignar || [...limpia].length > 4000) return limpia;
            // Las posiciones impares del corte son las que no se conocen: NFC no las toca ni las cruza.
            return limpia.split(sinAsignar).map((parte, i) => i % 2 ? parte : parte.normalize("NFC")).join("");
        };
        // La misma lectura que el servidor: el último salto termina la línea, no añade otra vacía.
        const celdas = texto => {
            const lineas = texto.split("\n");
            if (lineas.at(-1) === "") lineas.pop();
            return lineas.map(etiqueta);
        };
        const desplazar = () => { numeros.scrollTop = datos.scrollTop; };
        function ordenar(valores) {
            // Sin la lista no se sabe qué junta el servidor: mejor no proponer un orden que rechace.
            if (!sinAsignar) {
                fichas.hidden = !valores.some(Boolean);
                return;
            }
            const puestos = new Set(celdas(escala.value));
            const faltan = [...new Set(valores)].filter(valor => valor && !puestos.has(valor));
            fichas.replaceChildren();
            // Con decenas de valores distintos no es una escala: las fichas estorbarían.
            fichas.hidden = !faltan.length || faltan.length > 20;
            if (fichas.hidden) return;
            const titulo = document.createElement("span");
            titulo.className = "plantillas-titulo";
            titulo.textContent = "Añadir en orden";
            fichas.append(titulo, ...faltan.map(valor => {
                const ficha = document.createElement("button");
                ficha.type = "button";
                ficha.className = "estadistica-ficha";
                ficha.textContent = valor;
                ficha.addEventListener("click", () => {
                    const previo = celdas(escala.value).filter(Boolean);
                    escala.value = [...previo, valor].join("\n");
                    escala.dispatchEvent(new Event("input", { bubbles: true }));
                    (fichas.querySelector("button") || escala).focus();
                });
                return ficha;
            }));
        }
        function actualizar() {
            const lista = celdas(datos.value);
            const blancos = lista.filter(celda => !celda).length;
            numeros.hidden = recuento.hidden = !lista.length;
            numeros.textContent = lista.map((_, i) => i + 1).join("\n") + "\n\n";
            recuento.textContent = plural(lista.length, "observación", "observaciones") +
                (blancos ? `, ${plural(blancos, "en blanco (dato ausente)", "en blanco (datos ausentes)")}` : "");
            ordenar(lista);
            desplazar();
        }
        datos.addEventListener("input", actualizar);
        datos.addEventListener("scroll", desplazar);
        escala.addEventListener("input", () => ordenar(celdas(datos.value)));
        window.addEventListener("pageshow", actualizar);
        actualizar();
    }

    // Colores: se pintan al elegirlos, sin volver a contar, y se guardan con la tabla. La regla es la de
    // apariencia_grafica.colores; las paletas llegan del servidor en cada opción.
    const colores = document.querySelector("[data-colores]");
    if (colores) {
        // Los controles viven junto a la gráfica y pertenecen al formulario de la interpretación.
        const hoja = document.querySelector("#form-interpretacion");
        const campo = nombre => hoja.elements.namedItem(nombre);
        const barras = [...document.querySelectorAll("#resultado .estadistica-barra")];
        const estado = colores.querySelector("[data-colores-estado]");
        const hex = css => "#" + css.match(/\d+/g).slice(0, 3).map(n => Number(n).toString(16).padStart(2, "0")).join("");
        let cola = Promise.resolve();
        let pendientes = 0;
        let fallo = "";
        colores.querySelector("[data-aplicar]").hidden = true;

        function pintar() {
            const paleta = campo("paleta").value;
            const secuencia = colores.querySelector('[name="paleta"]:checked').dataset.muestras.split(" ");
            const porCategoria = campo("modo").value === "categorias";
            const unico = campo("propio_unico").value || (paleta === "pygebra" ? "" : secuencia[0]);
            // Con el color original, el selector enseña el que el tema está dando a la barra.
            const sincronizar = (nombre, color) => { campo(`color_${nombre}`).value = campo(`antes_${nombre}`).value = color; };
            barras.forEach((barra, i) => {
                const propio = campo(`propio_${i}`).value;
                const color = propio || (porCategoria ? secuencia[i % secuencia.length] : unico);
                if (color) barra.style.setProperty("--color-barra", color);
                else barra.style.removeProperty("--color-barra");
                sincronizar(i, color || hex(getComputedStyle(barra).backgroundColor));
                colores.querySelector(`[name="quitar"][value="${i}"]`).hidden = !propio;
            });
            campo("antes_paleta").value = paleta;
            colores.querySelector('[name="quitar"][value="unico"]').hidden = !campo("propio_unico").value;
            const brand = getComputedStyle(colores).getPropertyValue("--color-brand").trim();
            sincronizar("unico", unico || (brand.startsWith("#") && brand.length === 7 ? brand : "#1a6560"));
        }
        function guardar() {
            const envio = new FormData(hoja);
            envio.set("aplicar", "1");
            estado.textContent = "Guardando…";
            pendientes += 1;
            // En fila: dos cambios seguidos no pueden llegar al cuaderno en orden contrario.
            const turno = cola = cola.then(async () => {
                let error = "";
                try {
                    const respuesta = await fetch(hoja.getAttribute("action"), {
                        method: "POST", body: envio, headers: { "X-Requested-With": "fetch" }, keepalive: true });
                    if (!respuesta.ok) error = respuesta.status === 409 ? await respuesta.text() : "El servidor no respondió.";
                } catch { error = "No hay conexión con PyGebra."; }
                pendientes -= 1;
                if (turno !== cola) return;
                fallo = error;
                estado.textContent = error ? `Los colores se ven, pero no se guardaron. ${error}` : "Colores guardados con esta tabla.";
                colores.querySelector("[data-aplicar]").hidden = !error;
            });
        }
        colores.addEventListener("input", event => {
            const nombre = event.target.name;
            if (event.target.type === "color") campo(nombre.replace("color_", "propio_")).value = event.target.value;
            else if (nombre === "paleta") campo("propio_unico").value = "";
            pintar();
        });
        colores.addEventListener("change", guardar);
        hoja.addEventListener("submit", event => {
            const boton = event.submitter;
            if (!colores.contains(boton)) return;
            event.preventDefault();
            if (boton?.name === "restaurar") {
                colores.querySelector('[name="modo"][value="unico"]').checked = true;
                colores.querySelector('[name="paleta"][value="pygebra"]').checked = true;
                colores.querySelectorAll('[name^="propio_"]').forEach(oculto => { oculto.value = ""; });
            } else if (boton?.name === "quitar") {
                campo(`propio_${boton.value}`).value = "";
                campo(`color_${boton.value}`).focus();
            }
            pintar();
            guardar();
        });
        // Ninguna salida se adelanta al último guardado: el PDF se compone con lo archivado. Si no se pudo
        // guardar, las salidas al PDF se reintentan y, si vuelve a fallar, se quedan aquí con el texto.
        async function salir(alPdf, seguir) {
            if (alPdf && fallo && !pendientes) guardar();
            while (pendientes) await cola;
            if (!alPdf || !fallo) return seguir();
            document.querySelector("#colores").open = true;
            estado.textContent = `Los colores no se guardaron y el PDF saldría con los anteriores. ${fallo} Tu texto sigue aquí.`;
            estado.tabIndex = -1;
            estado.focus();
        }
        const retener = alPdf => pendientes || (alPdf && fallo);
        document.addEventListener("submit", event => {
            const form = event.target, boton = event.submitter;
            const alPdf = boton?.value === "pdf";
            if (colores.contains(boton) || !retener(alPdf)) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            salir(alPdf, () => form.requestSubmit(boton));
        }, true);
        for (const tipo of ["click", "auxclick"]) document.addEventListener(tipo, event => {
            const enlace = event.target.closest?.("a[href]");
            if (!enlace || enlace.getAttribute("href").startsWith("#")) return;
            const alPdf = enlace.pathname.startsWith("/resoluciones/exportar");
            if (!retener(alPdf)) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            salir(alPdf, () => enlace.click());
        }, true);
        // El tema y el estilo cambian el color original: se vuelve a leer al abrir el panel.
        document.querySelector("#colores").addEventListener("toggle", pintar);
        window.addEventListener("pageshow", pintar);
        pintar();
    }

    // Añadir a un ejercicio: con JavaScript se envía sin salir de la hoja, para que un rechazo (la ficha
    // de esta página se eliminó) no se lleve el texto escrito. Sin JavaScript, el formulario abre otra pestaña.
    const RECHAZOS = {
        ficha_reemplazada: "la ficha de esta página se eliminó", caducado: "el destino elegido se eliminó",
        sin_identidad: "el cuaderno no puede distinguir ese destino de otro",
        otra_apertura: "el cuaderno se volvió a abrir después de cargar esta hoja; abre la tabla otra vez desde Resoluciones" };
    document.addEventListener("submit", async event => {
        const envio = event.target;
        if (!envio.matches?.("[data-anadir-ficha]") || event.defaultPrevented) return;
        event.preventDefault();
        const datos = new FormData(envio, event.submitter || undefined);
        let hecho;
        try {
            const respuesta = await fetch(envio.action, { method: "POST", body: datos, credentials: "same-origin" });
            const destino = new URL(respuesta.url);
            if (!respuesta.ok) throw new Error(respuesta.status);
            hecho = destino.searchParams.get("hecho");
            if (!(hecho in RECHAZOS)) {
                location.assign(destino.href + (destino.searchParams.has("tras") ? "#resultado" : ""));
                return;
            }
        } catch {
            envio.removeAttribute("data-anadir-ficha");
            envio.removeAttribute("target");
            envio.requestSubmit();
            return;
        }
        const aviso = Object.assign(document.createElement("p"), { className: "alert error", textContent:
            `No se añadió nada: ${RECHAZOS[hecho]}. Lo que escribiste sigue aquí; cópialo si lo necesitas.` });
        aviso.setAttribute("role", "alert");
        envio.closest(".resolucion-aviso-cuerpo").append(aviso);
    });

    const formulario = document.querySelector("[data-interpretacion]");
    if (formulario) {
        const texto = formulario.elements.interpretacion;
        // El servidor marca el texto que no está en el cuaderno (envío rechazado): su valor inicial no es lo archivado.
        let pendiente = texto.hasAttribute("data-pendiente");
        let enviado = false;

        // El borrador vive solo en esta pestaña: sobrevive a ir a exportar y volver, sin guardarse en el cuaderno.
        // La marca, no el número: el número de una ficha borrada vuelve a usarse.
        const marca = formulario.elements.marca.value;
        const clave = `pygebra-borrador-${marca}`;
        // De qué nota guardada parte el borrador: viaja con él, para que uno antiguo no pase por reciente al recuperarlo.
        // Con ella van un número irrepetible por cada cambio y el propio texto: otra página de la pestaña puede descartar
        // el borrador y escribir después lo mismo sobre la misma nota, y ese ya es otro.
        const origen = `${clave}-partida`;
        const sello = () => {
            // Huella (vacía si no se sabe), número y texto. Si falta, está mal formado o es de otro texto (lo escribió otra
            // versión o no cupo), no se sabe de qué nota parte ni quién lo escribió.
            const anotado = sessionStorage.getItem(origen) ?? "";
            const inicio = /^([0-9a-f]{64})?\|[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\|/.exec(anotado)?.[0];
            return inicio && anotado.slice(inicio.length) === sessionStorage.getItem(clave) ? anotado : null;
        };
        let mio = null; // el sello del último borrador que escribió o recuperó esta hoja
        const partida = formulario.elements.partida;
        let vigente = partida.value; // la de la nota que trae la hoja (texto.defaultValue)
        // Una hoja a la que se vuelve («Atrás») enseña la nota de cuando se cargó: hasta que el cuaderno responda, que el
        // texto coincida con ella no dice que esté guardado, y no se borra ningún borrador.
        let porConfirmar = false;
        // Cambia con cada edición, aunque deje el mismo texto, y con cada regreso de la caché de retroceso: una respuesta
        // solo vale para lo que había al preguntar.
        let generacion = 0;
        let consulta = 0; // solo cuenta la respuesta a la última
        // Tras un rechazo, hasta los espacios cuentan; si no, lo guardado es el texto recortado.
        const rechazo = `${clave}-rechazado`;
        const archivado = valor => sessionStorage.getItem(rechazo)
            ? valor === texto.defaultValue : valor.trim() === texto.defaultValue.trim();
        const olvidar = () => { for (const nombre of [clave, rechazo, origen]) sessionStorage.removeItem(nombre); };
        const apuntar = () => {
            sessionStorage.setItem(clave, texto.value);
            mio = null;
            try {
                const nuevo = [partida.value, crypto.randomUUID(), texto.value].join("|");
                sessionStorage.setItem(origen, nuevo);
                mio = nuevo;
            } catch { sessionStorage.removeItem(origen); } // queda el texto; «Guardar» comparará
        };
        const recordar = () => {
            if (!marca) return;
            try {
                if (!pendiente && !porConfirmar && archivado(texto.value)) { olvidar(); partida.value = vigente; }
                else apuntar();
            } catch { /* sin almacenamiento, queda el aviso al salir */ }
        };
        texto.addEventListener("input", () => { generacion += 1; recordar(); });
        // La nota que hoy tiene esa ficha; null si no se puede confirmar, por ejemplo si otra heredó su número.
        const notaVigente = async () => {
            const direccion = `${formulario.getAttribute("action")}?resolucion=${formulario.elements.resolucion.value}`;
            const respuesta = await fetch(direccion, { cache: "no-store" });
            if (!respuesta.ok) return null;
            const hoja = new DOMParser().parseFromString(await respuesta.text(), "text/html").querySelector("[data-interpretacion]");
            return hoja?.elements.marca.value === marca
                ? { nota: hoja.elements.interpretacion.value, partida: hoja.elements.partida.value } : null;
        };
        const recuperado = formulario.querySelector("[data-borrador]"), otra = formulario.querySelector("[data-otra-guardada]");
        // «Atrás» puede mostrar una hoja anterior al guardado. Sin respuesta, quedan borrador y aviso. «mostrado» es el texto
        // del que parte lo que se escriba mientras responde.
        const confirmar = mostrado => {
            porConfirmar = true;
            const turno = ++consulta, preguntada = generacion;
            notaVigente().then(leida => {
                if (leida === null || turno !== consulta || enviado) return; // lo enviado o descartado después manda
                // Se escribió o se volvió a la hoja mientras respondía: esa nota pudo cambiar después. No toca nada y se
                // pregunta por lo de ahora.
                if (preguntada !== generacion) return confirmar(mostrado);
                porConfirmar = false;
                texto.defaultValue = leida.nota; // desde aquí, el aviso y «salir» comparan con la nota de verdad
                vigente = leida.partida;
                // Esta hoja pudo esperar dormida en la caché de retroceso mientras otra página de la pestaña cambiaba,
                // guardaba o descartaba el borrador. Si ya no es el que dejó esta, la respuesta no lo toca.
                const anotado = sessionStorage.getItem(clave);
                const propio = anotado === texto.value && mio !== null && sello() === mio;
                // La nota guardada es la que muestra el cuadro, o la que mostraba al empezar este borrador: parte de ella.
                if (archivado(texto.value) || propio && archivado(mostrado)) partida.value = vigente;
                recuperado.hidden ||= texto.value === leida.nota;
                otra.hidden = texto.value === leida.nota || partida.value === vigente;
                if (texto.value !== mostrado) { if (propio) recordar(); return; }
                // Solo se borra si todo sigue como al preguntar.
                if (anotado !== null && !propio || !archivado(mostrado)) return;
                pendiente = false;
                texto.value = leida.nota;
                recuperado.hidden = true;
                olvidar();
            }).catch(() => { /* ídem */ });
        };
        window.addEventListener("pageshow", event => {
            const salio = enviado;
            enviado = false;
            if (!event.persisted) return;
            generacion += 1;
            porConfirmar = true;
            // Si se envió desde ella, puede que su nota ya sea la guardada.
            if (marca && salio) confirmar(texto.value);
        });
        // Aplicar colores no envía el texto: la advertencia de salida sigue en pie.
        formulario.addEventListener("submit", event => {
            if (event.defaultPrevented) return;
            enviado = true;
            try { sessionStorage.removeItem(rechazo); } catch { /* ídem */ }
        });
        try {
            const borrador = marca ? sessionStorage.getItem(clave) : null;
            const carga = performance.getEntriesByType("navigation")[0]?.type ?? "navigate";
            porConfirmar = carga === "back_forward";
            // Una página de rechazo recién llegada trae el último texto. Si es la de antes (atrás o
            // recargar), no pisa un borrador más nuevo ni resucita uno ya guardado o descartado: su texto queda en
            // esa página, que avisa al salir.
            if (marca && pendiente && (carga === "navigate" || (carga === "reload" && borrador === texto.value))) {
                apuntar();
                sessionStorage.setItem(rechazo, "1");
            } else if (borrador !== null && (!archivado(borrador) || porConfirmar && !pendiente)) {
                texto.value = borrador;
                mio = sello();
                partida.value = mio?.split("|")[0] ?? "";
                recuperado.hidden = false;
                otra.hidden = porConfirmar || partida.value === vigente;
                if (porConfirmar) confirmar(borrador);
            } else if (!pendiente) olvidar();
        } catch { /* ídem */ }
        document.querySelector("[data-descartar]")?.addEventListener("click", event => {
            if (event.ctrlKey || event.metaKey || event.shiftKey) return; // se abre aparte: aquí no se sale
            try { olvidar(); } catch { /* ídem */ }
            enviado = true;
        });
        // Sin JavaScript el enlace abre otra pestaña para no perder el texto; con borrador guardado no hace falta.
        document.addEventListener("click", event => {
            const enlace = event.target.closest?.("[data-exportar-guardado]");
            if (!enlace) return;
            try { sessionStorage.length; } catch { return; }
            enlace.removeAttribute("target");
            enviado = true;
        });
        window.addEventListener("beforeunload", event => {
            if (!enviado && (pendiente || texto.value !== texto.defaultValue)) event.preventDefault();
        });
    } else if (document.querySelector("#id_interpretacion[data-pendiente]")) {
        // Texto rechazado sin ficha a la que volver: solo queda copiarlo antes de salir.
        window.addEventListener("beforeunload", event => event.preventDefault());
    }
})();
