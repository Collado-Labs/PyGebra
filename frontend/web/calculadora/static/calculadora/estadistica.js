/* Ayudas de la tabla de frecuencias: números de línea, recuento, fichas para ordenar y aviso antes de
   perder una interpretación, y vista inmediata de los colores de la gráfica. Nada de esto es necesario para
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
        // La misma lectura que el servidor: el último salto termina la línea, no añade otra vacía.
        const celdas = texto => {
            const lineas = texto.split("\n");
            if (lineas.at(-1) === "") lineas.pop();
            return lineas.map(linea => linea.trim());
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
        const campo = nombre => colores.elements.namedItem(nombre);
        const barras = [...document.querySelectorAll("#resultado .estadistica-barra")];
        const estado = colores.querySelector("[data-colores-estado]");
        const hex = css => "#" + css.match(/\d+/g).slice(0, 3).map(n => Number(n).toString(16).padStart(2, "0")).join("");
        let cola = Promise.resolve();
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
            const envio = new FormData(colores);
            estado.textContent = "Guardando…";
            // En fila: dos cambios seguidos no pueden llegar al cuaderno en orden contrario.
            const turno = cola = cola.then(async () => {
                let error = "";
                try {
                    const respuesta = await fetch(colores.action, {
                        method: "POST", body: envio, headers: { "X-Requested-With": "fetch" }, keepalive: true });
                    if (!respuesta.ok) error = respuesta.status === 409 ? await respuesta.text() : "El servidor no respondió.";
                } catch { error = "No hay conexión con PyGebra."; }
                if (turno !== cola) return;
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
        colores.addEventListener("submit", event => {
            const boton = event.submitter;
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
        // El tema y el estilo cambian el color original: se vuelve a leer al abrir el panel.
        document.querySelector("#colores").addEventListener("toggle", pintar);
        window.addEventListener("pageshow", pintar);
        pintar();
    }

    const formulario = document.querySelector("[data-interpretacion]");
    if (formulario) {
        const texto = formulario.elements.interpretacion;
        let enviado = false;
        formulario.addEventListener("submit", () => { enviado = true; });
        window.addEventListener("pageshow", () => { enviado = false; });
        window.addEventListener("beforeunload", event => {
            if (!enviado && texto.value !== texto.defaultValue) event.preventDefault();
        });
    }
})();
