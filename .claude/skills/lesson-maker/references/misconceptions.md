# What students get wrong

Use these for wrong options, bug hunts, `bad` answers in the lab and the guide's "what to look for between the desks". Add to the list what `LOG.md` teaches you.

## C# basics
| Topic | Mistake | A question that shows it |
| :-- | :-- | :-- |
| Assignment | `=` is read as an equation; the old value is thought to remain | `a = b; b = a;` do they swap? |
| Input | `Console.ReadLine()` used as a number | What is `"2" + "3"`? |
| Division | `7 / 2` is thought to be 3.5; `(double)(7 / 2)` is thought to repair it | value of three similar expressions |
| Modulo | `3 % 10` is thought to be 0 | digits of a one-digit number |
| `if` | two separate `if`s instead of `else if`; `10 < x < 20`; `x == 1 \|\| 2` | an input that prints twice |
| `for` | off by one; the last check of the condition is forgotten; the value of `i` after the loop | how often is the condition checked? |
| `while` | the variable of the condition is not changed; the sentinel is counted | input that is only the sentinel |
| Accumulator | set to 0 inside the loop; product starts at 0; maximum starts at 0 | negative inputs only |
| Flag | `else found = false` erases an earlier success | the wanted value in the middle |
| Methods | printing instead of returning; the returned value is not used; parameters are thought to change the caller's variable; `return` inside the loop too early | `Foo(x); Console.WriteLine(x);` |
| `char` / `string` | `'5'` and `5`; `'a'` and `"a"`; index and symbol; `Length` as an index; changing `s[i]` | `s[i] == 'A'` or `i == 'A'` |
| Arrays | index and value; `arr.Length` as an index; `b = a` thought to copy | change `b[0]`, print `a[0]` |
| Counting array | value used as index without checking range | value equal to the size |
| 2D arrays | rows and columns exchanged; `GetLength(0)` and `GetLength(1)`; diagonals | matrix that is not square |

## OOP
The lab exercise `verdict` (valid, compile error or runtime error?) and the guessing mode of the simulator (which version runs?) are made for these.

| Topic | Mistake | A question that shows it |
| :-- | :-- | :-- |
| Objects | `p2 = p1` thought to make a new object | change `p2`, print `p1` |
| Constructors | `name = name;` without `this.`; default constructor expected although another one exists | what does `GetName()` return? |
| Encapsulation | returning the inner array, storing the array that was given | change the array outside |
| `null` | calling a method on an empty place of an array | array with fewer objects than places |
| Inheritance | base constructor forgotten; `private` fields used in the derived class | which line does not compile? |
| Polymorphism | the static type is thought to choose the overridden method; or the actual type is thought to allow any call | table: compiles? which method runs? |
| Casting | downcast without `is`; `as` without a check for `null` | an object of a sibling class |
| Abstract / interface | `new` on an abstract class; array of the interface type thought to be forbidden | valid or not valid? |

## Python
`input()` returns text; `/` and `//`; indentation that puts `return` or `print` inside the loop; `range(n)` ends before `n`; changing a list while scanning it; `s[-1]`; a slice does not include its end; `print` instead of `return` gives `None`.
