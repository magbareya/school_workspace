// Shared by the lab and the slides: how code, memory, the tracing table and one step of the simulator are shown.
// Plain script: needs CS (csharp.js) and MSG (messages.js).
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
// Text of the lesson: `code`, $5$, **bold**. The code is kept aside first, so a $ inside it stays as it is.
const rich = s => { const keep = []; return esc(s || '').replace(/`([^`]+)`/g, (m, c) => { keep.push((c.length < 27 ? '<code class="nw">' : '<code>') + c + '</code>'); return '\u0002' + (keep.length - 1) + '\u0002'; }).replace(/\$([^$\n]+)\$/g, '<span class="m" dir="ltr">$1</span>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/\u0002(\d+)\u0002/g, (m, i) => keep[i]).replace(/\n/g, '<br>'); };
const el = (t, a, h) => { const e = document.createElement(t); for (const k in a || {}) e.setAttribute(k, a[k]); if (h !== undefined) e.innerHTML = h; return e; };
const KW = /^(int|double|bool|char|string|void|static|public|private|protected|class|interface|abstract|virtual|override|new|this|base|null|object|is|as|if|else|while|for|return|true|false|const|using|namespace)$/;
// Python: # starts a comment, and // is an operator
const KWPY = /^(int|float|str|bool|def|return|if|elif|else|while|for|in|range|and|or|not|True|False|None|import|from|is|len|print|input|list)$/;
const hlPy = s => s.replace(/(#.*)|("(?:\\.|[^"\\])*"?|'(?:\\.|[^'\\])*'?)|(\d+(?:\.\d+)?)|([A-Za-z_]\w*)|([\s\S])/g, (m, c, t, n, w) => c ? `<span class="c">${esc(c)}</span>` : t ? `<span class="s">${esc(t)}</span>` : n ? `<span class="n">${n}</span>` : w && KWPY.test(w) ? `<span class="k">${w}</span>` : esc(m));
const hl = s => { let o = ''; const re = /(\/\/.*)|(\$?"(?:\\.|[^"\\])*"?|'(?:\\.|[^'\\])*'?)|(\d+(?:\.\d+)?)|([A-Za-z_]\w*)|([\s\S])/g; let m; while ((m = re.exec(s))) o += m[1] ? `<span class="c">${esc(m[1])}</span>` : m[2] ? `<span class="s">${esc(m[2])}</span>` : m[3] ? `<span class="n">${m[3]}</span>` : m[4] && KW.test(m[4]) ? `<span class="k">${m[4]}</span>` : esc(m[0]); return o; };
function codeHTML(src, on, err, color = hl) { // numbered lines; `on` = {line, s, e}
  let pos = 0; return src.replace(/\s+$/, '').split('\n').map((t, i) => {
    const a = pos; pos += t.length + 1; let h;
    if (on && on.s >= a && on.s <= a + t.length && on.e > on.s) { const x = on.s - a, y = Math.min(on.e - a, t.length); h = color(t.slice(0, x)) + '<mark>' + esc(t.slice(x, y)) + '</mark>' + color(t.slice(y)); } else h = color(t);
    return `<span class="ln${on && on.line === i + 1 ? ' on' : ''}${err === i + 1 ? ' err' : ''}" data-n="${i + 1}">${h.replace(/^(?: {4})+/, q => '<span class="in">    </span>'.repeat(q.length / 4)) || ' '}</span>`;
  }).join('');
}
const errText = e => rich(MSG.error(e)), out1 = s => s.replace(/\r/g, '').split('\n').map(x => x.trimEnd()).join('\n').replace(/\n+$/, '');


// ---------- trace table: one row per check of the main loop's condition (or per step when there is no loop)
class Trace {
  constructor(src, watch, loopLine, prog) { this.oop = !!(prog && prog.oop); this.watch = watch || []; this.rows = []; this.loop = null; this.loopLine = loopLine; this.cond = null; this.src = src; this.told = 0;
    // Is there a loop in Main, or (without objects) in a method that Main calls? Not in a comment, a text or a method that nobody calls.
    const seen = new Set(), loop = x => Array.isArray(x) ? x.some(loop) : !!x && typeof x === 'object' && !!x.type && (x.type === 'while' || x.type === 'for' || x.type === 'decl' && x.vars.some(v => loop(v.init)) || Object.keys(x).some(k => !['cls', 'm', 'ctor', 'field', 'slot', 'up'].includes(k) && loop(x[k])) || !this.oop && !!x.m && !!x.m.body && !seen.has(x.m) && !!seen.add(x.m) && loop(x.m.body));
    this.hasLoop = this.oop && !!loopLine || loop(prog.entry ? prog.entry.body : prog.main); }
  names(e) { return new Set((e.match(/[A-Za-z_]\w*/g) || [])); }
  see(vm, st) {
    if (this.oop && (!this.watch.length || (!this.loopLine && vm.frames.length > 1))) return; // with objects: only what the lesson asks for, one row for each step of Main
    const val = w => { const r = CS.watch(vm, w); return r.ok ? r.text : ''; };
    vm.peek = c => { const q = {}; this.watch.forEach(w => { if ([...this.names(w)].some(n => new RegExp('\\b' + n + '\\s*(\\+\\+|--)').test(c))) q[w] = val(w); }); return q; }; // while (i++ < 3) compares the value of i before it grows
    if (this.hasLoop) {
      if (st.kind === 'cond' && st.loop && (!this.loop || st.loop === this.loop) && (this.loopLine ? st.loop.line === this.loopLine : true)) {
        this.loop = st.loop; this.cond = this.src.slice(st.s, st.e); this.frame = vm.frames.length; const cn = this.names(this.cond), row = { cond: String(st.value), v: {}, lock: {}, out: '', mark: vm.out.length };
        this.watch.forEach(w => { const own = this.names(w), dep = [...own].some(n => cn.has(n) && this.changes(n)); row.v[w] = !st.value && dep && !this.read(w, st.reads) ? '' : st.before && w in st.before ? st.before[w] : val(w); if (dep) row.lock[w] = true; }); this.rows.push(row); return;
      }
      const row = this.rows[this.rows.length - 1]; if (!row) return; if (row.cond === 'true') row.out = vm.out.slice(row.mark);
      if (vm.frames.length === this.frame && row.cond === 'true') this.watch.forEach(w => { if (!row.lock[w]) { const x = val(w); if (x !== '') row.v[w] = x; } });
    } else if (st.kind !== 'call' && st.kind !== 'return') { const row = { line: st.line, v: {}, out: vm.out.slice(this.told), cond: st.kind === 'cond' ? String(st.value) : '' }; this.told = vm.out.length; /* what an earlier row shows is not shown again */ this.watch.forEach(w => { row.v[w] = val(w); }); this.rows.push(row); }
  }
  read(w, reads) { // the last row: did the condition read every cell in w? In i < n && a[i] > 0 the cell a[i] is read only if i < n
    const s = w.replace(/\s/g, ''); return !s.includes('[') || reads.has(s) || (s.match(/\w+\[[^\[\]]*\]/g) || [s]).every(q => reads.has(q));
  }
  changes(n) { return new RegExp('\\b' + n + '\\s*(\\+\\+|--|[-+*/%]?=(?!=))|(\\+\\+|--)\\s*' + n + '\\b').test(this.src.replace(/\b(int|double|char|string|bool)\s+\w+\s*=/g, '')); }
  html(cell) {
    const showOut = this.rows.some(r => r.out), H = this.hasLoop ? `<th class="g">${esc(this.cond || '')}</th>` : '<th class="g">line</th>';
    const c = cell || ((r, i, w, v) => esc(v === '' ? '—' : v));
    const flat = w => w.replace(/\s/g, ''), early = w => !w.includes('[') || flat(this.cond || '').includes(flat(w)); // a cell that the condition does not read comes after the condition that protects it
    const first = this.hasLoop ? this.watch.filter(w => this.rows[0] && this.rows[0].lock[w] && early(w)) : [], rest = this.watch.filter(w => !first.includes(w));
    return `<table class="trace"><thead><tr class="mono">${first.map(w => `<th class="g">${esc(w)}</th>`).join('')}${H}${rest.map(w => `<th class="o">${esc(w)}</th>`).join('')}${showOut ? '<th class="o">output</th>' : ''}</tr></thead><tbody>` + this.rows.map((r, i) => `<tr class="mono">${first.map(w => `<td class="g">${c(r, i, w, r.v[w])}</td>`).join('')}<td class="g">${this.hasLoop ? c(r, i, '?', r.cond) : r.line}</td>${rest.map(w => `<td class="o">${c(r, i, w, r.v[w])}</td>`).join('')}${showOut ? `<td class="o">${esc(r.out.trimEnd().replace(/\n/g, ' ')) || '—'}</td>` : ''}</tr>`).join('') + '</tbody></table>';
  }
}

// ---------- memory view: strings and arrays as numbered cells, with the index variables that point at them
function cellsHTML(vm, src) {
  const f = vm.frames[vm.frames.length - 1]; if (!f) return ''; const V = Object.create(null); f.scopes.forEach(s => Object.keys(s).forEach(k => { V[k] = s[k]; })); let h = '';
  for (const k in V) {
    const { ty, v, hide } = V[k]; if (hide || v === undefined || v === null || !(ty === 'string' || ty.endsWith(']'))) continue;
    if (ty.endsWith('[,]')) { const [R, C] = v.d, el0 = ty.slice(0, -3); if (R > 12 || C > 14) continue; h += `<div class="cells scroll"><table><caption class="mono">${k}</caption>` + Array.from({ length: R }, (_, r) => '<tr>' + Array.from({ length: C }, (_, c) => `<td>${esc(CS.lit(v.a[r * C + c], el0))}</td>`).join('') + '</tr>').join('') + '</table></div>'; continue; }
    const items = ty === 'string' ? v.split('').map(c => `'${c}'`) : v.a.map(x => CS.lit(x, ty.slice(0, -2))); if (items.length > 24 || (!items.length && ty !== 'string')) continue;
    const at = {}; const re = new RegExp('\\b' + k + '\\s*\\[([^\\]]+)\\]', 'g'); let m; const seen = new Set();
    while ((m = re.exec(src))) { const e = m[1].trim(); if (seen.has(e) || !/[a-z]/i.test(e) || e.includes('(')) continue; /* a call could change the program */ seen.add(e); const r = CS.watch(vm, e); if (r.ok && r.ty === 'int' && r.v >= 0 && r.v < items.length) (at[r.v] = at[r.v] || []).push(e); }
    if (!items.length) { h += `<p class="mono">${k} = ""</p>`; continue; }
    h += `<div class="cells scroll"><table><tr class="idx"><td></td>${items.map((_, i) => `<td>${i}</td>`).join('')}</tr><tr><td><b>${k}</b></td>${items.map((x, i) => `<td class="${at[i] ? 'cur' : ''}">${esc(x)}</td>`).join('')}</tr><tr class="ptr"><td></td>${items.map((_, i) => `<td>${at[i] ? '↑' + esc(at[i].join(',')) : ''}</td>`).join('')}</tr></table></div>`;
  }
  return h;
}

const autoWatch = src => { const r = [], re = /\b(int|double|bool|char|string)\s+(\w+)\s*(=|;|,)/g; let m; while ((m = re.exec(src)) && r.length < 6) if (!r.includes(m[2])) r.push(m[2]); return r; };
const isRef = v => !!v && typeof v === 'object' && !!(v.a || v.cls); // points to an object in the memory (a boxed number is shown as its value)
const hasOop = vm => vm.prog.oop || vm.draw; // vm.draw: the lesson asks for the drawing, for example to show two variables with one array
// Does the choice between versions matter here? Then the two steps are explained: compile time, run time.
const twoSteps = st => st.node && !st.ctor && st.self && st.recvTy && (st.versions.length > 1 || st.recvTy !== st.dyn || st.chosen !== st.m);
function explainCall(st, vm, code) {
  const args = st.args.length ? ` بالمعطيات \`${st.args.join(', ')}\`` : '', me = st.self && st.self.id ? `\`#${st.self.id}\`` : '';
  if (st.ctor) {
    if (st.via === 'new') return `\`new ${st.name}\`: أُنشئ الكائن ${me} من نمط \`${CS.typeOf(st.self)}\`. ندخل العملية البنائية${args}.`;
    if (st.via === 'this') return `\`: this(...)\`: تعمل أوّلًا عملية بنائية أخرى من نفس الفئة${args}.`;
    return (st.via === 'base' ? `\`: base(...)\`: قبل جسم العملية البنائية` : `لم يُكتب \`base\`، ولكن قبل جسم العملية البنائية`) + ` تعمل العملية البنائية للفئة الأساسية \`${st.name}\`${args}.`;
  }
  if (!st.self) return `ندخل العملية \`${st.name}\`${args || ''}.`;
  const name = CS.label(st.m); if (st.base) return `\`base\`: تعمل نسخة الفئة الأساسية \`${name}\` على نفس الكائن ${me}${args}.`;
  const why = st.implicit ? 'نحتاج هنا إلى نصّ، فتُستدعى `ToString` للكائن ' + me + '. ' : '';
  if (st.implicit ? st.versions.length < 2 : !twoSteps(st)) return `${why}ندخل العملية \`${name}\`${st.implicit ? '' : ` للكائن ${me}`}${args}. الآن \`this\` هو ${me}.`;
  const open = st.chosen.virt || st.chosen.abs, from = st.implicit ? 'object' : st.recvTy;
  return `${why}**الخطوة 1، زمن التجميع:** النمط الساكن هو \`${from}\`، فاختيرت \`${CS.label(st.chosen)}\`${open ? ` (\`${st.chosen.abs ? 'abstract' : 'virtual'}\`)` : ''}.\n**الخطوة 2، زمن التشغيل:** ` + (open ? `النمط الفعلي للكائن ${me} هو \`${st.dyn}\`، فتعمل \`${name}\`.` : `العملية ليست \`virtual\`، فتعمل كما هي مع أنّ النمط الفعلي هو \`${st.dyn}\`.`);
}
function explain(st, vm, code) {
  const src = code.slice(st.s, st.e), now = w => { const r = CS.watch(vm, w); return r.ok ? r.text : ''; }, made = x => { while (x.type === 'paren' || x.type === 'cast') x = x.x; return x.type; };
  const points = (n, v, x) => v === null ? `\`${n}\` هو \`null\`: لا يشير إلى أيّ كائن.` : `\`${n}\` يشير إلى ${v.a ? 'المصفوفة' : 'الكائن'} \`#${v.id}\`.` + (x && ['name', 'member', 'index', 'as'].includes(made(x)) ? ' نُسخ المؤشر فقط، ولم يُنشأ كائن جديد.' : '');
  switch (st.kind) {
    case 'cond': return `الشرط \`${src}\` ${st.value ? 'متحقّق (`true`)' : 'غير متحقّق (`false`)'}. ` + (st.loop ? (st.value ? 'ندخل جسم الحلقة.' : 'نخرج من الحلقة.') : (st.value ? 'ننفّذ ما بعد `if`.' : 'نتخطّى ما بعد `if`.'));
    case 'decl': {
      if (hasOop(vm)) { const f = vm.frames[vm.frames.length - 1], sc = f.scopes[f.scopes.length - 1], one = st.node.vars.filter(v => v.init && sc[v.name] && (isRef(sc[v.name].v) || sc[v.name].v === null)); if (one.length) return one.map(v => points(v.name, sc[v.name].v, v.init)).join(' '); }
      return 'تعريف: ' + st.names.map(n => now(n) === '' ? `\`${n}\` بدون قيمة` : `\`${n} = ${now(n)}\``).join('، ') + '.';
    }
    case 'assign': { const n = code.slice(st.target.s, st.target.e); if (hasOop(vm) && (isRef(st.now) || st.now === null)) return points(n, st.now, st.node.v); return `إسناد: \`${n}\` أصبح \`${CS.lit(st.now, st.ty)}\`.`; }
    case 'call': return explainCall(st, vm, code);
    case 'return': return st.ty === 'void' ? 'نخرج من العملية.' : `العملية تعيد ${isRef(st.value) ? `المؤشر \`#${st.value.id}\`` : `\`${CS.lit(st.value, st.ty)}\``} إلى مكان استدعائها.`;
    default: {
      const x = st.node.x; if (x.type === 'call' && x.m) return `انتهى تنفيذ \`${src.replace(/;$/, '')}\`` + (vm.frames.length ? `، ونحن الآن في \`${vm.frames[vm.frames.length - 1].name}\`.` : '.');
      if (/^Console\.Write/.test(x.lib)) return st.printed.trim() ? `طباعة: \`${st.printed.replace(/\n$/, '')}\`.` : st.printed === '\n' ? 'طباعة سطر فارغ.' : st.printed ? 'طباعة فراغ.' : 'لا يُطبع شيء.'; if (x.lib === 'Console.ReadLine') return 'قراءة سطر من المُدخلات.'; if (x.lib) return `تنفيذ \`${src}\`.`; if (x.type === 'incdec') { const n = code.slice(x.x.s, x.x.e); return `\`${n}\` أصبح \`${now(n)}\`.`; } return `تنفيذ \`${src}\`.`;
    }
  }
}
// What can be asked before a step is shown: a condition, or which version of a method will run. -> {text, options: [{html, right}]} or null
function question(st, code) {
  if (st.kind === 'cond') return { text: `هل الشرط \`${code.slice(st.s, st.e)}\` متحقّق الآن؟`, options: [{ html: 'متحقّق <span class="mono">true</span>', right: st.value }, { html: 'غير متحقّق <span class="mono">false</span>', right: !st.value }] };
  if (st.kind !== 'call' || st.ctor || !st.self || st.base || st.versions.length < 2) return null;
  const n = st.node, at = n.type === 'call' ? code.slice(n.s, n.e) : code.slice(n.s, n.e) + '.ToString()';
  return { call: true, text: `أيّ نسخة تعمل عند \`${at}\`؟`, at: { line: n.line, s: n.s, e: n.e }, options: st.versions.slice().reverse().map(m => ({ html: `<span class="mono">${esc(CS.label(m))}</span>`, right: m === st.m })) };
}

