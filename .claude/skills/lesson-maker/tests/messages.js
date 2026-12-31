// Every error and warning of the engine needs an Arabic text, and no text may be left without use.
const fs = require('fs'), path = require('path'), dir = path.join(__dirname, '..', 'engine'), E = {};
new Function('module', fs.readFileSync(path.join(dir, 'messages.js'), 'utf8'))({ exports: E });
const src = fs.readFileSync(path.join(dir, 'csharp.js'), 'utf8') + fs.readFileSync(path.join(dir, 'view.js'), 'utf8') + fs.readFileSync(path.join(dir, 'lab.html'), 'utf8'), used = new Set();
for (const m of src.matchAll(/\b[cr]err\(|need\((?=[^;]*?'[a-z]\w+', [\w.]*line)|CsError\('\w+', /g)) { // the first argument, up to its comma
  let i = m.index + m[0].length, d = 0, j = i; while (j < src.length && !(d === 0 && src[j] === ',' && !(m[0] === 'need(' && !/'[a-z]\w+'\s*$/.test(src.slice(i, j))))) { if ('([{'.includes(src[j])) d++; if (')]}'.includes(src[j])) { if (!d) break; d--; } j++; }
  for (const q of src.slice(i, j).matchAll(/(===? ?|!==? ?|\[)?'([a-z][A-Za-z]{3,})'/g)) if (!q[1]) used.add(q[2]);
}
const none = [...used].filter(x => !E.MSG.codes.includes(x) && !['class', 'interface', 'compile', 'runtime', 'void', 'using', 'namespace', 'string', 'char', 'bool', 'object', 'double', 'public'].includes(x)), idle = E.MSG.codes.filter(x => !new RegExp(`'${x}'`).test(src));
const warn = [...src.matchAll(/code: '(\w+)'/g)].map(m => m[1]).filter(x => !E.MSG.warnings.includes(x));
const word = E.MSG.codes.filter(k => /دالة|دالّة|مرجع|فهرس|عنصر|عناصر|معامل|ترويسة|نوع/.test(E.MSG.error({ kind: 'compile', line: 1, code: k, args: ['a', 'b', 'c', 'd'] })));
if (none.length || idle.length || warn.length || word.length) { console.log('without a text:', none, 'not used:', idle, 'warnings:', warn, 'words that AGENTS.md does not allow:', word); process.exit(1); }
console.log(`${E.MSG.codes.length} error texts and ${E.MSG.warnings.length} warnings: complete`);
