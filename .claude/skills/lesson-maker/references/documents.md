# The files of a lesson

All paths in the templates fit `src/<subject>/lessons/<name>/`. Boxes, columns and helpers: AGENTS.md sections 2.4, 4, 5.7 and 9.6. Do not define colours or boxes in a lesson.

## lesson.json - the plan
- `net`: 40 or 80. `stage`: how far the class is, `ch01`-`ch12` (basics book) or `oop1`-`oop5` (the topics of `src/oop`), including what this lesson teaches; Python lessons have none. The script warns when a program uses something that comes later. `goals[]`: `text`, `check` (where it is checked).
- `sessions[].segments[]`: `min`, `kind` (`open recall explain demo check solo pair lab exit`), `title`, `students` (what **students** do), `slides` (`"4"`, `"4-6"`; every part needs slides of its own, and no slide belongs to two parts, because the slides measure the time), `goals` (numbers), `optional`.
- `stop`, `extra` for each session, `late` for a double lesson (what to shorten when the class is behind after the stopping point; the teacher's window shows it), `moved` (what was left out and when it comes).
- `code[]`: `file`, `input`, `output`, or `fails` (`compile` or the exception, for bug hunts), `student` (goes into `student.zip`), `engine: false` for C# that the simulator does not know. `.cs` and `.py` files are both run.
- `allow[]`: names of methods or concepts for which you checked a warning about reused or untaught material, and decided that it is fine.
- In all texts: `` `code` ``, `**bold**`, `$5$`. `عملية` and `مؤشر` are written without a shadda, as in AGENTS.md: one spelling everywhere, so that a search finds every place. The script reports the other spelling on purpose.
`lesson.py` writes the tables of `guide.tex` between `%<plan>` and `%</plan>`. Never edit them there.

## `%RUN` - programs in .tex files
Write the line directly before the `minted` block:
`%RUN in="4|7" out="11" before="int x = 3;" call="Foo(\"ab\")|Foo(\"\")" fails="IndexOutOfRangeException"`
Everything is optional. `|` separates lines, and `\|` is a real `|` (`call="IsEven(3) \|\| IsEven(4)"`). `before` is put in front of the block, `use="code/Animals.cs"` puts the classes of that file in front of it, every `call` is printed after it. `%RUN` alone checks that the program compiles and does not stop. Mark every block that is a program; a block without `%RUN` is still compared with the questions of the repository, but its output is not checked. In a `python` block, `call` is printed with `print`. C# prints `True` and `False` with a capital letter.

## slides.html
One `<section>` for each slide, starting with slide 2; `scripts/deck.py` makes the title slide, inlines everything and writes one offline `slides.html` and `slides.pdf`. Never write CSS, colours, scripts or minutes in a lesson: the look is in `engine/deck.html`, and minutes and timers come from `lesson.json`.

| Write | You get |
| :-- | :-- |
| `<h2>` (exactly one) | the title, one line |
| `` `code` ``, `$5$`, `**bold**` | as in `lesson.json`; `$` knows `\text{}`, `\leq`, `\rightarrow` and similar |
| `<pre run out="3">` | a program: the attributes are those of `%RUN` (`in out before use call fails`), `\"` for a quote inside a value. Write C# as it is, also `<` |
| `<pre run lang="python" out="3">` | a Python program. Without `lang` the block is read as C#. `live` does not work with Python, so replace the `live` block of the template |
| `<pre ... focus="3\|5-8">` | on each click these lines are marked, the others fade |
| `<pre ... live watch="i\|s[i]\|count">` | a button that runs the program step by step on the slide: variables, string cells, tracing table; the class is asked before each condition. `before` and `call` are shown too, so at most about 16 lines together. With classes the slide shows the memory instead: variables, objects and arrows; put the classes into `code/` and write `use="code/Animals.cs"`, then only the short main part stands on the slide |
| `<pre ... live memory="objects">` | the same drawing for a program without classes, to show two variables that point to one array |
| `class="step"`, `data-step="2"` | appears on a click; give the same number to things that appear together, or to a card that belongs to a `focus` step |
| `<div class="card answer">` | appears last on the screen and is **not** in the PDF |
| `<ol class="vote" right="B">` | answers `A`-`F`, the right one is marked when the `.answer` of the slide appears. Class `vote list` for long answers |
| `<cells var="s">WORD</cells>` | a string with its indexes |
| `<div class="cols">`, `cols wide`, `stack` | two columns; text beside a program (text first); things below each other in a column |
| `card` + `gold teal plum red`, `big`, `huge`, `center`, `<th class="g">`, `<td class="o">` | boxes, sizes, Given and Result columns |
| `<aside class="notes">` | the teacher's window (key `N`) **and** the slide's part of `guide.tex`: what a wrong answer means, what to look for. The letter of the vote and the text of `.answer` are added by themselves. Allowed: `p br b ul ol li table` |

- What a question needs must stand in the listing: `before`, `call` and `use` are not printed on the slide or in `slides.pdf`, only shown while `live` runs.
- One idea on a slide, at most 12 lines of code with one question below it. Use a step only when seeing things one by one helps to think. Do not animate for decoration.
- Ask first, then reveal. A question never stands beside its visible answer: use `.answer`, `focus`, `live` or the notes.
- An activity slide holds everything students need: the task, the roles, what is shown at the end.
- Show how a loop works with `live`, not with a finished table. One to three live programs in a lesson are enough.
- Every slide after the title belongs to a segment of the plan. The script checks it, and that nothing is too tall or too wide.

## worksheet.tex
Like every worksheet (AGENTS.md 5.1, 6, 8), built in two versions: `worksheet.pdf` for students and `worksheet_sols.pdf`. There is no `_printable` version of a lesson (the exception in AGENTS.md 2.2). First section for class, usable without a computer. Second section for home. Say in one place what the homework is, for every route and for students without a computer. Every question ends with `\filbreak`. If an item has code **and** a `longtable`, put `\tablekeep{n}` before the `\item` (n = lines of both), otherwise the table is torn away and leaves an empty page.

## summary.tex
Two pages, so that it is printed on one sheet: goals to tick, for each topic *idea - short code - warning*, table of common mistakes, three questions with upside-down answers.

## guide.tex - only for the teacher
Printed companion of the slides. Page one: what to prepare, goals. Page two: the timed table. Then the notes of the slides: `lesson.py` copies them from `slides.html` between `%<notes>` and `%</notes>`, so write them only there. The table of the three routes comes from `lab.json` and stands between `%<routes>` and `%</routes>`. By hand you write what to do with the exit tickets, the smallest set of exercises that covers every goal, and what students without a computer do in **each** round of the lab. Write only what helps while teaching.

## Pages
Aim for no page under 40 % full, except before a new section. First try the order of the parts and `\tablekeep`, then shorter text. Never smaller fonts.
