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
        // Puntos de código que el Python del servidor (Unicode 15.1) no tiene asignados: «salto longitud» en
        // base 36. Un navegador más nuevo puede componerlos o reordenarlos y el servidor no, así que se dejan
        // como llegan. La cadena sale de sin_asignar() en tests/test_estadistica_entrada.py.
        const SIN_ASIGNAR = "oo 1 7 3 8 0 2 0 l 0 b2 0 13 1 1f 1 4 0 1k 7 s 3 7 a 7j 0 1p 1 2u d 1o 1 1e 1 g 0 t 1 2 0 c 4 w 0 3 5 6l 0 9 1 3 1 n 0 8 0 2 2 5 1 a 1 3 1 5 7 2 3 3 0 6 1 q 1 4 0 7 3 3 1 n 0 8 0 3 0 3 0 3 1 2 0 6 3 3 1 4 2 2 6 5 0 2 6 i 9 4 0 a 0 4 0 n 0 8 0 3 0 6 1 b 0 4 0 4 1 2 e 5 1 d 6 8 0 4 0 9 1 3 1 n 0 8 0 3 0 6 1 a 1 3 1 4 6 4 3 3 0 6 1 j 9 3 0 7 2 4 0 5 2 3 0 2 0 3 2 3 2 4 2 d 3 6 2 4 0 5 1 2 5 2 d m 4 e 0 4 0 o 0 h 1 a 0 4 0 5 6 3 0 4 1 2 1 5 1 b 6 n 0 4 0 o 0 b 0 6 1 a 0 4 0 5 6 3 5 3 0 5 1 b 0 4 b e 0 4 0 1g 0 4 0 7 3 h 1 r 0 4 0 j 2 p 0 a 0 2 1 8 2 2 3 7 0 2 0 9 5 b 1 4 b 1n 3 u 10 3 0 2 0 6 0 p 0 2 0 o 1 6 0 2 0 8 0 b 1 5 v 21 0 11 3 14 0 11 0 g 0 e 10 5j 0 2 4 2 1 ai 0 5 1 8 0 2 0 5 1 16 0 5 1 y 0 5 1 8 0 2 0 5 1 g 0 1m 0 5 1 1w 1 x 2 r 5 2f 1 7 1 im 2 2i 6 n 8 p 8 l b e 0 4 0 3 b 2n 1 b 5 b 5 r 5 2i 6 18 4 1z 9 w 0 d 3 d 3 2 2 17 1 6 a 19 3 r 5 c 2 1r 1 1u 0 u 1 c 5 b 5 f 1 w 1c 26 2 1c 0 39 7 1p 2 g 2 1p 6 18 1 c 7 18 4 ev 1 7 1 13 1 7 1 9 0 2 0 2 0 2 0 w 1 1i 0 g 0 f 1 7 0 k 1 4 0 a 0 2u 0 d 1 s 0 e 2 y e y e 3x 3 ig o c k 1ed 1 x 0 9q 4 1a 0 2 4 2 1 1l 6 3 d p 8 8 0 8 0 8 0 8 0 8 0 8 0 8 0 8 0 3j x r 0 2i b 5z p 29 0 2f 1 2w 4 18 0 2n 0 2d a 1d 0 mlq 2 1k 8 9p j 55 7 5o 4 3 0 2 0 6 n 1o 2 b 5 1l 7 1z 7 d 5 39 a v 2 27 0 c 3 y 0 1k 8 f 1 b 1 2w n t 9 7 1 7 1 7 8 8 0 8 0 1p 3 3j 1 b 5 8md b o 3 1e 3 6sv 1 2z 11 8 b 6 4 r 0 6 0 2 0 3 0 3 0 3i f ce 1 1j 6 2 v 17 5 1g 0 k 0 5 3 6 0 3s 1 2 0 5b 2 7 1 7 1 7 1 4 2 8 0 8 9 6 1 d 0 r 0 k 0 3 0 g 1 f x 3g 4 4 3 1a 2 2h 0 e 2 2 1a 1b 3l u 2 1e e t 3 11 8 v 4 18 4 v 0 12 3 f 15 4f 1 b 5 11 3 11 3 15 7 1h a d 0 g 0 8 0 3 0 c 0 g 0 8 0 3 1u 8o 8 n 9 9 n 7 0 17 0 a 1w 7 1 2 0 19 0 3 2 2 1 o 0 21 7 a 1b k 0 3 4 y 2 s 4 2 1r 1l 3 l 1 1f 0 3 4 9 0 4 0 u 1 4 3 b 6 a 6 1t v 14 3 d 8 1j 2 u 1 s 4 r 6 5 b 8 27 22 1i 1g c 1g 6 1b 7 b 85 w 0 17 0 4 1 3 22 18 7 17 l r 11 t j o 8 27 3 11 8 1x 9 2 1 q 6 b 5 1i 0 j 7 14 8 2p 0 l a j 0 1c 1p 8 0 2 0 5 0 g 0 c 5 1o 4 b 5 5 0 9 1 3 1 n 0 8 0 3 0 6 0 b 1 3 1 4 1 2 5 2 4 8 1 8 2 6 3u 2l 0 6 t 21 7 b 4l 1j 1 13 x 1y a b 5 e i 1n 5 b 1h s 1 g 3 o 54 1p 2r 2c b 9 1 2 1 9 0 3 0 v 0 3 1 d 8 b 1x 9 1 1b 1 c q 21 7 2c c 22 6 b 6t a 0 1a 0 f 9 u 2 x 1 n 0 f 20 8 0 3 0 19 2 2 0 3 0 a 7 b 5 7 0 3 0 12 0 3 0 7 6 b 8l q 6 i 0 16 2 t 2d 2 e 1f c po 2t 34 0 6 a 5h 217 2s c uv 33d g8 6ns fu 6 w 0 b 3 2a 0 b 5 v 1 7 9 1z 9 b 0 8 0 m 4 k j3 2k 2s 24 3 1m 6 i 1r 6 a 3 d 4qh 7 yf 15 a 6w6 5 0 8 0 3 0 84 e 2 s 4 1 2 d 5 7 b1 1s3 30 4 e 2 a 6 b 1 9 3mj 1b 1 o 8 39 1n 6v 9 14 1 5f k 1z 3d l b l b 2g 8 q 3q 2e 0 20 0 3 1 2 1 3 1 5 0 d 0 2 0 8 0 1u 0 5 1 9 0 8 0 t 0 5 0 6 0 2 2 8 0 9h 1 85 1 jj e 6 0 g un w 5 7 5w 8 0 i 1 8 0 3 0 6 4 1r w 2 33 1a 2 f 1 b 3 3 8v w g 1n 4 2 cv 17 kl 8 0 5 0 3 0 g 0 5i 1 h 14 25 3 b 3 3 ls 1x 23 1q 5d 5 0 s 0 3 0 2 1 2 0 b 0 5 0 2 0 2 5 2 3 2 0 2 0 2 0 4 0 3 0 2 1 2 0 2 0 2 0 2 0 2 0 3 0 2 1 5 0 8 0 5 0 5 0 2 0 b 0 i 4 4 0 6 0 i 1f 3 7h 19 3 2t b g 1 g 0 g 0 12 9 4v 1j u c 19 3 a 6 3 d 7 49 rd 3 i 2 e 2 3c 3 2o 5 d 3 2 e d 3 1l 7 b 5 15 7 v 1 3 25 9h b f 1 e 2 a 6 1b 0 8 7 f 3 a 6 a 6 44 0 1k 10 b sl wyp v 37f 5 67 1 4g3 d 5rm e hb 1wh f3 15t 3t8 4 38h f974 2 t 2p 3j 6p 1e6n 1ekf 1 1ekf 1";
        const cifras = SIN_ASIGNAR.split(" ").map(cifra => parseInt(cifra, 36));
        let punto = 0, clase = "";
        for (let i = 0; i < cifras.length; i += 2) {
            const inicio = punto += cifras[i];
            clase += `\\u{${inicio.toString(16)}}-\\u{${(punto += cifras[i + 1]).toString(16)}}`;
        }
        const sinAsignar = new RegExp(`([${clase}]+)`, "u");
        const etiqueta = linea => {
            let inicio = 0, fin = linea.length;
            while (inicio < fin && borde.test(linea[inicio])) inicio += 1;
            while (fin > inicio && borde.test(linea[fin - 1])) fin -= 1;
            const limpia = linea.slice(inicio, fin);
            // El servidor cuenta caracteres, no unidades UTF-16, y rechaza lo que pasa de 4000.
            if ([...limpia].length > 4000) return limpia;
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
        let enviado = false;
        // Aplicar colores no envía el texto: la advertencia de salida sigue en pie.
        formulario.addEventListener("submit", event => { if (!event.defaultPrevented) enviado = true; });
        window.addEventListener("pageshow", () => { enviado = false; });

        // El borrador vive solo en esta pestaña: sobrevive a ir a exportar y volver, sin guardarse en el cuaderno.
        // La marca, no el número: el número de una ficha borrada vuelve a usarse.
        const marca = formulario.elements.marca.value;
        const clave = `pygebra-borrador-${marca}`;
        const recordar = () => {
            if (!marca) return;
            try {
                if (texto.value.trim() === texto.defaultValue.trim()) sessionStorage.removeItem(clave);
                else sessionStorage.setItem(clave, texto.value);
            } catch { /* sin almacenamiento, queda el aviso al salir */ }
        };
        texto.addEventListener("input", recordar);
        try {
            const borrador = marca ? sessionStorage.getItem(clave) : null;
            if (borrador !== null && borrador.trim() !== texto.defaultValue.trim()) {
                texto.value = borrador;
                formulario.querySelector("[data-borrador]").hidden = false;
            } else sessionStorage.removeItem(clave);
        } catch { /* ídem */ }
        // Sin JavaScript el enlace abre otra pestaña para no perder el texto; con borrador guardado no hace falta.
        document.addEventListener("click", event => {
            const enlace = event.target.closest?.("[data-exportar-guardado]");
            if (!enlace) return;
            try { sessionStorage.length; } catch { return; }
            enlace.removeAttribute("target");
            enviado = true;
        });
        window.addEventListener("beforeunload", event => {
            if (!enviado && texto.value !== texto.defaultValue) event.preventDefault();
        });
    }
})();