// ---------- the memory of a program with objects: variables on the left, objects on the right, and an arrow for each pointer.
// The number of an object (#1) and its colour are the same everywhere, so the drawing can be read without arrows too.
const mark = id => 'c' + (id - 1) % 6;
function walk(vm) { // every object that can be reached now, by number
  const seen = new Map(), go = v => { if (!isRef(v) || seen.has(v.id)) return; seen.set(v.id, v); if (v.a) v.a.forEach(go); else Object.values(v.f).forEach(go); };
  vm.frames.forEach(f => { go(f.self); f.scopes.forEach(s => Object.values(s).forEach(c => { if (!c.hide) go(c.v); })); }); Object.values(vm.statics).forEach(c => go(c.v)); return seen;
}
const fieldsOf = (vm, o) => vm.prog.world.chain(o.cls.name).slice().reverse().map(c => [c, c.fields.filter(f => !f.static)]).filter(q => q[1].length);
function snapMem(vm) { // all values as text, to mark what a step has changed
  const t = {}, heap = walk(vm); vm.frames.forEach((f, i) => f.scopes.forEach(s => Object.keys(s).forEach(k => { t[i + '.' + k] = CS.lit(s[k].v, s[k].ty) + (isRef(s[k].v) ? '#' + s[k].v.id : ''); })));
  heap.forEach(o => { if (o.a) o.a.forEach((v, i) => { t['#' + o.id + '.' + i] = isRef(v) ? '#' + v.id : CS.lit(v, o.ty.replace(/\[.*/, '')); }); else for (const k in o.f) t['#' + o.id + '.' + k] = isRef(o.f[k]) ? '#' + o.f[k].id : String(CS.lit(o.f[k], 'int')); });
  for (const k in vm.statics) t['s.' + k] = isRef(vm.statics[k].v) ? '#' + vm.statics[k].v.id : String(CS.lit(vm.statics[k].v, 'int')); return { t, heap };
}
// Objects that hold other objects stand to the left of what they hold. The place depends on the type, so nothing jumps.
function level(vm, ty, path) {
  const W = vm.prog.world, el0 = ty.replace(/\[.*/, ''), kids = t => W.list.filter(c => c.kind === 'class' && !c.abs && W.sub(c.name, t)).map(c => c.name); path = path || []; if (path.includes(ty) || path.length > 5) return 0; const p = path.concat(ty);
  const below = el0 !== ty ? [el0] : W.has(ty) ? W.chain(ty).flatMap(c => c.fields.filter(f => !f.static).map(f => f.ty)) : [];
  return Math.max(0, ...below.map(t => { const e = t.replace(/\[.*/, ''); if (t !== e) return 1 + level(vm, t, p); if (!W.has(e)) return 0; const L = kids(e).filter(k => !p.includes(k)); return L.length || kids(e).length ? 1 + Math.max(0, ...L.map(k => level(vm, k, p))) : 0; }));
}
function memHTML(vm, src, old) {
  const now = snapMem(vm), was = old && old.mem, heap = now.heap, fresh = k => was && was.t[k] !== now.t[k] ? ' new' : '', top = vm.frames.length - 1;
  const val = (v, ty, k) => v === undefined ? '<i class="v un">?</i>' : isRef(v) ? `<i class="p ${mark(v.id)}${fresh(k)}" data-to="${v.id}">#${v.id}</i>` : `<i class="v${v === null ? ' nul' : ''}${fresh(k)}">${esc(CS.lit(v, ty))}</i>`;
  const row = (ty, name, v, k, c, real) => `<div class="r${c || ''}"><span>${ty ? `<small>${esc(ty)}</small> ` : ''}${esc(name)}</span>${val(v, ty || real, k)}</div>`;
  const frame = (f, i) => `<div class="fr${i === top ? ' on' : ''}"><b>${esc(f.name)}</b>${f.self ? row('', 'this', f.self, i + '.this', ' me') : ''}${f.scopes.map(s => Object.keys(s).filter(k => !s[k].hide && s[k].ty !== 'Random').map(k => row(s[k].ty, k, s[k].v, i + '.' + k)).join('')).join('')}</div>`;
  const F = vm.frames.map(frame); if (F.length > 6) F.splice(2, F.length - 5, `<div class="fr more">⋮ ${F.length - 5}</div>`);
  const st = Object.values(vm.statics), S = st.length ? `<div class="fr stat"><b>static</b>${st.map(c => row(c.ty, (c.field.cls.name ? c.field.cls.name + '.' : '') + c.field.name, c.v, 's.' + c.field.key)).join('')}</div>` : '';
  const f = vm.frames[top], at = {}; if (f && f.at) for (const m of src.slice(...f.at).matchAll(/([A-Za-z_][\w.]*)\s*\[([^\][(]*[a-z][^\][(]*)\]/gi)) { if (m[1] === 'new' || m[2].includes('=')) continue; const A = CS.watch(vm, m[1]), I = CS.watch(vm, m[2]); if (A.ok && A.v && A.v.a && I.ok && typeof I.v === 'number') { const q = at[A.v.id] = at[A.v.id] || {}; (q[I.v] = q[I.v] || new Set()).add(m[2].trim()); } }
  function card(o, lost) {
    const c = CS.typeOf(o), h = `<b><i class="p ${mark(o.id)}">#${o.id}</i> ${esc(c)}</b>`; let b = '';
    if (o.a) {
      const el0 = c.replace(/\[.*/, ''), refs = o.a.some(isRef) || !/^(int|double|bool|char|string)$/.test(el0), W = o.d.length > 1 ? o.d[1] : 1, max = 12, q = at[o.id] || {}, ptr = i => q[i] ? `<em>${esc([...q[i]].join(','))} →</em>` : '';
      if (refs && W === 1) b = o.a.slice(0, max).map((v, i) => `<div class="r${q[i] ? ' cur' : ''}"><span>${ptr(i)}<small>[${i}]</small></span>${val(v, el0, '#' + o.id + '.' + i)}</div>`).join('') + (o.a.length > max ? `<div class="r">… ${o.a.length}</div>` : '');
      else if (o.d.length === 1) b = `<table><tr class="idx">${o.a.slice(0, max).map((_, i) => `<td>${i}</td>`).join('')}</tr><tr>${o.a.slice(0, max).map((v, i) => `<td class="${q[i] ? 'cur' : ''}${fresh('#' + o.id + '.' + i)}">${esc(CS.lit(v, el0))}</td>`).join('')}${o.a.length > max ? '<td>…</td>' : ''}</tr>${Object.keys(q).length ? `<tr class="ptr">${o.a.slice(0, max).map((_, i) => `<td>${q[i] ? '↑' + esc([...q[i]].join(',')) : ''}</td>`).join('')}</tr>` : ''}</table>`;
      else b = `<table>${Array.from({ length: Math.min(o.d[0], 8) }, (_, y) => `<tr>${Array.from({ length: Math.min(W, 10) }, (_, x) => `<td>${refs ? val(o.a[y * W + x], el0, '#' + o.id + '.' + (y * W + x)) : esc(CS.lit(o.a[y * W + x], el0))}</td>`).join('')}</tr>`).join('')}</table>`;
      if (!o.a.length) b = '<div class="r"><span>Length = 0</span></div>';
    } else { const G = fieldsOf(vm, o); b = G.map(([k, fs]) => (G.length > 1 || k !== o.cls ? `<div class="g">${esc(k.name)}</div>` : '') + fs.map(x => row('', x.name, o.f[x.key], '#' + o.id + '.' + x.key, '', x.ty)).join('')).join(''); }
    return `<div class="ob ${mark(o.id)}${lost ? ' lost' : ''}${was && !was.heap.has(o.id) && !lost ? ' born' : ''}${f && f.self === o ? ' self' : ''}" data-id="${o.id}">${h}${b}${lost ? '<div class="g ar">لا يشير إليه أحد</div>' : ''}</div>`;
  }
  const all = [...heap.values()].map(o => [o, false]); if (was) was.heap.forEach((o, id) => { if (!heap.has(id) && !(o.a && !o.a.length)) all.push([o, true]); }); all.sort((a, b) => a[0].id - b[0].id);
  vm.levels = vm.levels || new Set(); const lv = o => level(vm, CS.typeOf(o)); all.forEach(q => vm.levels.add(lv(q[0]))); const L = [...vm.levels].sort((a, b) => b - a), place = o => Math.min(2, L.indexOf(lv(o)));
  const cols = [...new Set(L.map((_, i) => Math.min(2, i)))].map(i => `<div class="lv">${all.filter(q => place(q[0]) === i).map(q => card(...q)).join('')}</div>`).join('');
  return `<div class="mem"><svg aria-hidden="true"></svg><div class="frs"><h5>المتغيّرات</h5>${S}${F.join('')}</div><div class="hp"><h5>الكائنات في الذاكرة</h5><div class="lvs">${cols}</div></div></div>`;
}
function arrows(m) { // after the drawing is on the page: one curve from each pointer to the head of its object
  const svg = m && m.querySelector('svg'); if (!svg) return; const R = m.getBoundingClientRect(), z = R.width / m.offsetWidth || 1, w = m.offsetWidth, h = m.offsetHeight, box = e => { const q = e.getBoundingClientRect(); return { l: (q.left - R.left) / z, r: (q.right - R.left) / z, y: (q.top + q.height / 2 - R.top) / z, t: (q.top - R.top) / z }; };
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.setAttribute('width', w); svg.setAttribute('height', h); let o = '', n = {};
  if (getComputedStyle(svg).display !== 'none') m.querySelectorAll('.p[data-to]').forEach(p => {
    const t = m.querySelector(`.ob[data-id="${p.dataset.to}"]`); if (!t) return; const a = box(p), from = p.closest('.ob,.fr'), A = box(from), B = box(t), H = box(t.querySelector('b')), k = n[p.dataset.to] = (n[p.dataset.to] || 0) + 1, y2 = H.y + Math.min(8, (k - 1) * 4) - 2, c = 'a ' + mark(+p.dataset.to) + (from.matches('.fr:not(.on):not(.stat)') && m.querySelectorAll('.fr:not(.stat)').length > 1 ? ' dim' : '') + (p.classList.contains('new') ? ' new' : '');
    if (B.l > A.r + 6) { const d = Math.max(14, (B.l - A.r) / 2); o += `<path class="${c}" d="M${A.r} ${a.y} C${A.r + d} ${a.y} ${B.l - d} ${y2} ${B.l - 8} ${y2}"/><path class="${c} hd" d="M${B.l - 1} ${y2} l-9 -5 v10 z"/>`; }
    else { const x = Math.max(A.r, B.r) + 14 + 4 * (k % 3); o += `<path class="${c}" d="M${A.r} ${a.y} C${x + 8} ${a.y} ${x + 8} ${y2} ${B.r + 8} ${y2}"/><path class="${c} hd" d="M${B.r + 1} ${y2} l9 -5 v10 z"/>`; }
  }); svg.innerHTML = o;
}
// One place that shows the memory, for both pages: with objects as a drawing, otherwise variables and cells.
function paintMemory(vm, src, old, vars, cells) {
  const oop = hasOop(vm); vars.hidden = oop; if (!oop) { vars.innerHTML = varsHTML(vm, old); cells.innerHTML = cellsHTML(vm, src); return; }
  if (vm.frames.length) { cells.innerHTML = memHTML(vm, src, old); arrows(cells.firstChild); }
}
// Long programs: keep the current line in the middle of the code box.
function follow(pre) { const l = pre.querySelector('.ln.on,.ln.err'); if (l && pre.scrollHeight > pre.clientHeight + 4) pre.scrollTop = Math.max(0, l.offsetTop - pre.offsetTop * (l.offsetParent !== pre) - pre.clientHeight / 2 + l.offsetHeight / 2); }
// The variables of the current method; those that changed since `old` (from snapVars) are marked.
function varsHTML(vm, old) {
  const f = vm.frames[vm.frames.length - 1]; let h = ''; if (!f) return h;
  if (vm.frames.length > 1) h += `<span class="tag">${esc(f.name)}</span>`;
  f.scopes.forEach(s => Object.keys(s).forEach(k => { const t = s[k].v === undefined ? '?' : CS.lit(s[k].v, s[k].ty); if (s[k].ty !== 'Random' && !s[k].hide) h += `<span class="var${old && old[k] !== t ? ' new' : ''}">${esc(k)} = ${esc(t)}</span>`; }));
  return h;
}
const snapVars = vm => { const o = {}, f = vm.frames[vm.frames.length - 1]; if (f) f.scopes.forEach(s => Object.keys(s).forEach(k => { o[k] = s[k].v === undefined ? '?' : CS.lit(s[k].v, s[k].ty); })); if (hasOop(vm)) o.mem = snapMem(vm); return o; };
