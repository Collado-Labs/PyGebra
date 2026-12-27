// Ejecuta el estadistica.js real sobre un DOM mínimo, sin navegador: una carga de la hoja y lo que
// hace la persona en ella. Lee un JSON por la entrada estándar y escribe cómo quedaron el cuadro, el
// borrador de la pestaña (sessionStorage) y el aviso al salir. Lo usa tests/test_estadistica_borrador.py.
import fs from "node:fs";
import vm from "node:vm";

const { hoja, almacen, tipo, acciones, vigente } = JSON.parse(fs.readFileSync(0, "utf8"));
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
const document = nodo({ querySelector: selector => presentes[selector] ?? null });
const window = nodo();
const sessionStorage = {
    get length() { return Object.keys(almacen).length; },
    getItem: clave => Object.hasOwn(almacen, clave) ? almacen[clave] : null,
    setItem: (clave, valor) => { almacen[clave] = String(valor); },
    removeItem: clave => { delete almacen[clave]; },
};
const performance = { getEntriesByType: () => [{ type: tipo }] };
// Lo que el servidor respondería si la hoja vuelve a preguntar por su ficha; sin ello, no hay red. La respuesta
// llega después de las acciones (o nunca), para probar lo que se hace mientras tanto.
const peticiones = [];
let responder = () => {};
const fetch = url => {
    peticiones.push(url);
    return new Promise((llega, falla) => {
        responder = () => vigente ? llega({ ok: vigente.ok, text: () => Promise.resolve(JSON.stringify(vigente)) })
            : falla(new Error("sin red"));
    });
};
class DOMParser {
    parseFromString(cuerpo) {
        const otra = JSON.parse(cuerpo);
        return { querySelector: () => otra.formulario
            ? { elements: { marca: { value: otra.marca }, interpretacion: { value: otra.valor }, partida: { value: otra.partida } } } : null };
    }
}
const reposar = () => new Promise(listo => setImmediate(listo));
vm.runInNewContext(codigo, { document, window, sessionStorage, performance, fetch, DOMParser });
await reposar();

for (const [accion, argumento] of acciones) {
    if (accion === "escribir") { texto.value = argumento; texto.emitir("input"); }
    else if (accion === "enviar") formulario.emitir("submit");
    else if (accion === "volver") { window.emitir("pageshow", { persisted: true }); await reposar(); } // caché de retroceso
    else if (accion === "descartar") enlace.emitir("click", argumento || {});
    else if (accion === "almacen") for (const clave of Object.keys(almacen)) almacen[clave] = argumento;
    else if (accion === "exportar") document.emitir("click", { target: {
        closest: selector => selector === "[data-exportar-guardado]" ? { removeAttribute() {} } : null } });
    else throw new Error(`acción desconocida: ${accion}`);
}

if (vigente !== "nunca") responder();
await reposar();

process.stdout.write(JSON.stringify({
    peticiones, almacen, partida: formulario?.elements.partida.value, otra: !otra.hidden, valor: texto.value, recuperado: !nota.hidden, advierte: window.emitir("beforeunload").defaultPrevented,
}));
