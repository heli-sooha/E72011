// Runs the reader inside the browser. Pictures come in, verdicts go out, and nothing leaves this PC.
const PY = 'https://cdn.jsdelivr.net/pyodide/v0.29.0/full/';
const FILES = ['reader.py', 'decode.py', 'judge.py', 'inventory.py', 'eyes.py', 'glyphs.npz', 'marks.npz'];
const SETS = 'attack block counter critical defense destruction fervor heal health hit immunity injury lifesteal penetration protection pursuit rage resist revenge reversal riposte speed torrent unity warfare weakening'.split(' ');
let see, eyes;
const say = text => postMessage({type: 'step', text});
async function start(saved) {
  say('Loading the reader (1 of 3)'); importScripts(PY + 'pyodide.js'); const py = await loadPyodide({indexURL: PY});
  say('Loading the reader (2 of 3)'); await py.loadPackage(['numpy', 'opencv-python'], {messageCallback() {}});
  say('Loading the reader (3 of 3)'); for (const d of ['/app', '/app/engine', '/app/icons']) py.FS.mkdir(d);
  const put = async (from, to) => { const r = await fetch(from + self.location.search); if (!r.ok) throw Error(from + ' is missing'); py.FS.writeFile(to, new Uint8Array(await r.arrayBuffer())); };
  await Promise.all([...FILES.map(f => put(f, '/app/engine/' + f)), put('../heroes.js', '/app/heroes.js'), ...SETS.map(s => put(`../icons/set${s}.png`, `/app/icons/set${s}.png`))]);
  py.globals.set('saved', py.toPy(new Uint8Array(saved || 0)));
  see = py.runPython(`
import sys, json, base64; sys.path.insert(0, '/app/engine')
import numpy as np, cv2
from eyes import Eyes
eyes = Eyes(bytes(saved) or None, batch=3); b64 = lambda b: base64.b64encode(b).decode()
def see(buf, w, h):
    im = cv2.cvtColor(np.frombuffer(buf.to_py(), np.uint8).reshape(h, w, 4), cv2.COLOR_RGBA2BGR); s = eyes.see(im); pics = eyes.pics; eyes.pics = {}
    return json.dumps({'state': s, 'pics': [[i, b64(p)] for i, p in pics.items()], 'memory': b64(eyes.memory()) if eyes.news else None}, default=lambda x: x.item() if hasattr(x, 'item') else str(x))
see`);
  postMessage({type: 'ready'}); setInterval(() => postMessage({type: 'tick'}), 300);   // a timer here keeps going while the game covers the page
}
onmessage = async ({data: m}) => {
  try {
    if (m.type === 'start') return await start(m.saved);
    const t = performance.now(), out = JSON.parse(see(new Uint8Array(m.pixels), m.w, m.h));   // plain text both ways, so no browser can trip over it
    postMessage({type: 'state', ...out, ms: Math.round(performance.now() - t)});
  } catch (e) { postMessage({type: 'error', text: String(e.message || e).split('\n').filter(Boolean).pop()}); }
};
