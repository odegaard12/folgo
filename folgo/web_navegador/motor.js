// Folgo corre aquí: Python dentro de la pestaña, en un hilo aparte para que la página no se pare.
import { loadPyodide } from './py/pyodide.mjs';

const CASA = '/folgo-datos', trae = async n => { const r = await fetch(new URL(n, import.meta.url)); if (!r.ok) throw new Error('No se ha podido descargar Folgo entero.'); return r.arrayBuffer() };
let py, nav;
const guarda = (entra = false) => new Promise((s, n) => py.FS.syncfs(entra, e => e ? n(new Error('El navegador no deja guardar. ¿Queda sitio, o estás en modo privado?')) : s()));
const lista = (async () => {
  py = await loadPyodide({ indexURL: new URL('py/', import.meta.url).href });
  const [zonas, folgo] = await Promise.all([trae('py/tzdata-2025.3-py2.py3-none-any.whl'), trae('folgo.zip')]);
  py.unpackArchive(zonas, 'wheel'); py.unpackArchive(folgo, 'zip');
  py.FS.mkdirTree(CASA); py.FS.mount(py.FS.filesystems.IDBFS, {}, CASA); await guarda(true);
  nav = py.pyimport('folgo.navegador'); nav.arrancar(CASA, Intl.DateTimeFormat().resolvedOptions().timeZone || '');
})();

let abre = false;
async function conClave() {      // solo si el zip está cifrado: 1 MB más
  if (abre) return;
  const [a, b] = await Promise.all([trae('py/pycryptodome-3.23.0-cp37-abi3-pyemscripten_2026_0_wasm32.whl'), trae('py/pyzipper-0.4.0-py3-none-any.whl')]);
  py.unpackArchive(a, 'wheel'); py.unpackArchive(b, 'wheel'); nav.con_clave(); abre = true;
}
async function conFichero(fichero, f) {      // se lee del disco a trozos: un zip de cientos de MB no pasa entero por la memoria
  py.FS.mkdirTree('/entra'); py.FS.mount(py.FS.filesystems.WORKERFS, { blobs: [{ name: 'fichero', data: fichero }] }, '/entra');
  try { return await f('/entra/fichero') } finally { py.FS.unmount('/entra') }
}
const saca = ruta => { const b = py.FS.readFile(ruta); py.FS.unlink(ruta); return b };

const HACE = {
  async responde({ orden, cuerpo }) {
    const p = nav.responder(orden, cuerpo || '{}'), r = p.toJs(); p.destroy();
    if (!orden.startsWith('GET') || orden.startsWith('GET /api/actividad/')) await guarda();
    return r;
  },
  async importa({ fichero, nombre, clave }) {
    if (clave) await conClave();
    const r = await conFichero(fichero, ruta => nav.importar(ruta, nombre, clave || '', n => postMessage({ leidos: n })));
    await guarda(); return r;
  },
  zip: () => saca(nav.zip_con_todo()),
  copia: () => saca(nav.copia()),
  async recupera({ fichero }) { const mal = await conFichero(fichero, ruta => nav.recuperar(ruta)); await guarda(); return mal ?? null },
};
let cola = lista;
onmessage = ({ data: { id, que, ...x } }) => {
  cola = cola.catch(() => {}).then(async () => {
    try { await lista; postMessage({ id, valor: await HACE[que](x) }) } catch (e) {
      console.error(e); postMessage({ id, error: e.constructor?.name === 'PythonError' ? 'Folgo ha fallado al hacer eso.' : e.message });
    }
  });
};
