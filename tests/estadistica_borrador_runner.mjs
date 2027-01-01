// Ejecuta el estadistica.js real sobre un DOM mínimo, sin navegador: una carga de la hoja y lo que
// hace la persona en ella. Lee un JSON por la entrada estándar y escribe cómo quedaron el cuadro, el
// borrador de la pestaña (sessionStorage) y el aviso al salir. Lo usa tests/test_estadistica_borrador.py.
import fs from "node:fs";
import vm from "node:vm";
import { webcrypto } from "node:crypto";

const { almacen, vigente, sin_uuid, ...primera } = JSON.parse(fs.readFileSync(0, "utf8"));
const codigo = fs.readFileSync(new URL("../frontend/web/calculadora/static/calculadora/estadistica.js", import.meta.url), "utf8");

function nodo(propiedades = {}) {
    const oyentes = {};
    return Object.assign({
        addEventListener(nombre, oyente) { (oyentes[nombre] ||= []).push(oyente); },
        emitir(nombre, datos = {}) {
            const evento = { defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, ...datos };
            (oyentes[nombre] || []).forEach(oyente => oyente(evento));
            return evento;
        },
    }, propiedades);
}

const crypto = sin_uuid ? {} : webcrypto; // «randomUUID» no existe fuera de un contexto seguro
let sinSitio = null; // final de las claves que ya no caben: escribirlas falla, como con la cuota llena
const sessionStorage = {
    get length() { return Object.keys(almacen).length; },
    getItem: clave => Object.hasOwn(almacen, clave) ? almacen[clave] : null,
    setItem: (clave, valor) => {
        if (sinSitio !== null && clave.endsWith(sinSitio)) throw new Error("cuota");
        almacen[clave] = String(valor);
    },
    removeItem: clave => { delete almacen[clave]; },
};
class DOMParser {
    parseFromString(cuerpo) {
        const otra = JSON.parse(cuerpo);
        return { querySelector: () => otra.formulario
            ? { elements: { marca: { value: otra.marca }, interpretacion: { value: otra.valor }, partida: { value: otra.partida } } } : null };
    }
}
const reposar = () => new Promise(listo => setImmediate(listo));

// Un documento de la pestaña. Todos comparten sessionStorage; cada uno guarda sus consultas sin responder.
async function abrir({ hoja, tipo }) {
    const texto = nodo({ value: hoja.valor, defaultValue: hoja.valor,
        hasAttribute: atributo => atributo === "data-pendiente" && hoja.pendiente });
    const nota = { hidden: true }, otra = { hidden: true };
    const formulario = hoja.formulario ? nodo({
        elements: { interpretacion: texto, marca: { value: hoja.marca }, resolucion: { value: hoja.resolucion }, partida: { value: hoja.partida } },
        getAttribute: () => "/estadistica/frecuencias/",
        querySelector: selector => ({ "[data-borrador]": nota, "[data-otra-guardada]": otra })[selector] ?? null }) : null;
    const enlace = hoja.descartar ? nodo() : null;
    const presentes = {
        "#id_interpretacion": texto, "#id_interpretacion[data-pendiente]": hoja.pendiente ? texto : null,
        "[data-interpretacion]": formulario, "[data-descartar]": enlace,
    };
    const document = nodo({ querySelector: selector => presentes[selector] ?? null }), window = nodo();
    const performance = { getEntriesByType: () => [{ type: tipo }] };
    // Lo que el servidor respondería si la hoja vuelve a preguntar por su ficha; sin ello, no hay red.
    const peticiones = [], esperan = [];
    const fetch = url => {
        peticiones.push(url);
        return new Promise((llega, falla) => esperan.push(respuesta => respuesta
            ? llega({ ok: respuesta.ok, text: () => Promise.resolve(JSON.stringify(respuesta)) }) : falla(new Error("sin red"))));
    };
    vm.runInNewContext(codigo, { document, window, sessionStorage, performance, fetch, DOMParser, crypto });
    await reposar();
    return { texto, nota, otra, formulario, enlace, document, window, peticiones, esperan };
}

let anterior = null; // lo que había en la pestaña cuando llega la última respuesta
async function hacer(pagina, acciones) {
    const { texto, formulario, enlace, document, window, esperan } = pagina;
    for (const [accion, argumento, turno] of acciones) {
        if (accion === "escribir") { texto.value = argumento; texto.emitir("input"); }
        else if (accion === "enviar") formulario.emitir("submit");
        else if (accion === "volver") { window.emitir("pageshow", { persisted: true }); await reposar(); } // caché de retroceso
        else if (accion === "descartar") enlace.emitir("click", argumento || {});
        else if (accion === "almacen") for (const clave of Object.keys(almacen)) almacen[clave] = argumento;
        else if (accion === "sin_sitio") sinSitio = argumento;
        // Otra página de la misma pestaña, mientras esta duerme en la caché de retroceso.
        else if (accion === "otra") await hacer(await abrir(argumento), argumento.acciones);
        else if (accion === "responder") { anterior = { ...almacen }; esperan[turno](argumento); await reposar(); }
        else if (accion === "exportar") document.emitir("click", { target: {
            closest: selector => selector === "[data-exportar-guardado]" ? { removeAttribute() {} } : null } });
        else throw new Error(`acción desconocida: ${accion}`);
    }
}

const pagina = await abrir(primera);
await hacer(pagina, primera.acciones);
if (vigente !== "nunca" || !anterior) anterior = { ...almacen };
// La última consulta se contesta después de las acciones (o nunca), para probar lo que se hace mientras tanto. Si esa respuesta
// hace que la hoja vuelva a preguntar, se contesta lo mismo.
const { esperan } = pagina;
if (vigente !== "nunca") for (let n = Math.max(0, esperan.length - 1); n < esperan.length; n += 1) {
    esperan[n](vigente);
    await reposar();
}

process.stdout.write(JSON.stringify({
    peticiones: pagina.peticiones, almacen, anterior, partida: pagina.formulario?.elements.partida.value, otra: !pagina.otra.hidden,
    valor: pagina.texto.value, recuperado: !pagina.nota.hidden, advierte: pagina.window.emitir("beforeunload").defaultPrevented,
}));
