# lab.json - the interactive lab

One file, `lab.html`, works offline by double click, on a phone too, and sends nothing anywhere. It has a simulator (step by step, guessing mode, automatic tracing table, students can change the code) and exercises that **run** the student's code, so every correct solution is accepted. Feedback on a wrong answer shows the failing call.

Solutions and `bad` answers are used for testing and are **not** in the student's file. Distractors are there among the mixed pieces, without a sign that they are wrong. The expected results of `tests`, the correct option of a `choice` and the typical wrong outputs are in it, and the page finds the outputs and tracing tables by running the code. Whoever opens the developer tools of the browser can find all of these, so the lab is for practice and not for grades.

Texts allow `` `code` ``, `$5$` (numbers and simple maths, no LaTeX commands) and `**bold**`; code is a list of lines.

## Top level
`id` (unique, keeps the progress), `title`, `subtitle`, `footer`, `goals[]` (to the student: "تقرأ..."), `demos[]`, `exercises[]`, `routes` (`guided`, `regular`, `challenge`: `text`, `exercises[]` in order, `second[]` when the lesson has two rounds in the lab, `more[]` for students who finish early), `trouble[]` (`see`, `why`, `do`).

The routes stand only here; the lab and the table in `guide.tex` are made from them. Every route needs an exercise for each goal that is practised in class, without counting `more`, and each round exactly the goals of its `lab` part in `lesson.json`. Add up the minutes of each round with `pedagogy.md`: about two exercises fit into ten minutes, the others belong to `more`. `trouble` is open from the start, so it asks and explains, but never shows the corrected line of an exercise. The script compares it, the texts and the hints with the solutions.

## demos
`title`, `text`, `code`, `input[]`, `watch[]` (columns of the tracing table: variables or simple expressions such as `s[i]`, without calls of the program's own methods; the string methods and `Math` are allowed; a program with classes has a table only when `watch` is given), `loop` (line of the loop that makes the rows; default: the first loop), `fails` (exception, for a demo that must stop), `use`, `memory` (see Classes). Two to four demos, one with a typical mistake.

## exercises
All: `id`, `type`, `title`, `goal`, `where` (`class`/`home`), `level` (`guided`/`regular`/`challenge`), `text`, exactly three `hints`. Optional: `use`.

| type | fields |
| :-- | :-- |
| `predict` | `code`, `input`, `output`, `wrong[]` (`answer`, `say`): feedback for typical wrong outputs. If nothing is printed, the student writes `-` |
| `trace` | `code`, `input`, `output`, `watch`, `given` (rows already filled in) |
| `fill` | `code` with `__1__` (every gap its own number), `sizes`, `tests`, `solution` {"1": ...}, `bad[]` |
| `parsons` | `lines` in the right order, `distractors[]`, `tests`. A list inside `lines` is one piece of several lines: keep a brace with its statement, and give at most about ten pieces, because each click moves a piece by one place |
| `debug` | `code` with one wrong line, `tests` (the first one shows the mistake), `fails` if the given code does not compile (`compile`) or stops (the name of the exception) and not only gives a wrong result, `solution` {line, text}, `bad[]` |
| `choice` | `options[]` (`text`, `correct`, `say` for **every** option), optional `code` |
| `verdict` | `code`, `lines[]` (`text`, `answer`: `ok`, `compile` or the name of the exception, `output` of this line, `say`: a hint for a wrong decision). Each line is judged alone after `code` |
| `write` | `starter`, `tests`, `solution`, `bad[]`, `require[]`/`forbid[]` (words of code) |

`tests[]`: `call` (an expression whose value is compared) or `input[]`, always `output`; `before`/`after` add code; `hidden: true` does not show the expected value. Test the usual case, the empty or smallest case, and the first and last place, and ask of every test which wrong solution it stops (a count of the first symbol needs a text in which the last one appears a different number of times). The value of a `call` must be exact, also spaces at its end. Every definition in `starter` (class, field, constructor, method) must stay as it is; what the students should change themselves belongs in `text`, not there. Give every method on texts one test with letters, a space, digits and signs together: it finds a loop that stops too early. The same for arrays with zero and negative numbers.

`bad` holds typical wrong solutions. The script submits them in Chrome and prints the feedback. Read it.

## Hints
1: a question that points to the right place. 2: the rule or the step. 3: nearly the solution, in words. Never the solution itself.

## A good set for a double lesson
8-10 exercises, about 6 for class: predict, choice, trace, fill, parsons, debug, then write. Each goal at least once.

## Classes
Write the classes once in `code/Animals.cs` and give `"use": "code/Animals.cs"` to every demo and exercise that needs them. In an exercise they are shown above the code (closed after the first time) and are added to every test. When the student writes a class, the test creates and prints objects in `after`. A demo with `"memory": "objects"` draws the memory also for a program without classes.

## What the simulator knows
- Recursion works to the depth of real C#. A program stops after 100,000 steps (5,000 in the step-by-step view).
- **Basics:** `int double bool char string`, 1D and 2D arrays, `if while for`, static methods with recursion, `const`, `$""`, `Console`, `Math`, `Random`, `Parse`, the string methods of the course.
- **Classes:** fields, `static`, constructors with `this(...)` and `base(...)`, `private protected public`, overloading, inheritance, `virtual override abstract new base`, `is as` and casts, `object`, `ToString`, `Equals`, interfaces and `IComparable`, arrays of objects, `null`.
- **What students see:** variables, objects and arrows; before a call with several versions the guessing mode asks which one runs; the explanation goes in two steps, compile time (static type) and run time (actual type). It warns about a missing `override` and about `name = name;`.
- **It rejects**, with an Arabic explanation: `break`, `continue`, `switch`, `do`, `foreach`, `?:`, `ref`, `out`, `var`, properties, an assignment inside an expression (`a = b = 0`), generics such as `Node<T>` and `List<T>`, `is T x`, `sealed`. No Python.
- It follows the rules of real C#, and `lesson.py` compares every program of the lesson with .NET.
