// The memory view evaluates `count` after every step: the same name may be a field in one method and a local in another.
const { CS } = require('../engine/csharp.js');
const src = `class Counter { private int count; public Counter(int count) { this.count = count * 2; } public void Up() { count++; } public int Get() { return this.count; } }
Counter a = new Counter(1); a.Up(); int count = 7; Counter b = new Counter(9); Console.WriteLine(count + b.Get());`;
const vm = CS.start(CS.compile(src), []), seen = [];
for (const s of vm.steps) { const r = CS.watch(vm, 'count'), t = vm.frames[vm.frames.length - 1].name + ':' + (r.ok ? r.text : '?'); if (seen[seen.length - 1] !== t) seen.push(t); }
const want = ['Counter:1', 'Counter.Up:3', 'Main:7', 'Counter:9', 'Counter.Get:18', 'Main:7'], got = seen.filter(q => !q.endsWith('?') && q !== 'Counter.Up:2');
let same = want.every(w => got.includes(w)) && !got.includes('Main:3') && !got.includes('Counter:0') && vm.out.trim() === '25';
// Looking never runs a method of the program.
const vm2 = CS.start(CS.compile('class P { static int n = 0; static int Next() { n++; return 0; } static void Main() { int[] a = new int[1]; Console.WriteLine(a[Next()]); Console.WriteLine(n); } }'), []);
for (const s of vm2.steps) if (vm2.frames.length && CS.watch(vm2, 'a[Next()]').ok) same = false;
if (vm2.out.trim().replace(/\s+/g, ' ') !== '0 1') same = false;
console.log(same ? 'the watched values are right' : 'wrong values: ' + seen.join(', ') + ' ' + vm.out); process.exit(same ? 0 : 1);
