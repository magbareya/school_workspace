// The memory view evaluates `count` after every step: the same name may be a field in one method and a local in another.
const { CS } = require('../engine/csharp.js');
const src = `class Counter { private int count; public Counter(int count) { this.count = count * 2; } public void Up() { count++; } public int Get() { return this.count; } }
Counter a = new Counter(1); a.Up(); int count = 7; Counter b = new Counter(9); Console.WriteLine(count + b.Get());`;
const vm = CS.start(CS.compile(src), []), seen = [];
for (const s of vm.steps) { const r = CS.watch(vm, 'count'), t = vm.frames[vm.frames.length - 1].name + ':' + (r.ok ? r.text : '?'); if (seen[seen.length - 1] !== t) seen.push(t); }
const want = 'Counter:1 Counter.Up:2 Counter.Up:3 Main:7 Counter:9 Main:7 Counter.Get:18 Main:7', got = seen.filter(q => !q.endsWith('?')).join(' ');
let same = got === want && vm.out.trim() === '25';
// Looking never runs a method of the program.
const vm2 = CS.start(CS.compile('class P { static int n = 0; static int Next() { n++; return 0; } static void Main() { int[] a = new int[1]; Console.WriteLine(a[Next()]); Console.WriteLine(n); } }'), []);
for (const s of vm2.steps) if (vm2.frames.length && CS.watch(vm2, 'a[Next()]').ok) same = false;
if (vm2.out.trim().replace(/\s+/g, ' ') !== '0 1') same = false;
// The last row of a tracing table: a cell that the condition read is shown, a cell that it did not read is empty.
const fs = require('fs'), view = fs.readFileSync(__dirname + '/../engine/view.js', 'utf8'), { Trace } = new Function('CS', 'MSG', view + '; return { Trace };')(CS, {});
const lastRow = (code, w) => { const m = CS.start(CS.compile(code), []), t = new Trace(code, [w], null, m.prog); for (const s of m.steps) t.see(m, s); return t.rows[t.rows.length - 1].v[w]; };
for (const [code, w, want] of [['int[] a = {2, 0}; int i = 0; while (a[i] != 0) { i++; }', 'a[i]', '0'], ['int[] a = {2, 5}; int i = 0; while (i < a.Length && a[i] != 0) { i++; }', 'a[i]', ''],
  ['int[] a = {2, 0, 7}; int i = 0; while ((i < a.Length && a[i] != 0)) { i++; }', 'a[i]', '0'], ['int[] b = {1, 0}; int[] a = {2, 0}; int i = 0; while (a[b[i]] == 0) { i++; }', 'a[b[i]]', '2'],
  ['int[] a = {2, 5, 7}; for (int i = 0; i < a.Length - 1; i++) { }', 'a[i]', ''], ['int[] a = {2, 0, 7}; int i = 0; while (i < a.Length && a[i] != 0) { i++; }', 'a[i]', '0']]) if (lastRow(code, w) !== want) { same = false; console.log('last row of ' + code + ': ' + lastRow(code, w)); }
// What a method prints is in the row of the method, and not again in the row of the call; only loops that can run make a table of rounds.
const table = code => { const m = CS.start(CS.compile(code), []), t = new Trace(code, ['x'], null, m.prog); for (const s of m.steps) t.see(m, s); return t; };
const inner = table('static int F() { Console.WriteLine(5); return 2; } Console.WriteLine(F());').rows.map(r => r.out.trim()).filter(Boolean).join(' '); if (inner !== '5 2') { same = false; console.log('output of a method inside a print: ' + inner); }
for (const [code, loop] of [['int x = 1; // for (int i = 0; i < 3; i++)\nx++;', false], ['string x = "while (true)"; Console.WriteLine(x);', false], ['static void F() { while (true) { } } int x = 1;', false], ['static void F() { for (int i = 0; i < 2; i++) { } } int x = 1; F();', true], ['int x = 3; if (x > 1) { while (x > 0) { x--; } }', true]])
  if (table(code).hasLoop !== loop || !table(code).rows.length) { same = false; console.log('loop or not: ' + code); }
if (!table('static int F(int n) { int c = 0; while (c < n) { c++; } return c; } int x = F(2); Console.WriteLine(x);').hasLoop) { same = false; console.log('a loop in a method that gives a first value'); }
if (!CS.run('class Link { private Link next; public Link(int n) { if (n > 0) { this.next = new Link(n - 1); } } } class P { static void Main() { Link a = new Link(3); Console.WriteLine(1); } }', []).error) { const code = 'class Link { private Link next; public Link(int n) { for (int i = 0; i < 1; i++) { } if (n > 0) { this.next = new Link(n - 1); } } } class P { static void Main() { Link a = new Link(3); Console.WriteLine(1); } }'; if (new Trace(code, [], null, CS.compile(code)).hasLoop) { same = false; console.log('a loop in a constructor is not in Main'); } }
{ const code = 'int i = 0; while (i++ < 3) { Console.WriteLine(i); }', m = CS.start(CS.compile(code), []), t = new Trace(code, ['i'], null, m.prog); for (const s of m.steps) t.see(m, s); const got = t.rows.map(r => r.v.i + ' ' + r.cond).join(', '); if (got !== '0 true, 1 true, 2 true, 3 false') { same = false; console.log('a condition that changes its variable: ' + got); } }
// The value of a return step is the one that the caller gets; an array inside itself can be shown.
const vm3 = CS.start(CS.compile("class P { static int Code(char c) { return c; } static void Main() { Console.WriteLine(Code('A')); object[] a = new object[1]; a[0] = a; a[0] = null; } }"), []);
for (const s of vm3.steps) { if (s.kind === 'return' && s.ty !== 'int') same = false; CS.watch(vm3, 'a'); }
console.log(same ? 'the watched values are right' : 'wrong values: ' + seen.join(', ') + ' ' + vm.out); process.exit(same ? 0 : 1);
