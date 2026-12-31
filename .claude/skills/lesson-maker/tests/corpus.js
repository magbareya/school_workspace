// Reads every C# block of the given .tex files and checks that the engine accepts it.
// Blocks that are only a part of a class, or have gaps, are skipped. Usage: node corpus.js <repo> <glob-dir>...
const fs = require('fs'), path = require('path'), { CS } = require('../engine/csharp.js');
const files = []; const walk = d => fs.readdirSync(d, { withFileTypes: true }).forEach(e => { const p = path.join(d, e.name); e.isDirectory() ? walk(p) : p.endsWith('.tex') && files.push(p); });
process.argv.slice(2).forEach(walk);
let ok = 0, skip = 0; const bad = {};
for (const f of files) {
  const t = fs.readFileSync(f, 'utf8').replace(/\r/g, ''), re = /\\begin\{minted\}(?:\[[^\]]*\])?\{csharp\}\n([\s\S]*?)\\end\{minted\}/g; let m;
  while ((m = re.exec(t))) {
    const code = m[1], line = t.slice(0, m.index).split('\n').length;
    if (/\.\.\.|_{3,}|\/\* *\(?\d/.test(code)) { skip++; continue; }
    const hasClass = /\b(class|interface) \w+/.test(code), member = /\bthis\.|\bprivate (?!static)|\bpublic (?!static|class|abstract class|interface)|\bprotected\b/.test(code); if (member && !hasClass || !hasClass && /\bnew (?!int|double|string|char|bool|Random|\[)\w+/.test(code)) { skip++; continue; }
    try { CS.compile(code); ok++; } catch (e) { if (!e.code) throw new Error(f + ':' + line + ' ' + e.stack); (bad[e.code] = bad[e.code] || []).push(`${path.basename(f)}:${line}+${e.line} ${e.args.join('|')}`); }
  }
}
console.log('accepted', ok, 'skipped', skip); for (const k in bad) console.log(k, bad[k].length, '\n   ' + bad[k].slice(0, +process.env.N || 6).join('\n   '));
