// A small C# interpreter for the C# of the course: it parses, type-checks and then runs a program
// one step at a time. It is embedded in every lab and every deck, so a program can be followed
// step by step without an internet connection.
//
// Basics: int, double, bool, char, string, 1D/2D arrays, if/else, while, for, static methods (with
// recursion), Console, Math, Parse, Random and the string methods of the Bagrut reference sheet.
// Objects: classes, fields, constructors (this(...), base(...)), static members, inheritance, virtual / override /
// abstract, interfaces, IComparable, object, is, as, casts, boxing. A call is resolved as in C#: the static types
// choose the signature, then the actual type of the object chooses the override.
// Not supported on purpose, because the course does not use them: break, continue, switch, do-while, foreach, ?:,
// ref/out, var, properties, generics, sealed, readonly, try/throw, nested classes.
//
// CS.compile(code)            -> program, or throws CsError with kind 'compile'; .oop, .warn (list of {code, line, args})
// CS.start(program, inputs)   -> the machine `vm`; vm.steps is a generator of steps, the state is in vm.frames, vm.statics
// CS.run(code, inputs, limit) -> {out, error, steps}
// CS.watch(vm, expression)    -> the value of an expression in the current method (private members can be seen)
(function (root) {
'use strict';

class CsError extends Error {
  constructor(kind, code, line, args) { super(code); this.kind = kind; this.code = code; this.line = line; this.args = args || []; }
}
const cerr = (code, line, ...args) => { throw new CsError('compile', code, line, args); };
const dict = o => Object.assign(Object.create(null), o); // a table without the names that every JS object has (constructor, toString)
const rerr = (code, line, ...args) => { throw new CsError('runtime', code, line, args); };

// ---------------------------------------------------------------- lexer
const OPS = ['&&', '||', '==', '!=', '<=', '>=', '++', '--', '+=', '-=', '*=', '/=', '%=', '=>'];
const ESC = { n: '\n', t: '\t', '\\': '\\', '"': '"', "'": "'", 0: '\0', r: '\r' };
const QUOTED = /"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])+'/g; // a text or a character inside code
function lex(src) {
  const hole = a => { for (let j = a, q; j < src.length && src[j] !== '\n'; j++) { QUOTED.lastIndex = j; if (src[j] === '}') return j; if (/["']/.test(src[j]) && (q = QUOTED.exec(src)) && q.index === j) j += q[0].length - 1; } return -1; }; // the } that closes {...} in $"..."
  const T = []; let i = 0, line = 1;
  const push = (k, v, s) => T.push({ k, v, line, s, e: i });
  while (i < src.length) {
    const c = src[i], s = i;
    if (c === '\n') { line++; i++; continue; }
    if (/\s/.test(c)) { i++; continue; }
    if (src.startsWith('//', i)) { while (i < src.length && src[i] !== '\n') i++; continue; }
    if (src.startsWith('/*', i)) { const j = src.indexOf('*/', i + 2), e = j + 2; if (j < 0) cerr('openComment', line); line += src.slice(i, e).split('\n').length - 1; i = e; continue; }
    if (/[0-9]/.test(c) || c === '.' && /[0-9]/.test(src[i + 1] || '')) { // 5, 5.0, .5, 1e3 and 1d
      const m = /^(?:\d+(\.\d+)?|(\.\d+))([eE][+-]?\d+)?([dD](?!\w))?/.exec(src.slice(i)), real = m[1] || m[2] || m[3] || m[4]; i += m[0].length; if (m[4]) m[0] = m[0].slice(0, -1);
      if (/[A-Za-z_]/.test(src[i] || '')) cerr('badNumber', line, m[0] + src[i]);
      push(real ? 'double' : 'int', Number(m[0]), s);
      if (!real && Number(m[0]) > 18446744073709551615) cerr('intRange', line, m[0]);
      continue;
    }
    if (/[A-Za-z_]/.test(c)) { const m = /^\w+/.exec(src.slice(i)); i += m[0].length; push('id', m[0], s); continue; }
    if (c === '"' || (c === '$' && src[i + 1] === '"')) {
      const interp = c === '$'; i += interp ? 2 : 1; let parts = [], buf = '';
      for (;;) {
        const d = src[i];
        if (d === undefined || d === '\n') cerr('openString', line);
        if (d === '"') { i++; break; }
        if (d === '\\') { if (!(src[i + 1] in ESC)) cerr('badEscape', line, '\\' + src[i + 1]); buf += ESC[src[i + 1]]; i += 2; continue; }
        if (interp && d === '{' && src[i + 1] !== '{') {
          const j = hole(i + 1); if (j < 0) cerr('openString', line);
          parts.push(buf, { code: src.slice(i + 1, j), at: i + 1 }); buf = ''; i = j + 1; continue;
        }
        if (interp && d === '}' && src[i + 1] !== '}') cerr('loneBrace', line);
        if (interp && (d === '{' || d === '}')) { buf += d; i += 2; continue; }
        buf += d; i++;
      }
      if (interp) { parts.push(buf); push('interp', parts, s); } else push('string', buf, s);
      continue;
    }
    if (c === "'") {
      let v; i++;
      if (src[i] === '\\') { v = ESC[src[i + 1]]; i += 2; } else { v = src[i]; i++; }
      if (v === undefined || v === "'" && src[i - 2] !== '\\' || src[i] !== "'") cerr('badChar', line);
      i++; push('char', v.charCodeAt(0), s); continue;
    }
    const two = src.substr(i, 2);
    if (OPS.includes(two)) { i += 2; push('op', two, s); continue; }
    if ('+-*/%<>=!(){}[];,.?:&|'.includes(c)) { i++; push('op', c, s); continue; }
    cerr('badSymbol', line, c);
  }
  T.push({ k: 'eof', v: '', line, s: i, e: i });
  return T;
}

// ---------------------------------------------------------------- parser
const PRIM = ['int', 'double', 'bool', 'char', 'string'], VALUE = ['int', 'double', 'bool', 'char'];
const BANNED = ['break', 'continue', 'switch', 'do', 'goto', 'foreach', 'ref', 'out', 'try', 'throw', 'var', 'long', 'float', 'decimal', 'typeof', 'enum', 'struct', 'params', 'sealed', 'readonly',
  'byte', 'sbyte', 'short', 'ushort', 'uint', 'ulong', 'checked', 'unchecked', 'delegate', 'event', 'explicit', 'implicit', 'extern', 'catch', 'finally', 'fixed', 'lock', 'operator', 'sizeof', 'stackalloc', 'unsafe', 'volatile'];
const MODS = ['public', 'private', 'protected', 'internal', 'static', 'abstract', 'virtual', 'override', 'new', 'const', 'sealed', 'readonly'];
const WORDS = new Set([...PRIM, ...BANNED, ...MODS, 'object', 'void', 'class', 'interface', 'if', 'else', 'while', 'for', 'return', 'true', 'false', 'null', 'this', 'base', 'is', 'as', 'using', 'namespace', 'case', 'default', 'in']);
const ALIAS = dict({ String: 'string', Object: 'object' });
function parse(src) {
  const T = lex(src).filter((t, i, all) => !(t.k === 'id' && t.v === 'System' && all[i + 1].v === '.' || t.v === '.' && i && all[i - 1].v === 'System' && all[i - 1].k === 'id')); let p = 0; // System.Console is Console
  const t = () => T[p], isAt = (q, v) => T[q] && T[q].v === v && (T[q].k === 'op' || T[q].k === 'id'), is = v => isAt(p, v);
  const prevEnd = () => T[p - 1].e, prevLine = () => T[Math.max(0, p - 1)].line;
  const eat = v => { if (!is(v)) { v === ';' ? cerr('needSemicolon', prevLine()) : cerr('expected', t().line, v, t().v === '' ? 'EOF' : String(t().v)); } return T[p++]; };
  const opt = v => is(v) ? T[p++] : null;
  const node = (type, s, f) => Object.assign({ type, line: s.line, s: s.s, e: prevEnd() }, f);
  const ident = () => { if (t().k !== 'id' || WORDS.has(t().v)) cerr('needName', t().line, String(t().v)); return T[p++].v; };

  // Type at the current position: int, string[], double[,], Point, Point[] ... The checker finds out whether a class exists.
  function typeAt(q) {
    if (T[q].k !== 'id' || (WORDS.has(T[q].v) && !PRIM.includes(T[q].v) && T[q].v !== 'object')) return null;
    let ty = ALIAS[T[q].v] || T[q].v; q++;
    if (isAt(q, '[')) { if (isAt(q + 1, ']')) { ty += '[]'; q += 2; } else if (isAt(q + 1, ',') && isAt(q + 2, ']')) { ty += '[,]'; q += 3; } }
    return { ty, q };
  }
  const parseType = () => { if (t().k === 'id' && BANNED.includes(t().v)) cerr('unsupported', t().line, t().v); const r = typeAt(p); if (!r) cerr('unknownType', t().line, String(t().v)); p = r.q; if (is('<')) cerr('unsupported', t().line, r.ty + '<...>'); return r.ty; };
  const list = () => { eat('('); const a = []; if (!is(')')) do { a.push(expr()); } while (opt(',')); eat(')'); return a; };

  function primary() {
    const a = t();
    if (['int', 'double', 'string', 'char'].includes(a.k)) { p++; return node('lit', a, { ty: a.k, v: a.v }); }
    if (a.k === 'interp') { p++; const parts = a.v.map((x, i) => i % 2 ? sub(x, a.line) : x); return node('interp', a, { parts }); }
    if (opt('(')) { const e = expr(); chain(); eat(')'); return node('paren', a, { x: e }); }
    if (is('new')) {
      p++;
      if (is('[')) { eat('['); const rank = opt(',') ? 2 : 1; eat(']'); return node('arrlit', a, { el: null, rank, items: braces() }); }
      if (is('(')) cerr('unsupported', a.line, 'new()');
      if (t().k !== 'id' || WORDS.has(t().v) && !PRIM.includes(t().v) && t().v !== 'object') cerr('needName', t().line, String(t().v));
      const el = ALIAS[t().v] || t().v; p++;
      if (is('<')) cerr('unsupported', a.line, el + '<...>');
      if (is('(')) { const args = list(); if (is('{')) cerr('unsupported', t().line, 'new ' + el + '(...) { ... }'); return el === 'Random' && !args.length ? node('newrnd', a, {}) : node('new', a, { cls: el, args }); }
      if (is('{')) cerr('unsupported', t().line, 'new ' + el + ' { ... }');
      eat('[');
      if (is(']') || is(',') && isAt(p + 1, ']')) { const rank = opt(',') ? 2 : 1; eat(']'); return node('arrlit', a, { el, rank, items: braces() }); }
      const dims = [expr()]; if (opt(',')) dims.push(expr()); eat(']');
      if (is('{')) return node('arrlit', a, { el, rank: dims.length, dims, items: braces() });
      return node('newarr', a, { el, dims });
    }
    if (a.k === 'id') {
      if (a.v === 'true' || a.v === 'false') { p++; return node('lit', a, { ty: 'bool', v: a.v === 'true' }); }
      if (a.v === 'null') { p++; return node('null', a, {}); }
      if (a.v === 'this') { p++; return node('this', a, {}); }
      if (a.v === 'base') { p++; if (!is('.')) cerr('expected', a.line, '.', String(t().v)); return node('base', a, {}); }
      if (BANNED.includes(a.v)) cerr('unsupported', a.line, a.v);
      if (WORDS.has(a.v) && !PRIM.includes(a.v) && a.v !== 'object') cerr('unexpected', a.line, a.v);
      p++; return node('name', a, { name: ALIAS[a.v] && isAt(p, '.') ? ALIAS[a.v] : a.v });
    }
    cerr(a.k === 'eof' ? 'unexpectedEnd' : 'unexpected', a.line, String(a.v));
  }
  function sub(part, line) { // an expression inside $"{...}"
    if (/:/.test(part.code.replace(QUOTED, ''))) cerr('unsupported', line, '{' + part.code + '}');
    const saveT = T.splice(0), saveP = p; const L = lex(part.code); L.forEach(x => { x.line = line; x.s += part.at; x.e += part.at; }); T.push(...L); p = 0;
    const e = expr(); if (t().k !== 'eof') cerr('unexpected', line, String(t().v));
    T.length = 0; T.push(...saveT); p = saveP; return e;
  }
  const braces = () => { eat('{'); const r = []; if (!is('}')) do { if (is('}')) break; r.push(is('{') ? braces() : expr()); } while (opt(',')); eat('}'); return r; };
  function postfix() {
    const s = t(); let e = primary();
    for (;;) {
      if (opt('.')) { const m = ident(); e = node('member', s, { x: e, name: m }); }
      else if (is('(') && (e.type === 'name' || e.type === 'member')) { const args = list(); e = node('call', s, { f: e, args }); }
      else if (is('[')) { eat('['); const idx = [expr()]; if (opt(',')) idx.push(expr()); eat(']'); e = node('index', s, { x: e, idx }); }
      else if (is('++') || is('--')) { const o = T[p++].v; e = node('incdec', s, { x: e, op: o, post: true }); }
      else return e;
    }
  }
  // (Type)x is a cast. For a class name, C# decides by what follows: (a) - b and (a) && b are not casts.
  function castAt() {
    const r = typeAt(p + 1); if (!r || !isAt(r.q, ')')) return null; const n = T[r.q + 1];
    if (PRIM.includes(r.ty) || r.ty === 'object' || r.ty.endsWith(']')) return r;
    return n.k !== 'eof' && (n.k !== 'op' && !isAt(r.q + 1, 'is') && !isAt(r.q + 1, 'as') || n.k === 'op' && (n.v === '(' || n.v === '!')) ? r : null;
  }
  function unary() {
    const s = t();
    if (is('(')) { const r = castAt(); if (r) { p = r.q + 1; const x = unary(); return node('cast', s, { to: r.ty, x }); } }
    for (const o of ['!', '-', '+']) if (is(o)) { p++; const x = unary(); return node('unary', s, { op: o, x }); }
    if (is('++') || is('--')) { const o = T[p++].v; const x = unary(); return node('incdec', s, { x, op: o, post: false }); }
    return postfix();
  }
  const LEVELS = [['||'], ['&&'], ['==', '!='], ['<', '>', '<=', '>=', 'is', 'as'], ['+', '-'], ['*', '/', '%']];
  function bin(l) {
    if (l === LEVELS.length) return unary();
    const s = t(); let a = bin(l + 1);
    while ((t().k === 'op' || is('is') || is('as')) && LEVELS[l].includes(t().v)) {
      const o = T[p++];
      if (o.v === 'is' || o.v === 'as') {
        if (is('null') || is('not')) cerr('unsupported', o.line, 'is ' + t().v);
        const to = parseType(); if (o.v === 'is' && t().k === 'id' && !WORDS.has(t().v)) cerr('unsupported', o.line, `is ${to} ${t().v}`);
        a = node(o.v, s, { x: a, to, line: o.line }); continue;
      }
      const b = bin(l + 1); a = node('bin', s, { op: o.v, a, b, line: o.line });
    }
    return a;
  }
  function expr() { const e = bin(0); if (is('?')) cerr('unsupported', t().line, '? :'); if (is('=>')) cerr('unsupported', t().line, '=>'); return e; }

  const chain = () => { if (is('=')) cerr('unsupported', t().line, 'a = b = 0'); };
  const condition = () => { eat('('); const c = expr(); if (is('=')) cerr('assignInCond', t().line); eat(')'); return c; };
  function simple() {   // declaration, assignment, call, new, ++ : without the semicolon
    const s = t(), fixed = !!opt('const'), r = typeAt(p);
    if (r && T[r.q].k === 'id' && !isAt(r.q, 'is') && !isAt(r.q, 'as')) { p = r.q; return node('decl', s, { ty: r.ty, vars: vars(r.ty, fixed, s), fixed }); }
    if (fixed) { const q = r ? T[r.q] : t(); cerr('needName', s.line, String(q.v)); }
    const x = expr();
    for (const o of ['=', '+=', '-=', '*=', '/=', '%=']) if (is(o)) { p++; const v = expr(); chain(); return node('assign', s, { op: o, x, v }); }
    if (!['call', 'incdec', 'new', 'newrnd'].includes(x.type)) cerr('notStatement', s.line);
    return node('expr', s, { x });
  }
  function vars(ty, fixed, s) {
    const V = [];
    do { const q = t(), name = ident(); let init = null; if (opt('=')) init = is('{') ? node('arrlit', q, { el: ty.replace(/\[.*/, ''), items: braces() }) : expr(); chain(); if (init && init.type === 'arrlit') init.e = prevEnd(); V.push({ name, init, line: q.line, s: q.s, e: prevEnd() }); } while (opt(','));
    if (fixed && V.some(v => !v.init)) cerr('constValue', s.line);
    return V;
  }
  const body = () => { const s = t(), b = stmt(); if (b.type === 'decl') cerr('declAlone', s.line); return b; };
  function several(step) { const s = t(), b = [simple()]; while (opt(',')) b.push(simple()); if (b.some((x, i) => x.type === 'decl' && (step || i || b.length > 1))) cerr('declInStep', s.line); return b.length > 1 ? node('several', s, { b }) : b[0]; } // i++, j--
  function stmt() {
    const s = t();
    if (is('{')) return block();
    if (opt(';')) return node('empty', s, {});
    if (s.k === 'id' && BANNED.includes(s.v)) cerr('unsupported', s.line, s.v);
    if (is('if')) {
      p++; const c = condition(); const a = body(); let b = null;
      if (is('else')) { p++; b = body(); } return node('if', s, { c, a, b });
    }
    if (is('else')) cerr('elseAlone', s.line);
    if (is('while')) { p++; const c = condition(), b = body(); return node('while', s, { c, b }); }
    if (is('for')) {
      p++; eat('('); const init = is(';') ? null : several(); eat(';'); const c = is(';') ? null : expr(); eat(';');
      const inc = is(')') ? null : several(true); eat(')'); const b = body(); return node('for', s, { init, c, inc, b });
    }
    if (is('return')) { p++; const x = is(';') ? null : expr(); eat(';'); return node('return', s, { x }); }
    if (is('class') || is('interface') || s.k === 'id' && MODS.includes(s.v) && !is('new') && !is('const')) cerr('methodInside', s.line);
    const r = simple(); eat(';'); return r;
  }
  function block() { const s = eat('{'); const b = []; while (!is('}')) { if (t().k === 'eof') cerr('needBrace', t().line); b.push(stmt()); } eat('}'); return node('block', s, { b }); }

  // ---- classes, interfaces and their members
  const classes = [], loose = { name: '', kind: 'class', loose: true, bases: [], fields: [], methods: [], ctors: [], line: 1 }, main = [];
  function mods() {
    const m = {}; while (t().k === 'id' && MODS.includes(t().v)) { if (t().v === 'sealed' || t().v === 'readonly') cerr('unsupported', t().line, t().v); if (m[t().v]) cerr('twoWords', t().line, t().v + ' ' + t().v); m[t().v] = true; p++; }
    const open = ['public', 'private', 'protected', 'internal'].filter(w => m[w]); if (open.length > 2 || open.length === 2 && !(m.protected && !m.public)) cerr('twoWords', t().line, open.join(' ')); m.said = open.join(' ');
    m.acc = m.public || m.internal && !m.private ? 'public' : m.protected ? 'protected' : 'private'; // one program: internal is as open as public, but not for override and interfaces
    m.decl = m.public ? 'public' : m.protected && m.internal ? 'protected internal' : m.private && m.protected ? 'private protected' : m.internal ? 'internal' : m.acc; m.line = t().line; return m;
  }
  const only = (m, what, ...bad) => { const w = bad.find(q => m[q]); if (w) cerr('badModifier', m.line, w, what); };
  const params = () => { eat('('); const ps = []; if (!is(')')) do { const ty = parseType(); ps.push({ ty, name: ident() }); if (is('=')) cerr('unsupported', t().line, `(${ty} ${ps[ps.length - 1].name} = ...)`); } while (opt(',')); eat(')'); return ps; };
  function method(s, m, ret, cls) {
    only(m, 'method', 'const'); const name = ident(), ps = params(); let body = null; if (cls.kind === 'interface') only(m, 'interface', 'static', 'virtual', 'override', 'private');
    if (is('=>')) cerr('unsupported', t().line, '=>');
    const he = prevEnd(); if (!opt(';')) body = block();
    cls.methods.push(node('method', s, { ret, name, ps, body, cls, he, acc: m.acc, decl: m.decl, said: m.said, static: !!m.static, virt: !!m.virtual, ovr: !!m.override, abs: !!m.abstract, hide: !!m.new }));
  }
  function classDecl(m, s) {
    const kind = T[p++].v, name = ident(); only(m, kind, 'virtual', 'override', 'const', 'new', 'private', 'protected', ...(kind === 'interface' ? ['abstract', 'static'] : m.static ? ['abstract'] : [])); if (is('<')) cerr('unsupported', t().line, name + '<...>');
    const cls = { name, kind, line: s.line, s: s.s, abs: !!m.abstract, static: !!m.static, open: !!m.public, bases: [], fields: [], methods: [], ctors: [] };
    if (opt(':')) do { const q = t(); if (q.k !== 'id') cerr('needName', q.line, String(q.v)); if (WORDS.has(q.v) && q.v !== 'object') cerr(PRIM.includes(q.v) ? 'badBase' : 'needName', q.line, String(q.v)); p++; if (is('<')) cerr('unsupported', q.line, q.v + '<...>'); cls.bases.push({ name: ALIAS[q.v] || q.v, line: q.line }); } while (opt(','));
    cls.e = prevEnd(); eat('{'); while (!is('}')) { if (t().k === 'eof') cerr('needBrace', t().line); member(cls); } eat('}'); classes.push(cls);
  }
  function member(cls) {
    const s = t(), m = mods(); if (is(';')) cerr('strayMember', t().line);
    if (is('class') || is('interface')) cerr('unsupported', s.line, 'class { class { } }');
    if (t().k === 'id' && isAt(p + 1, '(') && !WORDS.has(t().v)) {
      const name = t().v; if (name !== cls.name) cerr(s === t() ? 'codeOutside' : 'ctorName', s.line, name, cls.name); p++; only(m, 'ctor', 'virtual', 'override', 'abstract', 'new', 'const');
      const ps = params(); let init = null;
      if (opt(':')) { const q = t(); if (!is('base') && !is('this')) cerr('expected', q.line, 'base', String(q.v)); p++; init = node('init', q, { to: q.v, args: list() }); init.e = prevEnd(); }
      const he = prevEnd(), body = block(); cls.ctors.push(node('ctor', s, { name, ps, init, body, cls, he, acc: m.acc, decl: m.decl, said: m.said, static: !!m.static })); return;
    }
    const inside = ['if', 'for', 'while', 'return', 'else'].includes(t().v) && t().k === 'id'; if (inside || t().k !== 'id') cerr('codeOutside', t().line);
    const ret = is('void') ? (p++, 'void') : parseType();
    if (t().k !== 'id' || WORDS.has(t().v)) cerr(t().k === 'op' && ['.', '=', '+=', '-=', '++', '--', '['].includes(t().v) ? 'codeOutside' : 'needName', t().line, String(t().v));
    if (isAt(p + 1, '(')) return method(s, m, ret, cls);
    if (isAt(p + 1, '{') || isAt(p + 1, '=>')) cerr('unsupported', t().line, `${ret} ${t().v} { get; set; }`);
    if (cls.kind === 'interface') cerr('fieldInInterface', s.line, t().v);
    only(m, 'field', 'virtual', 'override', 'abstract', ...(m.const ? ['static'] : []));
    vars(ret, m.const, s).forEach(v => cls.fields.push(Object.assign(v, { ty: ret, cls, acc: m.acc, decl: m.decl, said: m.said, static: !!(m.static || m.const), fixed: !!m.const }))); eat(';');
  }
  const atMethod = () => { let q = p, m = false; while (T[q].k === 'id' && MODS.includes(T[q].v) && T[q].v !== 'new' && T[q].v !== 'const') { q++; m = true; } if (m || isAt(q, 'void')) return true; const r = typeAt(q); return !!r && T[r.q].k === 'id' && isAt(r.q + 1, '('); };
  function top(inSpace) {
    while (t().k !== 'eof' && !(inSpace && is('}'))) {
      if (is('using')) { while (!opt(';')) { if (t().k === 'eof') cerr('needSemicolon', prevLine()); p++; } continue; }
      if (is('namespace')) { p++; ident(); while (opt('.')) ident(); if (opt(';')) continue; eat('{'); top(true); eat('}'); continue; }
      let q = p; while (T[q].k === 'id' && MODS.includes(T[q].v)) q++;
      if (isAt(q, 'class') || isAt(q, 'interface')) { const s = t(); classDecl(mods(), s); continue; }
      if (atMethod()) { const s = t(), m = mods(); if (t().k === 'id' && isAt(p + 1, '(')) cerr('ctorName', s.line, t().v, ''); const ret = is('void') ? (p++, 'void') : parseType(); if (!isAt(p + 1, '(')) cerr('fieldOutside', s.line, String(t().v)); method(s, m, ret, loose); if (!m.static) cerr('needStatic', s.line, loose.methods[loose.methods.length - 1].name); } else if (inSpace) cerr('codeOutside', t().line); else main.push(stmt());
    }
  }
  top(false);
  return { classes, loose, main, src };
}

// ---------------------------------------------------------------- types and members
const isVal = ty => VALUE.includes(ty), isNum = ty => ty === 'int' || ty === 'double', numLike = ty => isNum(ty) || ty === 'char';
const elOf = ty => ty.replace(/\[.*/, ''), rankOf = ty => ty.slice(elOf(ty).length);
const M1 = (ret, ...ps) => ({ ret, ps });
const STR = dict({
  Substring: [M1('string', 'int'), M1('string', 'int', 'int')], IndexOf: [M1('int', 'char'), M1('int', 'string'), M1('int', 'char', 'int'), M1('int', 'string', 'int')], LastIndexOf: [M1('int', 'char'), M1('int', 'string'), M1('int', 'char', 'int')],
  Contains: [M1('bool', 'string'), M1('bool', 'char')], ToUpper: [M1('string')], ToLower: [M1('string')], Equals: [M1('bool', 'string'), M1('bool', 'object')],
  CompareTo: [M1('int', 'string')], ToString: [M1('string')], Trim: [M1('string')], StartsWith: [M1('bool', 'string'), M1('bool', 'char')], EndsWith: [M1('bool', 'string'), M1('bool', 'char')], Split: [M1('string[]', 'char'), M1('string[]')],
});
const LIB = dict({
  'int.Parse': [M1('int', 'string')], 'double.Parse': [M1('double', 'string')], 'char.Parse': [M1('char', 'string')], 'bool.Parse': [M1('bool', 'string')],
  'Math.Abs': [M1('int', 'int'), M1('double', 'double')], 'Math.Max': [M1('int', 'int', 'int'), M1('double', 'double', 'double')], 'Math.Min': [M1('int', 'int', 'int'), M1('double', 'double', 'double')],
  'Math.Pow': [M1('double', 'double', 'double')], 'Math.Sqrt': [M1('double', 'double')], 'Math.Round': [M1('double', 'double'), M1('double', 'double', 'int')],
  'Math.Floor': [M1('double', 'double')], 'Math.Ceiling': [M1('double', 'double')], 'Console.ReadLine': [M1('string')],
});
const CONST = dict({ 'int.MaxValue': ['int', 2147483647], 'int.MinValue': ['int', -2147483648], 'double.MaxValue': ['double', Number.MAX_VALUE], 'double.MinValue': ['double', -Number.MAX_VALUE], 'Math.PI': ['double', Math.PI] });
// The methods of a value that is not an object of the student's classes
const METHODS = ty => ty === 'string' ? STR : ty.endsWith(']') ? dict({ GetLength: [M1('int', 'int')], Equals: [M1('bool', 'object')], ToString: [M1('string')] })
  : ty === 'Random' ? dict({ Next: [M1('int', 'int', 'int'), M1('int', 'int'), M1('int')], NextDouble: [M1('double')], Equals: [M1('bool', 'object')], ToString: [M1('string')] })
  : isVal(ty) ? dict({ ToString: [M1('string')], CompareTo: [M1('int', ty)], Equals: [M1('bool', ty), M1('bool', 'object')] }) : dict({});
const LIBS = ['Math', 'Console', 'Convert', 'Array'];
// Real C# that the simulator does not know: the student must read this and not that there is no such method. A number: the other forms of a known method, with so many arguments or more.
const REAL = dict({
  string: 'Replace Insert Remove PadLeft PadRight TrimStart TrimEnd ToCharArray IsNullOrEmpty IsNullOrWhiteSpace Join Format Concat Compare IndexOfAny Empty IndexOf:3 LastIndexOf:2 Split:1 Trim:1 ToUpper:1 ToLower:1 StartsWith:2 EndsWith:2 Contains:2 Equals:2',
  Math: 'Truncate Sign Sin Cos Tan Asin Acos Atan Atan2 Log Log10 Log2 Exp Cbrt Clamp DivRem E Round:2', Console: 'Clear ReadKey Read Beep SetCursorPosition ForegroundColor BackgroundColor ResetColor',
  int: 'TryParse Parse:2 ToString:1', double: 'TryParse NaN PositiveInfinity NegativeInfinity Epsilon IsNaN Parse:2 ToString:1', bool: 'TryParse', Random: 'NextInt64 NextBytes',
  char: 'IsDigit IsLetter IsUpper IsLower IsLetterOrDigit IsWhiteSpace IsPunctuation ToUpper ToLower GetNumericValue', any: 'GetType GetHashCode MemberwiseClone ReferenceEquals', array: 'Clone CopyTo Rank',
});
const isReal = (ty, name, n) => [REAL[ty] || '', REAL.any, ty.endsWith(']') ? REAL.array : ''].join(' ').split(' ').some(q => { const [a, k] = q.split(':'); return a === name && (k === undefined ? n === undefined : n >= +k); }); // without n: a name that is not known at all

// What C# knows without any class of the student: object with two virtual methods, and IComparable.
function builtin() {
  const mk = (name, kind, ...ms) => { const c = { name, kind, builtin: true, open: true, bases: [], base: null, ifaces: [], fields: [], ctors: [], methods: [] }; ms.forEach(([n, ret, ...ps]) => c.methods.push({ name: n, ret, ps: ps.map((ty, i) => ({ ty, name: 'arg' + i })), cls: c, acc: 'public', static: false, virt: kind === 'class', abs: kind !== 'class', ovr: false, native: true, line: 0 })); return c; };
  return { object: mk('object', 'class', ['ToString', 'string'], ['Equals', 'bool', 'object']), IComparable: mk('IComparable', 'interface', ['CompareTo', 'int', 'object']) };
}
const same = (a, b) => a.length === b.length && a.every((q, i) => q.ty === b[i].ty);
const sigOf = m => `${m.name}(${m.ps.map(q => q.ty).join(', ')})`;
const label = m => (m.cls.name ? m.cls.name + '.' : '') + sigOf(m);

class World {
  constructor(prog) { this.K = Object.assign(Object.create(null), builtin()); this.loose = prog.loose; this.list = prog.classes; }
  has(n) { return n in this.K; }
  chain(n) { const r = []; let c = this.K[n]; if (c && c.kind === 'interface') return [c]; while (c) { r.push(c); c = c.base ? this.K[c.base] : null; } return r; }
  ifaces(n) { const r = new Set(), add = i => { if (!r.has(i)) { r.add(i); this.K[i].ifaces.forEach(add); } }; const c = this.K[n]; if (c && c.kind === 'interface') add(n); else this.chain(n).forEach(q => q.ifaces.forEach(add)); return r; }
  // Is every value of type a also a b, without any change? (reference conversion upwards)
  sub(a, b) {
    if (a === b) return true; if (isVal(b)) return false; if (a === 'null') return true; if (isVal(a) || a === 'void') return false;
    if (b === 'object') return true;
    if (a === 'Random') return false;
    if (a.endsWith(']') || b.endsWith(']')) return a.endsWith(']') && b.endsWith(']') && rankOf(a) === rankOf(b) && !isVal(elOf(a)) && this.sub(elOf(a), elOf(b));
    if (a === 'string') return b === 'IComparable'; if (!this.has(a) || !this.has(b)) return false;
    return this.chain(a).includes(this.K[b]) || this.ifaces(a).has(b);
  }
  // implicit conversion: numbers, upwards, or a value put into object / IComparable (boxing)
  fits(a, b) { return a === b || (b === 'double' && numLike(a)) || (b === 'int' && a === 'char') || (isVal(a) ? b === 'object' || b === 'IComparable' : this.sub(a, b)); }
  castable(a, b) {
    if (this.fits(a, b) || (numLike(a) && numLike(b))) return true; if (a === 'void' || a === 'null' || a === 'Random') return false;
    if (isVal(b)) return a === 'object' || a === 'IComparable'; if (isVal(a)) return false; if (this.sub(b, a)) return true;
    if (a.endsWith(']') && b.endsWith(']')) return rankOf(a) === rankOf(b) && !isVal(elOf(a)) && !isVal(elOf(b)) && this.castable(elOf(a), elOf(b));
    const A = this.K[a], B = this.K[b]; return !!A && !!B && (A.kind === 'interface' || B.kind === 'interface');
  }
  // C# compares candidates argument by argument: identity first, then the more special type
  pick(list, tys) {
    const ps = m => m.ps.map(q => q.ty || q), fit = list.filter(m => m.ps.length === tys.length && ps(m).every((q, i) => this.fits(tys[i], q)));
    const cmp = (f, a, b) => a === b ? 0 : f === a ? 1 : f === b ? -1 : this.fits(a, b) && !this.fits(b, a) ? 1 : this.fits(b, a) && !this.fits(a, b) ? -1 : 0;
    const better = (m, n) => { const c = tys.map((f, i) => cmp(f, ps(m)[i], ps(n)[i])); return c.every(x => x >= 0) && c.some(x => x > 0); };
    const best = fit.filter(m => fit.every(n => n === m || better(m, n))); return { m: best[0] || null, clash: fit.length > 1 && !best.length ? fit : null };
  }
  // The body that runs for a virtual method when the object is really a `n`: the last override
  impl(n, slot) { return this.chain(n).flatMap(c => c.methods).find(m => m === slot || m.slot === slot) || slot; }
  // The method that fulfils a method of an interface
  fulfil(n, im) {
    const C = this.chain(n), from = Math.max(0, C.findIndex(c => c.ifaces.some(i => i === im.cls.name || this.ifaces(i).has(im.cls.name))));
    return C.slice(from).flatMap(c => c.methods).find(m => m.name === im.name && same(m.ps, im.ps) && m.ret === im.ret && !m.static && (m.decl || m.acc) === 'public') || null;
  }
}

// ---------------------------------------------------------------- type checker (annotates every expression with .ty)
function checker(prog) {
  const W = prog.world, K = W.K; let scopes, ret, me, inStatic, free = false;
  const find = n => { for (let i = scopes.length - 1; i >= 0; i--) if (n in scopes[i]) return scopes[i][n]; return null; };
  // C# also refuses a name that a block inside this one has already used, although that block is closed (CS0136)
  const USED = Symbol('used'), FIXED = Symbol('const'), LATER = Symbol('later');
  // In the whole block a name means the variable of the block, also in the lines before its definition
  const all = list => { scopes[scopes.length - 1][LATER] = new Set(list.flatMap(s => s.type === 'decl' ? s.vars.map(v => v.name) : [])); list.forEach(st); };
  // The value of an expression that the compiler already knows, or undefined. Called after the types of the expression are known.
  function fold(e) {
    switch (e.type) {
      case 'lit': return e.v;
      case 'null': return null;
      case 'paren': return e.x.k;
      case 'interp': return e.parts.every((x, i) => i % 2 === 0 || x.ty === 'string' && x.k !== undefined) ? e.parts.map((x, i) => i % 2 ? x.k || '' : x).join('') : undefined;
      case 'name': if (e.field) return e.field.fixed ? constOf(e.field) : undefined; for (let i = scopes.length - 1; i >= 0; i--) if (e.name in scopes[i]) return scopes[i][FIXED] ? scopes[i][FIXED].get(e.name) : undefined; return undefined;
      case 'member': return e.constant !== undefined ? e.constant : e.field && e.field.fixed ? constOf(e.field) : undefined;
      case 'unary': {
        if (e.op === '-' && e.x.type === 'lit' && e.x.v === 2147483648) return -2147483648; const v = e.x.k; if (v === undefined) return undefined;
        if (e.op === '!') return !v; if (e.op !== '-') return v; if (e.ty === 'int' && v === -2147483648) cerr('overflowConst', e.line); return e.ty === 'int' ? 0 - v : -v;
      }
      case 'cast': {
        const v = e.x.k; if (v === undefined || e.mode === 'same') return v; if (e.mode === 'ref') return v === null ? null : undefined; if (e.mode !== 'number') return undefined;
        const n = e.to === 'double' ? v : Math.trunc(v); if (e.to === 'int' && !(n >= -2147483648 && n <= 2147483647) || e.to === 'char' && !(n >= 0 && n <= 65535)) cerr('castConst', e.line, e.to); return e.to === 'double' ? n : n + 0;
      }
      case 'bin': {
        const x = e.a.k, y = e.b.k, A = e.a.ty, B = e.b.ty; if (x === undefined || y === undefined) return undefined; // x / 0 with a variable is an error of run time
        switch (e.op) { case '&&': return x && y; case '||': return x || y; case '==': return x === y; case '!=': return x !== y; case '<': return x < y; case '>': return x > y; case '<=': return x <= y; case '>=': return x >= y; }
        if (e.ty === 'string') return (A === 'string' || A === 'null') && (B === 'string' || B === 'null') ? (x || '') + (y || '') : undefined;
        if (e.ty === 'int' && '/%'.includes(e.op) && y === 0) cerr('divConst', e.line);
        const v = { '+': x + y, '-': x - y, '*': x * y, '/': x / y, '%': x % y }[e.op]; if (e.ty === 'double') return v;
        const n = Math.trunc(v) + 0; if (n > 2147483647 || n < -2147483648) cerr('overflowConst', e.line); return n;
      }
    }
    return undefined;
  }
  // A constant field may use constants that are written after it, also in other classes
  function constOf(f) {
    if (f.busy) cerr('constCircle', f.line, f.name); if (f.k !== undefined) return f.k;
    const old = [me, inStatic, scopes]; f.busy = true; me = f.cls; inStatic = true; scopes = [dict()]; f.k = constant(f, f.ty); [me, inStatic, scopes] = old; f.busy = false; return f.k;
  }
  function constant(v, ty) { want(v.init, ty, v.line); if (v.init.k === undefined) cerr('notConst', v.line, v.name); if (v.init.k !== null && !isVal(ty) && ty !== 'string') cerr('constObject', v.line, v.name, ty); return v.init.k; }
  const isConst = n => { for (let i = scopes.length - 1; i >= 0; i--) if (n in scopes[i]) return !!(scopes[i][FIXED] && scopes[i][FIXED].has(n)); return false; };
  const declare = (n, ty, line) => { const q = scopes[scopes.length - 1][USED]; if (find(n) || q && q.has(n)) cerr('duplicate', line, n); scopes[scopes.length - 1][n] = ty; const w = scopes[scopes.length - 1][LATER]; if (w) w.delete(n); };
  const typeOk = (ty, line) => { const n = elOf(ty); if (!(PRIM.includes(n) || n === 'Random' || W.has(n))) cerr('unknownType', line, n); if (W.has(n) && K[n].static) cerr('staticType', line, n); };
  function convert(e, g, ty, line) { // checks that an expression of type g may stand where ty is needed
    if (!W.fits(g, ty)) {
      if (ty === 'int' && g === 'double') cerr('doubleToInt', line); if (ty === 'char' && g === 'int') cerr('intToChar', line);
      if (g !== 'void' && !isVal(g) && !isVal(ty) && W.castable(g, ty)) cerr('needCast', line, g, ty); if (isVal(ty) && !isVal(g) && W.castable(g, ty)) cerr('needUnbox', line, g, ty);
      if (g === 'null') cerr('nullToValue', line, ty); cerr('cannotConvert', line, g, ty);
    }
    if (isVal(g) && !isVal(ty)) e.box = g; return ty;
  }
  // A whole number that is too big for int may still stand where a double is needed: double d = 3000000000;
  const big = e => { while (e.type === 'paren' || e.type === 'unary' && e.op !== '!') e = e.x; return e.type === 'lit' && e.ty === 'int' && e.v > 2147483647 ? e : null; };
  const wide = (e, ty) => { const q = ty === 'double' && big(e); if (q) q.ty = 'double'; };
  const want = (e, ty, line) => { wide(e, ty); return convert(e, ex(e), ty, line || e.line); };
  // private: only inside the class. protected: also in derived classes, but only through an object of that derived class
  function sees(m, through) {
    if (free || m.acc === 'public' || m.cls === me) return true; if (m.acc === 'private' || !me || !me.name) return false;
    return W.chain(me.name).includes(m.cls) && (m.static || through === null || W.sub(through, me.name));
  }
  const hidden = (m, line, through) => cerr(m.acc === 'protected' && me && me.name && W.chain(me.name).includes(m.cls) ? 'protectedVia' : 'noAccess', line, m.name, m.cls.name, m.acc, through);
  function field(ty, name, line, through) {
    let no = null; for (const c of W.chain(ty)) { const f = c.fields.find(q => q.name === name); if (f) { if (sees(f, through)) return f; no = no || f; } }
    if (no) hidden(no, line, ty); return null;
  }
  // Step 1 of a call (compile time): only the static types count. The most derived class that has a fitting method wins;
  // an override belongs to the class that first declared the method.
  function methodOf(ty, name, tys, line, through) {
    const levels = K[ty] && K[ty].kind === 'interface' ? [[...W.ifaces(ty)].flatMap(i => K[i].methods), K.object.methods] : (ty === '' ? [prog.loose] : W.chain(ty)).map(c => c.methods);
    const all = [], no = [];
    for (const L of levels) {
      const M = L.filter(m => m.name === name && !m.ovr), see = M.filter(m => sees(m, through)); all.push(...see); no.push(...M.filter(m => !see.includes(m)));
      const { m, clash } = W.pick(see, tys); if (clash) cerr('ambiguous', line, name, clash.map(label).join(' / ')); if (m) return m;
    }
    if (!all.length) { if (no.length) hidden(no[0], line, ty); return null; }
    if (!all.some(m => m.ps.length === tys.length)) cerr('argCount', line, name, [...new Set(all.map(m => m.ps.length))].join('/'), tys.length);
    cerr('argType', line, name, tys.join(', '), all.map(sigOf).join(' / '));
  }
  const below = (ty, f) => W.list.find(c => c.name !== ty && W.has(ty) && W.sub(c.name, ty) && f(c)); // a derived class that has the missing member
  const missing = (e, ty, isCall) => { if (isCall && field(ty, e.name, e.line, ty)) cerr('notMethod', e.line, e.name); const d = W.has(ty) && below(ty, c => (isCall ? c.methods : c.fields).some(m => m.name === e.name)); d ? cerr('onlyDerived', e.line, e.name, ty, d.name) : cerr('noMember', e.line, e.name, ty); };
  const needThis = (m, line) => { if (!m.static && inStatic) cerr('needObject', line, m.name); };
  // The left side of a dot when it is the name of a type and not of a variable
  function typeName(x) {
    if (x.type !== 'name' || find(x.name)) return null; const n = x.name; if (me && me.name && W.chain(me.name).some(c => c.fields.some(f => f.name === n && sees(f, null)))) return null;
    return PRIM.includes(n) || LIBS.includes(n) || W.has(n) ? n : null;
  }
  function ex(e) { e.ty = ex0(e); e.k = fold(e); return e.ty; }
  function ex0(e) {
    switch (e.type) {
      case 'lit': if (e.ty === 'int' && e.v > 2147483647) cerr('intRange', e.line, String(e.v)); return e.ty;
      case 'null': return 'null';
      case 'paren': return ex(e.x);
      case 'interp': e.parts.forEach((x, i) => { if (i % 2 && ex(x) === 'void') cerr('voidValue', x.line); }); return 'string';
      case 'this': if (inStatic || !me.name) cerr('thisStatic', e.line); return me.name;
      case 'base': if (inStatic || !me.name) cerr('thisStatic', e.line); return me.base;
      case 'name': {
        const ty = find(e.name); if (ty) { e.local = true; return ty; }
        if (scopes.some(q => q[LATER] && q[LATER].has(e.name))) cerr('tooEarly', e.line, e.name);
        if (me && me.name) { const f = field(me.name, e.name, e.line, null); if (f) { needThis(f, e.line); e.field = f; return f.ty; } }
        if (W.has(e.name)) cerr('typeAsValue', e.line, e.name);
        const own = me && (me.name ? W.chain(me.name) : [me]); if (own && own.some(c => c.methods.some(m => m.name === e.name))) cerr('needParens', e.line, e.name); return cerr('unknownName', e.line, e.name);
      }
      case 'newrnd': return 'Random';
      case 'new': {
        if (e.cls === 'string') {
          const q = e.args.map(ex), good = q.length === 1 ? q[0] === 'char[]' : q.length === 2 && q[0] === 'char' && W.fits(q[1], 'int');
          if (!good) cerr('unsupported', e.line, `new string(${q.join(', ')})`); return 'string';
        }
        typeOk(e.cls, e.line); const c = K[e.cls]; if (!c) cerr('unsupported', e.line, 'new ' + e.cls + '(...)'); if (c.kind === 'interface' || c.abs) cerr('newAbstract', e.line, c.name, c.kind);
        if (c.builtin) cerr('unsupported', e.line, 'new ' + c.name + '()');
        e.ctor = ctorOf(c, e.args, e.line, 'new'); return c.name;
      }
      case 'newarr': typeOk(e.el, e.line); e.dims.forEach(d => { want(d, 'int'); if (d.k < 0) cerr('negConst', e.line); }); return e.el + (e.dims.length === 2 ? '[,]' : '[]');
      case 'arrlit': {
        const two = e.items.length ? Array.isArray(e.items[0]) : e.rank === 2; if (e.rank && two !== (e.rank === 2) || e.items.some(r => Array.isArray(r) !== two || two && r.some(Array.isArray))) cerr('arrayRank', e.line); let el = e.el; const all = two ? e.items.flat() : e.items;
        if (!el) { const ts = [...new Set(all.map(ex))]; el = ts.find(q => ts.every(z => W.fits(z, q))); if (!el || el === 'null') cerr('arrayType', e.line); } typeOk(el, e.line);
        all.forEach(x => want(x, el)); if (two && e.items.some(r => r.length !== e.items[0].length)) cerr('raggedArray', e.line);
        (e.dims || []).forEach((d, i) => { want(d, 'int'); if (d.k === undefined) cerr('constSize', e.line); const n = i ? (e.items[0] || []).length : e.items.length; if (d.k !== n) cerr('arraySize', e.line, d.k, n); });
        e.elt = el; return el + (two ? '[,]' : '[]');
      }
      case 'cast': {
        typeOk(e.to, e.line); const g = ex(e.x); if (g === 'null' ? isVal(e.to) : !W.castable(g, e.to)) cerr('badCast', e.line, g, e.to);
        e.mode = g === e.to ? 'same' : isVal(g) ? (isVal(e.to) ? 'number' : 'box') : isVal(e.to) ? 'unbox' : 'ref'; return e.to;
      }
      case 'is': { typeOk(e.to, e.line); const g = ex(e.x); if (g === 'void' || g === 'null') cerr('badIs', e.line, g); return 'bool'; }
      case 'as': { typeOk(e.to, e.line); const g = ex(e.x); if (isVal(e.to)) cerr('asValue', e.line, e.to); if (g !== 'null' && !W.castable(g, e.to)) cerr('badCast', e.line, g, e.to); if (isVal(g)) e.boxed = g; return e.to; }
      case 'unary': {
        if (e.op === '-' && e.x.type === 'lit' && e.x.ty === 'int' && e.x.v === 2147483648) { return 'int'; }
        const g = ex(e.x); if (e.op === '!') { if (g !== 'bool') cerr('badOp1', e.line, '!', g); return 'bool'; }
        if (!numLike(g)) cerr('badOp1', e.line, e.op, g); return g === 'char' ? 'int' : g;
      }
      case 'incdec': { const g = ex(e.x); target(e.x); if (!numLike(g)) cerr('badOp1', e.line, e.op, g); return g; }
      case 'bin': {
        const swap = big(e.a) && !big(e.b), [x, y] = swap ? [e.b, e.a] : [e.a, e.b], g = ex(x); wide(y, g); const q = ex(y);
        return swap ? binTy(e.op, q, g, e.line) : binTy(e.op, g, q, e.line);
      }
      case 'index': {
        const g = ex(e.x); e.idx.forEach(i => { const q = ex(i); if (!W.fits(q, 'int')) cerr(q === 'double' ? 'doubleToInt' : 'cannotConvert', i.line, q, 'int'); });
        if (g === 'string' && e.idx.length === 1) return 'char';
        if (g.endsWith('[]') && e.idx.length === 1) return g.slice(0, -2);
        if (g.endsWith('[,]') && e.idx.length === 2) return g.slice(0, -3);
        return cerr('badIndexing', e.line, g);
      }
      case 'member': {
        const r = typeName(e.x);
        if (r) {
          const c = CONST[r + '.' + e.name]; if (c) { e.constant = c[1]; return c[0]; } if (r === 'string' && e.name === 'Length') cerr('viaClass', e.line, e.name, r); if (!W.has(r)) cerr(isReal(r, e.name) ? 'unsupported' : LIB[r + '.' + e.name] || /^Console\.Write(Line)?$/.test(r + '.' + e.name) ? 'needParens' : 'noMember', e.line, isReal(r, e.name) ? r + '.' + e.name : e.name, r);
          const f = field(r, e.name, e.line, null); if (!f) { if (W.chain(r).some(q => q.methods.some(m => m.name === e.name))) cerr('needParens', e.line, e.name); missing(e, r, false); }
          if (!f.static) cerr('viaClass', e.line, e.name, r); e.field = f; return f.ty;
        }
        const g = ex(e.x), base = e.x.type === 'base'; if (e.name === 'Length' && (g === 'string' || g.includes('['))) return 'int';
        if (W.has(g)) {
          const f = field(g, e.name, e.line, base ? null : g); if (f) { if (f.static) cerr('staticViaObject', e.line, e.name, f.cls.name); e.field = f; return f.ty; }
          if (W.chain(g).some(q => q.methods.some(m => m.name === e.name))) cerr('needParens', e.line, e.name); missing(e, g, false);
        }
        return cerr(e.name === 'length' ? 'caseLength' : METHODS(g)[e.name] ? 'needParens' : isReal(g, e.name) ? 'unsupported' : 'noMember', e.line, e.name, g);
      }
      case 'call': return call(e);
    }
  }
  function ctorOf(c, args, line, how) {
    const tys = args.map(ex); if (tys.includes('void')) cerr('voidValue', line);
    if (!c.ctors.length) { if (args.length) cerr('ctorArgs', line, c.name, '0', tys.length); return null; }
    const see = c.ctors.filter(m => free || m.acc === 'public' || m.cls === me || (how !== 'new' && m.acc === 'protected')), { m, clash } = W.pick(see, tys); if (clash) cerr('ambiguous', line, c.name, clash.map(sigOf).join(' / '));
    if (!m) {
      if (W.pick(c.ctors, tys).m) cerr('noAccess', line, c.name, c.name, W.pick(c.ctors, tys).m.acc);
      if (how === 'implicit') cerr('baseCtor', line, c.name); const n = see.filter(q => q.ps.length === tys.length); if (!n.length) cerr(how === 'new' && !tys.length ? 'noDefaultCtor' : 'ctorArgs', line, c.name, [...new Set(see.map(q => q.ps.length))].join('/'), tys.length);
      cerr('argType', line, c.name, tys.join(', '), n.map(sigOf).join(' / '));
    }
    args.forEach((a, i) => convert(a, tys[i], m.ps[i].ty, a.line)); return m;
  }
  function binTy(op, a, b, line) {
    const bad = () => cerr('badOp2', line, op, a, b); if (a === 'void' || b === 'void') cerr('voidValue', line);
    if (op === '&&' || op === '||') { if (a !== 'bool' || b !== 'bool') bad(); return 'bool'; }
    if (op === '==' || op === '!=') {
      if (numLike(a) && numLike(b) || a === b || (a === 'null' || b === 'null')) return 'bool'; if (isVal(a) || isVal(b)) bad();
      const face = q => W.has(q) && K[q].kind === 'interface', cls = q => W.has(q); if (!(W.sub(a, b) || W.sub(b, a) || (cls(a) && cls(b) && (face(a) || face(b))))) bad(); return 'bool';
    }
    if (['<', '>', '<=', '>='].includes(op)) { if (!numLike(a) || !numLike(b)) bad(); return 'bool'; }
    if (op === '+' && (a === 'string' || b === 'string')) return 'string';
    if (!numLike(a) || !numLike(b)) bad();
    return a === 'double' || b === 'double' ? 'double' : 'int';
  }
  function target(x) {
    while (x.type === 'paren') x = x.x;
    if (x.type === 'index' && x.x.ty === 'string') cerr('stringReadOnly', x.line);
    if (x.type === 'member' && !x.field) cerr(x.name === 'Length' ? 'lengthReadOnly' : 'badTarget', x.line);
    if (x.type === 'this') cerr('thisReadOnly', x.line);
    if (!['name', 'index', 'member'].includes(x.type)) cerr('badTarget', x.line);
    if (x.field ? x.field.fixed : x.type === 'name' && isConst(x.name)) cerr('constAssign', x.line, x.name);
  }
  function call(e) {
    const f = e.f, args = () => { const tys = e.args.map(ex); if (tys.includes('void')) cerr('voidValue', e.line); return tys; };
    const user = (m, tys, from) => { e.m = m; e.pt = m.ps.map(q => q.ty); e.args.forEach((a, i) => convert(a, tys[i], e.pt[i], a.line)); return from && W.has(from) ? W.impl(from, m).ret : m.ret; }; // an override may return a more special type
    let list, name = f.name;
    if (f.type === 'name') { // a method of this class, or a method outside any class
      if (find(name)) cerr('notMethod', e.line, name); const m = methodOf(me ? me.name : '', name, args(), e.line, null);
      if (!m) { const c = W.list.find(q => q.methods.some(z => z.name === name && z.static)); c ? cerr('needClassName', e.line, name, c.name) : cerr('unknownMethod', e.line, name); } needThis(m, e.line); if (!m.static) e.self = true; return user(m, e.args.map(a => a.ty), me && me.name);
    }
    const r = typeName(f.x);
    if (r) {
      name = r + '.' + f.name;
      if (r === 'Console' && (f.name === 'WriteLine' || f.name === 'Write')) {
        e.lib = name; if (e.args.length > 1) cerr('unsupported', e.line, name + '(..., ...)'); if (!e.args.length && f.name === 'Write') cerr('argCount', e.line, name);
        if (args()[0] === 'null') cerr('ambiguous', e.line, name, 'null'); e.pt = e.args.map(a => a.ty); return 'void';
      }
      if (r === 'object' && f.name === 'Equals' && e.args.length === 2) { const tys = args(); e.lib = 'object.Equals'; e.pt = ['object', 'object']; e.args.forEach((a, i) => convert(a, tys[i], 'object', a.line)); return 'bool'; }
      if ((r === 'Convert' || r === 'Array') && !W.has(r) || isReal(r, f.name) && !W.has(r)) cerr('unsupported', e.line, name);
      if (LIB[name]) { list = LIB[name]; e.lib = name; }
      else if (W.has(r)) { const m = methodOf(r, f.name, args(), e.line, null); if (!m) missing(Object.assign({}, f, { line: e.line }), r, true); if (!m.static) cerr('viaClass', e.line, f.name, r); return user(m, e.args.map(a => a.ty)); }
      else cerr('noMember', e.line, f.name, r);
    } else {
      const g = ex(f.x); e.recv = g; if (isReal(g, f.name) && !(W.has(g) && W.chain(g).some(c => c.methods.some(m => m.name === f.name)))) cerr('unsupported', e.line, f.name + '(...)');
      if (W.has(g)) {
        const base = f.x.type === 'base', m = methodOf(g, f.name, args(), e.line, base ? null : g); if (!m) missing(Object.assign({}, f, { line: e.line }), g, true);
        if (m.static) cerr('staticViaObject', e.line, f.name, m.cls.name); if (base) { e.base = me.base; if (W.impl(me.base, m).abs) cerr('baseAbstract', e.line, f.name); } return user(m, e.args.map(a => a.ty), base ? me.base : g);
      }
      list = METHODS(g)[f.name];
      if (!list) cerr(f.name === 'Length' && (g === 'string' || g.endsWith(']')) ? 'notMethod' : 'noMember', e.line, f.name, g);
    }
    const tys = args(), { m } = W.pick(list, tys);
    if (!m) { if (isReal(r || e.recv, f.name, tys.length)) cerr('unsupported', e.line, name + '(' + tys.join(', ') + ')'); if (!list.some(q => q.ps.length === tys.length)) cerr('argCount', e.line, name, list.map(q => q.ps.length).join('/'), tys.length); cerr('argType', e.line, name, tys.join(', '), list.map(q => '(' + q.ps.join(', ') + ')').join(' / ')); }
    if (/^Math\.(Floor|Ceiling|Round)$/.test(name) && tys[0] !== 'double') cerr('ambiguousMath', e.line, name, tys[0]); // C# also has them for decimal
    e.pt = m.ps; e.args.forEach((a, i) => convert(a, tys[i], m.ps[i], a.line)); return m.ret;
  }
  const cond = c => { const g = ex(c); if (g !== 'bool') cerr('condBool', c.line, g); };
  const inner = fn => { scopes.push(dict()); fn(); const q = scopes.pop(), up = scopes[scopes.length - 1]; up[USED] = new Set([...up[USED] || [], ...q[USED] || [], ...Object.keys(q)]); };
  function st(s) {
    switch (s.type) {
      case 'block': inner(() => all(s.b)); break;
      case 'several': s.b.forEach(st); break;
      case 'decl': typeOk(s.ty, s.line); s.vars.forEach(v => { declare(v.name, s.ty, v.line); if (v.init) s.fixed ? constant(v, s.ty) : want(v.init, s.ty, v.line); /* the name already means the new variable: int x = x; */ if (s.fixed) { const q = scopes[scopes.length - 1]; (q[FIXED] = q[FIXED] || new Map()).set(v.name, v.init.k); } }); break;
      case 'assign': {
        const g = ex(s.x); target(s.x);
        if (s.op === '=') { want(s.v, g, s.line); if (s.x.type === 'name' && s.v.type === 'name' && s.x.name === s.v.name) prog.warn.push({ code: 'selfAssign', line: s.line, args: [s.x.name, !!(me && me.name && s.x.local && W.chain(me.name).some(c => c.fields.some(q => q.name === s.x.name)))] }); }
        else { wide(s.v, g); const q = ex(s.v), r = binTy(s.op[0], g, q, s.line); if (!W.fits(r, g) && !(g !== 'string' && W.fits(q, g))) cerr(r === 'double' ? 'doubleToInt' : 'cannotConvert', s.line, r, g); s.rt = r; }
        break;
      }
      case 'expr': ex(s.x); break;
      case 'if': cond(s.c); inner(() => st(s.a)); if (s.b) inner(() => st(s.b)); break;
      case 'while': cond(s.c); inner(() => st(s.b)); break;
      case 'for': inner(() => { if (s.init) st(s.init); if (s.c) cond(s.c); if (s.inc) st(s.inc); inner(() => st(s.b)); }); break;
      case 'return':
        if (ret === 'void') { if (s.x) cerr('returnInVoid', s.line); } else { if (!s.x) cerr('returnNeedsValue', s.line, ret); want(s.x, ret, s.line); } s.ty = ret; break;
    }
  }
  // Can the program go on after this statement? As in C#, only constant conditions are taken into account.
  const goesOn = s => { switch (s.type) { case 'return': return false; case 'block': case 'several': return s.b.every(goesOn); case 'if': return s.c.k !== false && goesOn(s.a) || s.c.k !== true && (!s.b || goesOn(s.b)); case 'while': return s.c.k !== true; case 'for': return !!s.c && s.c.k !== true; } return true; };

  // ---- a variable must have a value before it is read, on every path (C#: definite assignment)
  const ALL = { has: () => true }, join = (a, b) => a === ALL ? b : b === ALL ? a : new Set([...a].filter(x => b.has(x))), plus = (S, n) => S === ALL ? S : new Set(S).add(n), minus = (S, n) => { if (S === ALL) return S; const q = new Set(S); q.delete(n); return q; };
  function fe(e, S) {
    if (!e) return S;
    switch (e.type) {
      case 'name': if (e.local && !S.has(e.name)) cerr('unassigned', e.line, e.name); return S;
      case 'interp': return e.parts.reduce((s, x, i) => i % 2 ? fe(x, s) : s, S);
      case 'paren': case 'unary': case 'incdec': case 'cast': case 'is': case 'as': if (e.type === 'unary' && e.op === '!') { const [a, b] = fc(e, S); return join(a, b); } return fe(e.x, S);
      case 'member': return e.constant !== undefined || (e.field && e.field.static) ? S : fe(e.x, S);
      case 'bin': if (e.op === '&&' || e.op === '||') { const [a, b] = fc(e, S); return join(a, b); } return fe(e.b, fe(e.a, S));
      case 'index': return e.idx.reduce((s, x) => fe(x, s), fe(e.x, S));
      case 'call': return e.args.reduce((s, x) => fe(x, s), e.recv ? fe(e.f.x, S) : S);
      case 'new': return e.args.reduce((s, x) => fe(x, s), S); case 'newarr': return e.dims.reduce((s, x) => fe(x, s), S); case 'arrlit': return e.items.flat().reduce((s, x) => fe(x, s), S);
      default: return S;
    }
  }
  function fc(e, S) { // -> [when true, when false]
    if (e.type === 'paren') return fc(e.x, S); if (e.k !== undefined) return e.k ? [S, ALL] : [ALL, S]; if (e.type === 'unary' && e.op === '!') { const [a, b] = fc(e.x, S); return [b, a]; }
    if (e.type === 'bin' && e.op === '&&') { const [a, b] = fc(e.a, S), [c, d] = fc(e.b, a); return [c, join(b, d)]; } if (e.type === 'bin' && e.op === '||') { const [a, b] = fc(e.a, S), [c, d] = fc(e.b, b); return [join(a, c), d]; }
    const s = fe(e, S); return [s, s];
  }
  // A name ends with its block: after for (int i = ...) { } another i has no value yet
  const names = b => b.flatMap(x => x.type === 'decl' ? x.vars.map(v => v.name) : []), leave = (S, b) => { const q = names(b); return S === ALL || !q.length ? S : new Set([...S].filter(n => !q.includes(n))); };
  function fs(s, S) {
    switch (s.type) {
      case 'block': return leave(s.b.reduce((q, x) => fs(x, q), S), s.b);
      case 'decl': return s.vars.reduce((q, v) => v.init ? plus(fe(v.init, q), v.name) : minus(q, v.name), S);
      case 'assign': { let x = s.x; while (x.type === 'paren') x = x.x; if (s.op === '=' && x.type === 'name') return x.local ? plus(fe(s.v, S), x.name) : fe(s.v, S); return fe(s.v, fe(x, S)); }
      case 'expr': return fe(s.x, S);
      case 'if': { const [a, b] = fc(s.c, S); return join(fs(s.a, a), s.b ? fs(s.b, b) : b); }
      case 'while': { const [a, b] = fc(s.c, S); fs(s.b, a); return b; }
      case 'several': return s.b.reduce((q, x) => fs(x, q), S);
      case 'for': { const q = s.init ? fs(s.init, S) : S, [a, b] = s.c ? fc(s.c, q) : [q, ALL], z = fs(s.b, a); if (s.inc) fs(s.inc, z); return s.init ? leave(b, [s.init]) : b; }
      case 'return': fe(s.x, S); return ALL;
      default: return S;
    }
  }

  // ---- the classes themselves
  function hierarchy() {
    W.list.forEach(c => { if (W.has(c.name)) cerr('duplicateClass', c.line, c.name); K[c.name] = c; });
    W.list.forEach(c => {
      c.base = c.kind === 'class' ? 'object' : null; c.ifaces = [];
      c.bases.forEach((b, i) => {
        if (!W.has(b.name)) cerr('unknownType', b.line, b.name); const B = K[b.name];
        if (B.kind === 'interface') { if (c.ifaces.includes(b.name)) cerr('duplicateClass', b.line, b.name); c.ifaces.push(b.name); } else if (c.kind === 'interface') cerr('interfaceBase', b.line, c.name, b.name); else if (c.static) cerr('badBase', b.line, b.name); else if (B.static) cerr('staticBase', b.line, b.name); else if (i) cerr(K[c.bases[0].name].kind === 'interface' ? 'baseFirst' : 'twoBases', b.line, c.name, b.name); else c.base = b.name;
      });
    });
    W.list.forEach(c => { const seen = new Set(); const go = n => { if (seen.has(n)) return; seen.add(n); [K[n].base, ...K[n].ifaces].filter(Boolean).forEach(q => { if (q === c.name) cerr('circular', c.line, c.name); go(q); }); }; go(c.name); });
  }
  const opens = (ty, c, line, what) => { const n = elOf(ty); if (W.has(n) && !K[n].open) cerr('lessOpen', line, n, c.name, what || ''); };
  const outside = m => ['public', 'protected', 'protected internal'].includes(m.decl); // other programs may use it
  function members(c) {
    const names = new Map();
    c.fields.forEach(f => { f.key = c.name + '.' + f.name; if (f.ty === 'void') cerr('unknownType', f.line, 'void'); typeOk(f.ty, f.line); if (f.name === c.name) cerr('nameOfClass', f.line, f.name); if (names.has(f.name)) cerr('duplicateField', f.line, f.name); names.set(f.name, f); if (c.static && !f.static) cerr('inStaticClass', f.line, f.name); if (c.open && outside(f)) opens(f.ty, c, f.line); });
    c.methods.forEach(m => {
      if (c.kind === 'interface') { if (m.body) cerr('interfaceBody', m.line, m.name); m.acc = m.decl = 'public'; m.abs = true; }
      if (m.ret !== 'void') typeOk(m.ret, m.line); m.ps.forEach(q => typeOk(q.ty, m.line)); if (m.name === c.name) cerr('nameOfClass', m.line, m.name); if (names.has(m.name)) cerr('duplicateField', m.line, m.name);
      if (c.methods.some(q => q !== m && q.name === m.name && same(q.ps, m.ps))) cerr('duplicateMethod', m.line, m.name);
      if (c.static && !m.static) cerr('inStaticClass', m.line, m.name); if (c.open && outside(m)) [m.ret, ...m.ps.map(q => q.ty)].forEach(q => opens(q, c, m.line, m.name));
      if (c.kind === 'interface') return;
      if (m.static && (m.virt || m.ovr || m.abs)) cerr('staticVirtual', m.line, m.name); if (m.virt && m.ovr || m.abs && m.virt || m.ovr && m.hide) cerr('modifiers', m.line, m.name);
      if ((m.virt || m.abs) && m.acc === 'private') cerr('privateVirtual', m.line, m.name); if (m.abs && !c.abs) cerr('abstractInConcrete', m.line, m.name, c.name);
      if (m.abs && m.body) cerr('abstractBody', m.line, m.name); if (!m.abs && !m.body) cerr('noBody', m.line, m.name);
    });
    c.ctors.forEach(m => { if (m.static) cerr('unsupported', m.line, 'static ' + c.name + '()'); m.ps.forEach(q => typeOk(q.ty, m.line)); if (c.static || c.kind === 'interface') cerr('inStaticClass', m.line, c.name); if (c.ctors.some(q => q !== m && same(q.ps, m.ps))) cerr('duplicateMethod', m.line, m.name); if (c.open && outside(m)) m.ps.forEach(q => opens(q.ty, c, m.line, m.name)); });
  }
  function family(c) { // override, abstract and interfaces against the base classes
    if (c.kind === 'interface') return; const up = W.chain(c.base);
    if (c.open && !K[c.base].open) cerr('lessOpen', c.line, c.base, c.name, '');
    c.methods.forEach(m => {
      const old = up.flatMap(q => q.methods).filter(q => q.name === m.name && !q.ovr && same(q.ps, m.ps) && q.acc !== 'private')[0];
      if (m.ovr) {
        if (!old) { const near = up.flatMap(q => q.methods).find(q => q.name === m.name && !q.ovr); cerr('nothingToOverride', m.line, sigOf(m), near ? sigOf(near) : '', near ? near.cls.name : ''); }
        if (!old.virt && !old.abs) cerr('notVirtual', m.line, m.name, old.cls.name); if ((old.decl || old.acc) !== m.decl) cerr('overrideAccess', m.line, m.name, old.decl || old.acc);
        const last = W.impl(c.base, old); if (last.ret !== m.ret && !(!isVal(m.ret) && m.ret !== 'void' && last.ret !== 'void' && !isVal(last.ret) && W.sub(m.ret, last.ret))) cerr('overrideReturn', m.line, m.name, last.ret); m.slot = old;
      } else if (old && !m.hide) { if (W.impl(c.base, old).abs) cerr(c.abs ? 'hidesAbstract' : 'forgotOverride', m.line, m.name, old.cls.name); prog.warn.push({ code: 'hides', line: m.line, args: [m.name, old.cls.name, c.name, old.virt || old.abs] }); }
    });
    c.fields.forEach(f => { const o = up.flatMap(q => q.fields).find(q => q.name === f.name && q.acc !== 'private'); if (o) prog.warn.push({ code: 'hidesField', line: f.line, args: [f.name, o.cls.name, c.name] }); });
    if (!c.abs) up.flatMap(q => q.methods).filter(m => m.abs && m.cls.kind === 'class').forEach(m => { if (W.impl(c.name, m.slot || m).abs) cerr('mustOverride', c.line, c.name, sigOf(m), m.cls.name); });
    W.ifaces(c.name).forEach(i => { if (![...c.ifaces].some(q => q === i || W.ifaces(q).has(i))) return; K[i].methods.forEach(im => {
      if (W.fulfil(c.name, im)) return; const all = W.chain(c.name).flatMap(q => q.methods).filter(q => q.name === im.name), near = all.find(q => same(q.ps, im.ps)) || all[0], twin = near && same(near.ps, im.ps);
      if (twin && (near.decl || near.acc) === 'public' && !near.static && near.ret !== im.ret) cerr('interfaceReturn', near.line, near.name, im.ret, i); cerr(twin && (near.decl || near.acc) !== 'public' ? 'interfaceAccess' : 'mustImplement', c.line, c.name, sigOf(im), i, near ? sigOf(near) : '');
    }); });
  }
  function bodyOf(m, c, isStatic) {
    me = c; inStatic = isStatic; scopes = [dict()]; ret = m.ret || 'void'; m.ps.forEach(q => declare(q.name, q.ty, m.line)); let S = new Set(m.ps.map(q => q.name));
    if (m.type === 'ctor') {
      const B = K[c.base]; if (m.init) { inStatic = true; const to = m.init.to === 'this' ? c : B; m.init.ctor = to.builtin ? (m.init.args.length ? cerr('ctorArgs', m.init.line, to.name, '0', m.init.args.length) : null) : ctorOf(to, m.init.args, m.init.line, m.init.to); if (m.init.ctor === m) cerr('circular', m.init.line, c.name); m.init.args.forEach(a => { S = fe(a, S); }); inStatic = isStatic; }
      else m.up = B.builtin ? null : ctorOf(B, [], m.line, 'implicit');
    }
    all(m.body.b); if (m.type !== 'ctor' && m.ret !== 'void' && goesOn(m.body)) cerr('notAllPaths', m.line, m.name); m.body.b.reduce((q, x) => fs(x, q), S);
  }
  function program() {
    hierarchy(); W.list.forEach(members); prog.loose.base = null; prog.loose.ifaces = []; const deep = c => W.chain(c.name).length;
    [...W.list].sort((a, b) => deep(a) - deep(b)).forEach(family); prog.warn.sort((a, b) => a.line - b.line); // a base class first, also when it is written later: its overrides must be known
    prog.loose.methods.forEach(m => { if (m.ret !== 'void') typeOk(m.ret, m.line); m.ps.forEach(q => typeOk(q.ty, m.line)); if (!m.body) cerr('noBody', m.line, m.name); if (prog.loose.methods.some(q => q !== m && q.name === m.name && same(q.ps, m.ps))) cerr('duplicateMethod', m.line, m.name); });
    [...W.list, prog.loose].forEach(c => {
      c.fields.forEach(f => { if (f.fixed) constOf(f); else if (f.init) { me = c; inStatic = true; scopes = [dict()]; want(f.init, f.ty, f.line); } });
      if (c.kind === 'class' && c.name && !c.ctors.length && !c.static) { me = c; c.up = K[c.base].builtin ? null : ctorOf(K[c.base], [], c.line, 'implicit'); }
      c.ctors.forEach(m => bodyOf(m, c, false)); c.methods.forEach(m => { if (m.body) bodyOf(m, c, m.static); });
    });
    W.list.forEach(c => c.ctors.forEach(m => { const seen = [m]; for (let q = m; q.init && q.init.to === 'this' && q.init.ctor; ) { q = q.init.ctor; if (seen.includes(q)) cerr('circular', m.init.line, c.name); seen.push(q); } }));
    me = prog.loose; inStatic = true; scopes = [dict()]; ret = 'void'; all(prog.main); prog.main.reduce((q, x) => fs(x, q), new Set());
    const mains = [...prog.loose.methods, ...W.list.flatMap(c => c.methods)].filter(m => m.name === 'Main' && m.static && ['void', 'int'].includes(m.ret) && (!m.ps.length || m.ps.length === 1 && m.ps[0].ty === 'string[]')); if (!prog.main.length && mains.length > 1) cerr('twoMains', mains[1].line);
    prog.entry = prog.main.length ? null : mains[0] || null;
    prog.oop = W.list.some(c => c.kind === 'interface' || c.ctors.length || c.fields.some(f => !f.static) || c.methods.some(m => !m.static) || c.base !== 'object');
    return prog;
  }
  // For CS.watch: one expression, with the variables of a running method, and private members in sight
  const look = (e, vars, cls, isStatic) => { me = cls; inStatic = isStatic; free = true; scopes = [vars]; return ex(e); };
  return { program, look };
}

// ---------------------------------------------------------------- values
function dbl(v) {
  if (Number.isNaN(v)) return 'NaN'; if (!Number.isFinite(v)) return v > 0 ? '\u221E' : '-\u221E';
  if (Object.is(v, -0)) return '-0';
  const a = Math.abs(v); if (a !== 0 && (a >= 1e17 || a < 1e-4)) { const [m, x] = v.toExponential().split('e'); const n = Math.abs(+x); return m + 'E' + (+x < 0 ? '-' : '+') + (n < 10 ? '0' + n : n); }
  return String(v);
}
// Values: numbers and characters are JS numbers, a string is a JS string, null is null.
// An array is {id, a, d, ty}, an object {id, cls, f}, and a value inside an object variable is a box {box, ty, v}.
const NET = { int: 'Int32', double: 'Double', bool: 'Boolean', char: 'Char', string: 'String', object: 'Object' };
const typeOf = v => v === null || v === undefined ? null : typeof v === 'string' ? 'string' : v.box || v.a ? v.ty : v.rnd ? 'Random' : v.cls.name; // the actual type of what a pointer points to
const show = (v, ty) => v === null || v === undefined ? '' : v.box ? show(v.v, v.ty) : v.a ? (NET[elOf(v.ty)] ? 'System.' + NET[elOf(v.ty)] : elOf(v.ty)) + rankOf(v.ty) : v.rnd ? 'System.Random' : v.cls ? v.cls.name : ty === 'double' ? dbl(v) : ty === 'bool' ? (v ? 'True' : 'False') : ty === 'char' ? String.fromCharCode(v) : String(v);
const lit = (v, ty, around = []) => v === undefined ? '' : v === null ? 'null' : v.box ? lit(v.v, v.ty, around) : v.a ? around.includes(v) ? '{ ... }' : '{ ' + v.a.map(x => lit(x, elOf(v.ty), [...around, v])).join(', ') + ' }' : v.rnd ? 'Random' : v.cls ? '#' + v.id : typeof v === 'string' ? '"' + v + '"' : ty === 'char' ? "'" + String.fromCharCode(v) + "'" : ty === 'bool' ? String(v) : show(v, ty);
// A value as the lab compares it: null is not an empty text, 5, 5.0 and '5' in an object are different, and an array is its contents (s: what is printed)
const whole = (v, ty, s, around = []) => v === null ? 'null' : typeof v === 'string' ? `"${around.length ? v.replace(/[\\"]/g, '\\$&') : v}"` : v.box ? (v.ty === 'char' ? lit(v.v, 'char') : v.ty === 'double' ? show(v.v, 'double').replace(/^(-?\d+)$/, '$1.0') : show(v.v, v.ty)) : v.a ? around.includes(v) ? '{ ... }' : (v.d.length > 1 ? v.d.join(' x ') + ' ' : '') + '{ ' + v.a.map(x => whole(x, elOf(v.ty), null, [...around, v])).join(', ') + ' }' : ty === 'char' ? lit(v, ty) : s === null ? show(v, ty) : s;
const zero = ty => ty === 'bool' ? false : isVal(ty) ? 0 : null;
function even(x) { const r = half(x); return r === 0 && x < 0 ? -0 : r; } // C# prints -0 for Math.Round(-0.3)
function half(x) { const f = Math.floor(x), d = x - f; return d < 0.5 ? f : d > 0.5 ? f + 1 : f % 2 === 0 ? f : f + 1; }

// ---------------------------------------------------------------- machine: a generator that yields after every step
const DEEP = 12000, LONG = 1e6; // calls inside calls: real C# stops with a StackOverflowException between 11000 (many variables) and 18000; symbols in one text
function start(prog, inputs) {
  const W = prog.world, vm = { prog, out: '', inputs: (inputs || []).map(String), used: 0, frames: [], statics: {}, ids: 0 };
  const top = () => vm.frames[vm.frames.length - 1];
  const look = n => { const s = top().scopes; for (let i = s.length - 1; i >= 0; i--) if (n in s[i]) return s[i][n]; return null; };
  const need = (c, code, line, ...a) => { if (!c) rerr(code, line, ...a); };
  const text = x => prog.src.slice(x.s, x.e), short = (s, line) => { need(s.length <= LONG, 'tooBig', line); return s; }, write = (s, line) => { vm.out += s; vm.wrote = s; need(vm.out.length <= 2 * LONG, 'tooLong', line); };
  const arr = (ty, d, a) => ({ id: ++vm.ids, ty, d, a });
  function arith(op, a, b, ty, line) {
    if (ty === 'double') return op === '+' ? a + b : op === '-' ? a - b : op === '*' ? a * b : op === '/' ? a / b : a % b;
    if (op === '*') return Math.imul(a, b);
    if (op === '/' || op === '%') { need(b !== 0, 'divZero', line); need(b !== -1 || a !== -2147483648, 'overflow', line, '2147483648'); return op === '/' ? Math.trunc(a / b) | 0 : (a % b) | 0; }
    return op === '+' ? (a + b) | 0 : (a - b) | 0;
  }
  function number(v, from, to) { if (to === from || to === 'double') return v; if (from === 'double') v = Number.isNaN(v) ? 0 : Math.trunc(Math.min(2147483647, Math.max(-2147483648, v))); return to === 'char' ? v & 65535 : v | 0; }
  const isA = (v, ty) => { if (v === null) return false; const q = typeOf(v); return q === ty || (v.box ? ty === 'object' || ty === 'IComparable' : W.sub(q, ty)); };
  const nothing = (v, x, line) => { if (v === null) rerr('nullRef', line, x ? text(x) : ''); };
  // The place that an assignment changes. As in C#, null and wrong indexes are found when the value is stored.
  function* place(x) {
    while (x.type === 'paren') x = x.x;
    if (x.type === 'name' && !x.field) { const c = look(x.name); return { get: () => c.v, set: v => { c.v = v; } }; }
    if (x.field) {
      const f = x.field; if (f.static) yield fixed(f); if (f.static) return { get: () => vm.statics[f.key].v, set: v => { vm.statics[f.key].v = v; } };
      const o = x.type === 'name' ? top().self : yield ev(x.x), at = x.type === 'member' ? x.x : null;
      return { get: () => { nothing(o, at, x.line); return o.f[f.key]; }, set: v => { nothing(o, at, x.line); o.f[f.key] = v; } };
    }
    const A = yield ev(x.x), idx = []; for (const i of x.idx) idx.push(yield ev(i));
    return { get: () => { const k = slot(A, idx, x); return A.a[k]; }, set: v => { const k = slot(A, idx, x); if (v !== null && !isVal(elOf(A.ty)) && !isA(v, elOf(A.ty))) rerr('arrayStore', x.line, typeOf(v), elOf(A.ty)); A.a[k] = v; } };
  }
  function slot(A, idx, x) {
    nothing(A, x.x, x.line); idx.forEach((i, d) => need(i >= 0 && i < A.d[d], 'arrayRange', x.line, i, A.d[d] - 1));
    return idx.length === 2 ? idx[0] * A.d[1] + idx[1] : idx[0];
  }
  function* ev(e) { const v = yield ev0(e); return e.box ? { box: true, ty: e.box, v } : v; }
  function* ev0(e) {
    switch (e.type) {
      case 'lit': return e.v;
      case 'null': return null;
      case 'this': case 'base': return top().self;
      case 'paren': return yield ev(e.x);
      case 'interp': { let s = ''; for (let i = 0; i < e.parts.length; i++) s += i % 2 ? yield str(yield ev(e.parts[i]), e.parts[i]) : e.parts[i]; return s; }
      case 'name': { if (e.field) return e.field.static ? yield fixed(e.field) : top().self.f[e.field.key]; const c = look(e.name); if (c.v === undefined) throw new CsError('compile', 'unassigned', e.line, [e.name]); return c.v; }
      case 'newrnd': return { rnd: true };
      case 'new': { const a = []; for (const x of e.args) a.push(yield ev(x)); if (e.cls === 'string') { if (a.length === 1) return a[0] === null ? '' : String.fromCharCode(...a[0].a); need(a[1] >= 0, 'repeatRange', e.line, a[1]); need(a[1] <= LONG, 'tooBig', e.line); return String.fromCharCode(a[0]).repeat(a[1]); } return yield create(W.K[e.cls], e.ctor, a, e); }
      case 'newarr': { const d = []; for (const x of e.dims) d.push(yield ev(x)); need(d.every(n => n >= 0), 'negativeSize', e.line); need(d.reduce((a, b) => a * b, 1) <= 10 * LONG, 'tooBig', e.line); return arr(e.ty, d, new Array(d.reduce((a, b) => a * b, 1)).fill(zero(e.el))); }
      case 'arrlit': { const two = Array.isArray(e.items[0]), all = two ? e.items.flat() : e.items, a = []; for (const x of all) a.push(yield ev(x)); return arr(e.ty, e.ty.endsWith('[,]') ? [e.items.length, two ? e.items[0].length : 0] : [a.length], a); }
      case 'cast': {
        const v = yield ev(e.x); if (e.mode === 'number') return number(v, e.x.ty, e.to); if (e.mode === 'box') return { box: true, ty: e.x.ty, v }; if (e.mode === 'same') return v;
        if (e.mode === 'unbox') { nothing(v, e.x, e.line); if (typeOf(v) !== e.to) rerr('invalidCast', e.line, typeOf(v), e.to, true); return v.v; }
        if (v !== null && !isA(v, e.to)) rerr('invalidCast', e.line, typeOf(v), e.to); return v;
      }
      case 'is': { const v = yield ev(e.x); return isVal(e.x.ty) ? isA({ box: true, ty: e.x.ty, v }, e.to) : isA(v, e.to); }
      case 'as': { let v = yield ev(e.x); if (e.boxed) v = { box: true, ty: e.boxed, v }; return isA(v, e.to) ? v : null; }
      case 'unary': { if (e.op === '-' && e.x.type === 'lit' && e.x.v === 2147483648) return -2147483648; const v = yield ev(e.x); return e.op === '!' ? !v : e.op === '-' ? (e.ty === 'int' ? (-v) | 0 : -v) : v; }
      case 'incdec': { const q = yield place(e.x), v = q.get(); if (v === undefined) throw new CsError('compile', 'unassigned', e.line, [e.x.name]); const n = e.op === '++' ? v + 1 : v - 1, w = e.ty === 'double' ? n : e.ty === 'char' ? n & 65535 : n | 0; q.set(w); return e.post ? v : w; }
      case 'bin': {
        const a = yield ev(e.a);
        if (e.op === '&&') return a && (yield ev(e.b)); if (e.op === '||') return a || (yield ev(e.b));
        const b = yield ev(e.b);
        if ((e.op === '==' || e.op === '!=') && typeof a === 'string' && a === b && !(e.a.ty === 'string' && e.b.ty === 'string')) rerr('stringPointers', e.line); // C# compares pointers here, and two equal texts may or may not be one object
        switch (e.op) { case '==': return a === b; case '!=': return a !== b; case '<': return a < b; case '>': return a > b; case '<=': return a <= b; case '>=': return a >= b; }
        if (e.ty !== 'string') return arith(e.op, a, b, e.ty, e.line); const l = yield str(a, e.a); return short(l + (yield str(b, e.b)), e.line);
      }
      case 'index': {
        const x = yield ev(e.x), idx = []; for (const i of e.idx) idx.push(yield ev(i));
        if (e.x.ty === 'string') { nothing(x, e.x, e.line); need(idx[0] >= 0 && idx[0] < x.length, 'stringRange', e.line, idx[0], x.length - 1); seen(e); return x.charCodeAt(idx[0]); }
        if (x === null) nothing(x, e.x, e.line); const k = slot(x, idx, e); seen(e); return x.a[k];
      }
      case 'member': {
        if (e.constant !== undefined) return e.constant; if (e.field && e.field.static) return yield fixed(e.field);
        const x = yield ev(e.x); nothing(x, e.x, e.line); return e.field ? x.f[e.field.key] : typeof x === 'string' ? x.length : x.a.length;
      }
      case 'call': return yield callM(e);
    }
  }
  // Text of a value, as in "" + x or WriteLine(x): for an object this calls its ToString
  function* str(v, x) {
    if (v === null || typeof v !== 'object' || v.box || v.a || v.rnd) return show(v, x.ty);
    const s = yield send(v, W.K.object.methods[0], [], x, { implicit: true }); return s === null ? '' : s;
  }
  // Only Write and WriteLine print the symbols of a char[]
  const printed = (v, x) => x.ty === 'char[]' && v ? (function* () { return v.a.map(c => String.fromCharCode(c)).join(''); })() : str(v, x);
  // Step 2 of a call (run time): a virtual method goes down to the last override of the actual type.
  function* send(o, m, args, e, how) {
    let run = m; const dyn = typeOf(o), cls = W.has(dyn) && !v0(o) ? dyn : null;
    if (m.cls.kind === 'interface') { if (!cls) return compare(o, args[0], e); run = W.fulfil(cls, m) || W.fulfil(m.cls.name, m); if (run.virt || run.abs || run.ovr) run = W.impl(cls, run.slot || run); }
    else if (how.base) run = W.impl(how.base, m); else if ((m.virt || m.abs) && cls) run = W.impl(cls, m);
    if (run.native) { if (run.name === 'ToString') return show(o, dyn); const q = args[0]; return o === q || (typeof o === 'string' ? false : !!o.box && !!q && !!q.box && q.ty === o.ty && equal(q.v, o.v)); }
    const versions = cls ? [...new Set(W.chain(cls).map(c => m.cls.kind === 'interface' || how.base ? run : W.impl(c.name, m)))].filter(q => !q.abs && !q.native) : [run];
    return yield enter(run, o, args, Object.assign({ chosen: m, dyn, versions, node: e }, how));
  }
  const v0 = o => typeof o === 'string' || o.box || o.a;
  function compare(a, b, e) { // CompareTo of a string or a number behind IComparable
    if (b === null) return 1; if (typeOf(a) !== typeOf(b)) rerr('argument', e.line, typeOf(a), typeOf(b)); return typeof a === 'string' ? strCmp(a, b) : cmp(a.v, b.v, a.ty);
  }
  const strCmp = (a, b) => b === null ? 1 : Math.sign(a.localeCompare(b, 'en')), cmp = (a, b, ty) => ty === 'char' ? a - b : equal(a, b) ? 0 : a < b || Number.isNaN(a) ? -1 : 1, equal = (a, b) => a === b || Number.isNaN(a) && Number.isNaN(b); // the methods, unlike ==, find NaN equal to NaN
  function* enter(m, self, args, how) {
    need(!vm.looking && vm.frames.length < DEEP, 'stackOverflow', how.node.line, m.name);
    const sc = dict(); m.ps.forEach((q, i) => { sc[q.name] = { ty: q.ty, v: args[i] }; });
    vm.frames.push({ name: (m.cls.name ? m.cls.name + '.' : '') + m.name, scopes: [sc], self, cls: m.cls, static: m.static, at: [m.s, m.body.e] });
    yield Object.assign({ kind: 'call', line: m.line, s: m.s, e: m.he, name: m.name, m, self, args: m.ps.map((q, i) => q.name + ' = ' + lit(args[i], q.ty)) }, how);
    const r = yield seq(m.body.b); vm.frames.pop(); return r ? r.v : undefined;
  }
  // new: all fields get 0 / false / null, then from the base class down: field values, constructor body
  function* create(cls, ctor, args, e) {
    const o = { id: ++vm.ids, cls, f: {} }; W.chain(cls.name).reverse().forEach(c => c.fields.forEach(q => { if (!q.static) o.f[q.key] = zero(q.ty); }));
    yield construct(o, cls, ctor, args, e, 'new'); return o;
  }
  function* construct(o, cls, ctor, args, e, via) {
    if (cls.builtin) return; need(!vm.looking && vm.frames.length < DEEP, 'stackOverflow', e.line, cls.name); const base = W.K[cls.base], sc = dict();
    if (ctor) ctor.ps.forEach((q, i) => { sc[q.name] = { ty: q.ty, v: args[i] }; });
    vm.frames.push({ name: cls.name, scopes: [sc], self: o, cls, ctor: true, at: ctor ? [ctor.s, ctor.body.e] : [cls.s, cls.e] });
    if (ctor) yield { kind: 'call', ctor: true, via, line: ctor.line, s: ctor.s, e: ctor.he, name: cls.name, m: ctor, self: o, node: e, args: ctor.ps.map((q, i) => q.name + ' = ' + lit(args[i], q.ty)) };
    const init = ctor && ctor.init, vals = function* () { const a = []; if (init) for (const x of init.args) a.push(yield ev(x)); return a; };
    if (init && init.to === 'this') yield construct(o, cls, init.ctor, yield vals(), init, 'this');
    else { for (const f of cls.fields) if (f.init && !f.static) o.f[f.key] = yield ev(f.init); yield construct(o, base, init ? init.ctor : ctor ? ctor.up : cls.up, yield vals(), init || e, init ? 'base' : 'implicit'); }
    if (ctor) yield seq(ctor.body.b); vm.frames.pop();
  }
  function* callM(e) {
    let recv = null; if (e.recv) recv = yield ev(e.f.x); else if (e.self) recv = top().self;
    const a = []; for (const x of e.args) a.push(yield ev(x));
    if (e.recv) nothing(recv, e.f.x, e.line);
    if (e.m) return e.m.static ? yield enter(e.m, null, a, { chosen: e.m, versions: [e.m], node: e }) : yield send(recv, e.m, a, e, { base: e.base, recvTy: e.recv });
    if (e.recv) {
      const L = recv.length, nul = i => { if (a[i] === null) rerr('argumentNull', e.line, e.f.name); };
      if (e.recv === 'string') switch (e.f.name) {
        case 'Substring': { const n = a.length > 1 ? a[1] : L - a[0]; need(a[0] >= 0 && a[0] <= L && n >= 0 && a[0] + n <= L, 'substringRange', e.line, a.join(', '), L); return recv.substr(a[0], n); }
        case 'IndexOf': nul(0); need(a.length === 1 || a[1] >= 0 && a[1] <= L, 'startRange', e.line, a[1], L); return recv.indexOf(e.pt[0] === 'char' ? String.fromCharCode(a[0]) : a[0], a[1]);
        case 'LastIndexOf': nul(0); if (a.length > 1 && L) need(a[1] >= 0 && a[1] < L, 'startRange', e.line, a[1], L - 1); return recv.lastIndexOf(e.pt[0] === 'char' ? String.fromCharCode(a[0]) : a[0], a[1]);
        case 'Contains': nul(0); return recv.includes(e.pt[0] === 'char' ? String.fromCharCode(a[0]) : a[0]);
        case 'ToUpper': return recv.toUpperCase(); case 'ToLower': return recv.toLowerCase(); case 'Trim': return recv.trim(); case 'ToString': return recv;
        case 'StartsWith': nul(0); return recv.startsWith(e.pt[0] === 'char' ? String.fromCharCode(a[0]) : a[0]); case 'EndsWith': nul(0); return recv.endsWith(e.pt[0] === 'char' ? String.fromCharCode(a[0]) : a[0]);
        case 'Equals': return recv === a[0]; case 'CompareTo': return strCmp(recv, a[0]);
        case 'Split': { const q = recv.split(a.length ? String.fromCharCode(a[0]) : /\s/); return arr('string[]', [q.length], q); }
      }
      if (e.f.name === 'GetLength') { need(a[0] >= 0 && a[0] < recv.d.length, 'arrayRange', e.line, a[0], recv.d.length - 1); return recv.d[a[0]]; }
      if (e.f.name === 'NextDouble') return Math.random(); if (!a.length && e.f.name === 'Next') return Math.floor(Math.random() * 2147483647);
      if (e.f.name === 'Next') { const lo = a.length > 1 ? a[0] : 0, hi = a[a.length - 1]; need(lo <= hi, 'randomRange', e.line, lo, hi); return lo === hi ? lo : lo + Math.floor(Math.random() * (hi - lo)); }
      if (e.f.name === 'CompareTo') return cmp(recv, number(a[0], e.args[0].ty, e.recv), e.recv);
      if (e.f.name === 'Equals' && typeof recv === 'object') return recv === a[0];
      if (e.f.name === 'Equals') return e.pt[0] === 'object' ? !!a[0] && !!a[0].box && a[0].ty === e.recv && equal(a[0].v, recv) : equal(recv, number(a[0], e.args[0].ty, e.recv));
      return show(recv, e.recv);
    }
    const bad = ty => rerr('format', e.line, a[0], ty); if (/Parse$/.test(e.lib) && a[0] === null) rerr('argumentNull', e.line, e.lib);
    switch (e.lib) {
      case 'Console.WriteLine': { const s = a.length ? yield printed(a[0], e.args[0]) : ''; write(s + '\n', e.line); vm.last = a.length ? whole(a[0], e.args[0].ty, s) : ''; return; }
      case 'Console.Write': { const s = yield printed(a[0], e.args[0]); write(s, e.line); return; }
      case 'object.Equals': return a[0] === a[1] || a[0] !== null && a[1] !== null && (yield send(a[0], W.K.object.methods[1], [a[1]], e, {}));
      case 'Console.ReadLine': if (vm.used >= vm.inputs.length) rerr('noInput', e.line); return vm.inputs[vm.used++];
      case 'int.Parse': { const s = a[0].trim(); if (!/^[+-]?\d+$/.test(s)) bad('int'); const n = Number(s); need(n >= -2147483648 && n <= 2147483647, 'overflow', e.line, s); return n; }
      case 'double.Parse': { const s = a[0].trim(); if (!/^[+-]?(\d[\d,]*(\.\d*)?|\.\d+)(e[+-]?\d+)?$/i.test(s)) bad('double'); return Number(s.replace(/,/g, '')); } // 1,234.5: C# reads the comma as a separator of thousands
      case 'char.Parse': if (a[0].length !== 1) bad('char'); return a[0].charCodeAt(0);
      case 'bool.Parse': { const s = a[0].trim().toLowerCase(); if (s !== 'true' && s !== 'false') bad('bool'); return s === 'true'; }
      case 'Math.Abs': need(e.pt[0] !== 'int' || a[0] !== -2147483648, 'overflow', e.line, '2147483648'); return Math.abs(a[0]); case 'Math.Max': return Math.max(a[0], a[1]); case 'Math.Min': return Math.min(a[0], a[1]);
      case 'Math.Pow': return Math.pow(a[0], a[1]); case 'Math.Sqrt': return Math.sqrt(a[0]); case 'Math.Floor': return Math.floor(a[0]); case 'Math.Ceiling': return Math.ceil(a[0]);
      case 'Math.Round': { if (a.length === 1) return even(a[0]); need(a[1] >= 0 && a[1] <= 15, 'roundDigits', e.line, a[1]); const k = Math.pow(10, a[1]); return even(a[0] * k) / k; }
    }
  }
  const step = (kind, n, f) => Object.assign({ kind, line: n.line, s: n.s, e: n.e, node: n }, f);
  function* scoped(fn) { const f = top(); f.scopes.push(dict()); const r = yield fn(); f.scopes.pop(); return r; }
  function* seq(b) { for (const s of b) { const r = yield st(s); if (r) return r; } return null; }
  function* cond(c, loop) { const around = vm.reads, reads = new Set(); reads.depth = vm.frames.length; vm.reads = reads; const before = loop && vm.peek ? vm.peek(text(c)) : null, v = yield ev(c); vm.reads = around; yield step('cond', c, { value: v, loop, reads, before }); return v; }
  function seen(e) { if (vm.reads && vm.reads.depth === vm.frames.length) vm.reads.add(text(e).replace(/\s/g, '')); } // the cells that a condition really read, for the tracing table
  function* st(s) {
    switch (s.type) {
      case 'empty': return null;
      case 'block': return yield scoped(() => seq(s.b));
      case 'decl': for (const v of s.vars) { const w = v.init ? yield ev(v.init) : undefined; top().scopes[top().scopes.length - 1][v.name] = { ty: s.ty, v: w }; } yield step('decl', s, { names: s.vars.map(v => v.name) }); return null;
      case 'assign': {
        const q = yield place(s.x); let was;
        if (s.op === '=') { const v = yield ev(s.v); try { was = q.get(); } catch (e) { /* the same error comes from set */ } q.set(v); }
        else { const old = q.get(); if (old === undefined) throw new CsError('compile', 'unassigned', s.line, [s.x.name]); const v = yield ev(s.v); if (s.rt === 'string') { const l = yield str(old, s.x); q.set(short(l + (yield str(v, s.v)), s.line)); } else q.set(number(arith(s.op[0], old, v, s.rt, s.line), s.rt, s.x.ty)); }
        let now; try { now = q.get(); } catch (e) { now = undefined; } yield step('assign', s, { target: s.x, was, now, ty: s.x.ty }); return null;
      }
      case 'expr': { const v = yield ev(s.x); yield step('expr', s, { printed: /^Console\.Write/.test(s.x.lib || '') ? vm.wrote : '', value: v }); return null; } // without what the methods inside it printed
      case 'if': if (yield cond(s.c, null)) return yield scoped(() => st(s.a)); return s.b ? yield scoped(() => st(s.b)) : null;
      case 'while': while (yield cond(s.c, s)) { const r = yield scoped(() => st(s.b)); if (r) return r; } return null;
      case 'several': for (const q of s.b) yield st(q); return null;
      case 'for': return yield scoped(function* () {
        if (s.init) yield st(s.init);
        for (let n = 0; s.c ? yield cond(s.c, s) : true;) { if (!s.c && ++n > 100000) throw endless(vm, s.line); const r = yield scoped(() => st(s.b)); if (r) return r; if (s.inc) yield st(s.inc); }
        return null;
      });
      case 'return': { const v = s.x ? yield ev(s.x) : undefined; yield step('return', s, { value: v, ty: s.ty }); return { v }; }
    }
  }
  // The static fields of a class get their values when one of them is used for the first time, as in C# (not shown as steps).
  // Where nobody can see the difference (only written values), this happens before the program starts, so the drawing shows them.
  const written = e => ['lit', 'null', 'newrnd'].includes(e.type) || !!e.field && !!e.field.fixed || (e.type === 'paren' || e.type === 'unary' || e.type === 'cast' && e.mode === 'number') && written(e.x)
    || e.type === 'bin' && !['/', '%'].includes(e.op) && written(e.a) && written(e.b) || e.type === 'newarr' && e.dims.every(d => d.type === 'lit' && d.v <= 1000) || e.type === 'arrlit' && e.items.flat().every(written);
  function* warm(c) {
    if (!vm.cold.delete(c)) return; vm.frames.push({ name: c.name, scopes: [dict()], self: null, cls: c, static: true });
    for (const f of c.fields) if (f.static && f.init && !f.fixed) vm.statics[f.key].v = yield ev(f.init); vm.frames.pop();
  }
  function first(c) {
    const g = drive(warm(c)); let n = 0;
    try { while (!g.next().done) need(++n < 100000, 'tooLong', c.line); }
    catch (e) { if (!(e instanceof CsError) || e.kind !== 'runtime' || ['tooLong', 'stackOverflow', 'noInput', 'stringPointers', 'tooBig', 'typeInit'].includes(e.code)) throw e; throw new CsError('runtime', 'typeInit', e.line, [c.name, e.code, ...e.args]); }
  }
  function* fixed(f) { if (!f.fixed && vm.cold && vm.cold.has(f.cls)) first(f.cls); return vm.statics[f.key].v; }
  function* main() {
    const all = W.list.flatMap(c => c.fields).filter(f => f.static); all.forEach(f => { vm.statics[f.key] = { ty: f.ty, v: f.fixed ? f.k : zero(f.ty), field: f }; });
    vm.cold = new Set(W.list); W.list.filter(c => c.fields.every(f => !f.static || !f.init || written(f.init))).forEach(first);
    const m = prog.entry; vm.frames.push({ name: 'Main', scopes: [dict()], self: null, cls: m ? m.cls : prog.loose, static: true, at: m ? [m.s, m.body.e] : prog.main.length ? [prog.main[0].s, prog.main[prog.main.length - 1].e] : [0, 0] });
    if (m) { m.ps.forEach(q => { vm.frames[0].scopes[0][q.name] = { ty: q.ty, v: arr('string[]', [0], []), hide: true }; }); yield seq(m.body.b); }
    else if (prog.main.length) yield seq(prog.main);
    else throw new CsError('compile', 'noMain', 1);
  }
  vm.evalExpr = e => drive(ev(e)); vm.steps = drive(main()); return vm;
}
// Runs a generator that yields other generators ("wait for this one") and steps (for the outside). The waiting ones are kept
// in a list and not on the stack of JavaScript, so a recursive program may go as deep as in real C#.
function* drive(first) {
  const wait = [first]; let v;
  while (wait.length) {
    const r = wait[wait.length - 1].next(v); v = undefined;
    if (r.done) { wait.pop(); v = r.value; } else if (r.value && typeof r.value.next === 'function') wait.push(r.value); else yield r.value;
  }
  return v;
}

function compile(src) { const prog = parse(src); prog.warn = []; prog.world = new World(prog); return checker(prog).program(); }
// The program was stopped after too many steps: in a loop, or in calls inside calls?
const endless = (vm, line) => new CsError('runtime', vm.frames.length > 300 ? 'stackOverflow' : 'tooLong', line, ['']);
function run(src, inputs, limit) {
  let vm = null, n = 0;
  try {
    vm = start(typeof src === 'string' ? compile(src) : src, inputs);
    for (const s of vm.steps) if (++n > (limit || 100000)) throw endless(vm, s.line);
    return { out: vm.out, error: null, steps: n, used: vm.used, last: vm.last }; // last: the value of the last WriteLine; null is not an empty text there
  } catch (e) { if (!(e instanceof CsError)) { if (e instanceof RangeError) e = new CsError('runtime', 'stackOverflow', 1, ['']); else throw e; } return { out: vm ? vm.out : '', error: e, steps: n }; }
}
// Evaluates an expression in the current method; used by the tracing table and the drawing of the memory.
const WATCHED = new Map(); // parsed only; the checker writes the meaning of the names into a copy, because it changes from method to method
const copy = x => Array.isArray(x) ? x.map(copy) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, copy(v)])) : x;
function watch(vm, src) {
  if (/\+\+|--/.test(src)) return { ok: false, text: '' }; // looking must not change anything
  try {
    let q = WATCHED.get(src); if (!q) { try { q = parse('Console.Write(' + src + ');'); } catch (e) { q = { bad: true }; } if (WATCHED.size > 500) WATCHED.clear(); WATCHED.set(src, q); } if (q.bad) return { ok: false, text: '' };
    const f = vm.frames[vm.frames.length - 1], vars = dict(), vals = dict(); f.scopes.forEach(s => Object.keys(s).forEach(k => { vars[k] = s[k].ty; vals[k] = { ty: s[k].ty, v: s[k].v }; }));
    const e = copy(q.main[0].x.args[0]); const ty = checker(vm.prog).look(e, vars, f.cls, !f.self);
    const w = start(vm.prog, []); w.frames.push({ name: 'w', scopes: [vals], self: f.self, cls: f.cls, static: !f.self }); w.statics = vm.statics; w.ids = 1e6; w.looking = true; // methods of the program are not called, because they may change it
   
    const it = w.evalExpr(e); let r = it.next(), n = 0; while (!r.done) { if (++n > 2000) return { ok: false, text: '' }; r = it.next(); }
    return { ok: true, v: r.value, ty, text: lit(r.value, ty) };
  } catch (err) { if (!(err instanceof CsError) && !(err instanceof RangeError)) throw err; return { ok: false, text: '' }; }
}
// What a code defines: classes, fields, constructors and methods, each with the words before it. null if it cannot be read.
function headers(src) {
  const H = {}, put = (k, ...w) => { H[k] = w.filter(Boolean).join(' '); }, ps = m => `(${m.ps.map(q => q.ty).join(', ')})`, said = m => m.said !== 'private' && m.said;
  try {
    const p = parse(src);
    [p.loose, ...p.classes].forEach(c => {
      const at = c.name ? c.name + '.' : ''; if (c.name) put(`${c.kind} ${c.name}${c.bases.length ? ' : ' + c.bases.map(q => q.name).join(', ') : ''}`, c.open && 'public', c.static && 'static', c.abs && 'abstract');
      c.fields.forEach(f => put(at + f.name, said(f), f.fixed ? 'const' : f.static && 'static', f.ty)); c.ctors.forEach(m => put(at + m.name + ps(m), said(m)));
      c.methods.forEach(m => put(at + m.name + ps(m), said(m), m.static && 'static', m.virt && 'virtual', m.ovr && 'override', m.abs && 'abstract', m.ret));
    });
    return H;
  } catch (e) { if (!(e instanceof CsError)) throw e; return null; }
}
root.CS = { headers, endless, compile, start, run, watch, show, lit, typeOf, label, CsError };
})(typeof window !== 'undefined' ? window : module.exports);
