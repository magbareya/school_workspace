---
name: lesson-maker
description: Prepares a complete, tested high-school computer science lesson in Arabic, in the style of this repository (AGENTS.md) - a timed plan and teacher guide, slides, student worksheet and summary, C# files, and an offline interactive lab with a code simulator. Use it when the user asks to prepare, plan, build, improve or shorten a lesson (حضّر درسًا، خطّة درس، درس عن..., شرائح للدرس, مختبر تفاعلي), or asks for a lab or lesson package for a topic. Not for a single worksheet, exam or book chapter - for those follow AGENTS.md directly.
---

# Lesson maker

The result is one folder, `src/<subject>/lessons/<NN-name>/`, that a teacher can open and teach from. AGENTS.md is binding for every document. This file only adds what a *lesson* needs. Talk to the user in the language they write in. All student material is in Arabic, all code in English.

A lesson is good when students spend most of it thinking and doing, when every goal is practised and checked, and when nothing in it surprises the teacher in class. A script checks what a script can check, so spend your own effort on the plan, the examples and the wording.

## Steps

1. **Understand.** You need: subject and grade, topic, length (single 45 min = 40 net, double 90 = 80 net), what the class already knows, computers in class or not. Take what you can from the request and the repository: read the book chapter (`src/<subject>/book/`), the worksheets (`exs/`), the notes (`lessonNotes/`), the last lines of `src/<subject>/lessons/LOG.md`, and `lesson.py times <subject>` (how long each kind of activity really takes in these classes). Ask only about what is still open *and* changes the lesson, in one message with a suggested answer for each question.
2. **Plan.** Read `references/pedagogy.md` and the matching part of `references/misconceptions.md`. Choose 2-4 goals per session, the examples and the activities. Show the plan in the chat: goals, the timed table, what was moved out and why, and what you will produce. **Wait for approval before writing the files**, unless the user asked to do everything without stopping. If a list of content does not fit, say so and move content out. Never make the numbers smaller to make it fit.
3. **Create.** `python .claude/skills/lesson-maker/scripts/lesson.py new <subject> <NN-name>` copies the templates. Delete the files this lesson does not need. Fill in `lesson.json` first, because the guide's tables come from it, then `slides.html`, `worksheet.tex`, `summary.tex`, `code/`, `lab.json`, and `guide.tex` last. Read `references/documents.md` before the slides and the .tex files and `references/lab.md` before `lab.json`. `src/basics/lessons/07-strings_scan/` is a complete example.
4. **Check and build.** Run `lesson.py check <folder>` while writing and `lesson.py build <folder>` at the end. Fix every ERROR. Decide on every WARN. Do not weaken a check to make it pass.
5. **Look.** Open every image in the review folder that the build prints (all pages and slides, the live runs on the slides, lab on computer and phone). The script cannot see an ugly slide, a half-empty page, reversed Arabic and English, or a boring question. Read the feedback lines it prints for wrong answers: would they help a student?
6. **Second reader.** You know the answers, so you cannot see what is unclear. When everything else is finished, run `lesson.py reader <folder>` and give the file to **one** new agent with the prompt in `references/reviewer.md`. Do not tell it what you expect. Compare its answers with yours: every difference is a mistake in the lesson or a sentence that can be understood in two ways. Fix what is real and build again. Once is enough. If no agent is available, read the file yourself, first as a weak student and then as a strong one, and say so.
7. **Deliver.** Say where the files are, what to send (`student.zip` before the lesson: worksheet, lab and files of `code/`, never the guide or solutions; `summary.pdf` **after** the lesson, because it explains the mistakes that the class has to find), what to prepare, where the lesson can be cut, and anything you could not check. For teaching: open `out/<subject>/lessons/<name>/slides.html` in Chrome or Edge (never the source with the same name in `src/`, which shows every note and answer), `F` for full screen, `N` for the teacher's window, `?` for the other keys. Students get `slides.pdf` if the teacher wants, never `slides.html`, because it contains the answers and notes. Keep it short. Do not commit unless asked.
8. **After the lesson.** When the user says how it went, add a line to `src/<subject>/lessons/LOG.md`. The button "إنهاء الدرس" in the teacher's window writes this line with planned and real minutes, and the teacher pastes it (**never names of students**). Then correct the lesson if needed, and use this in the next plan.

## Rules that are easy to miss

- Examples in slides, summary and lab must not be questions (or solutions) of `exs/` or the book. The script warns about the same code and the same method names. It cannot see the same *idea* in other words, so search for that yourself.
- Use only what the class has learned and AGENTS.md allows (section 9.1). No `break`, `continue`, `switch`, `?:`, `ref`, `out`.
- Mark each program with a `%RUN` line in a `.tex` file, or `<pre run>` in `slides.html`, so that it runs in real C# and its output is compared with what you wrote. Never write an output from memory.
- Time does not change when you rename things: if the user asks for a shorter lesson, take an activity out and say which one.
- A changed goal or activity must change everywhere: plan, slides, worksheet, lab, exit ticket.
- The simulator knows the C# of the basics **and** the OOP course (`references/lab.md` lists what it rejects), but no Python and no generics. For such lessons delete `lab.json`, make its parts in `lesson.json` `solo` or `pair` work with the worksheet and files in `code/`, take the lab out of the slides, the homework and the guide, and say so to the user.
- Each fact has one place: minutes in `lesson.json`, answers and notes in `slides.html`, classes in `code/`. The rest is generated.

## Commands

| Command | What it does |
| :-- | :-- |
| `lesson.py new <subject> <NN-name>` | new folder from the templates |
| `lesson.py check <folder>` | plan arithmetic, goal coverage, AGENTS.md wording, reused or untaught code, all programs in real C# and in the simulator, slides and lab in Chrome; writes `slides.html`, `slides.pdf` and `lab.html` (about 25 s) |
| `lesson.py build <folder>` | the same, then the other PDFs through `make`, `student.zip` and review images in `out/` |
| `lesson.py reader <folder>` | the lesson as a student gets it, without answers, for the second reader |
| `lesson.py times <subject>` | planned and real minutes for each kind of activity, from `LOG.md` |
| `lesson.py lint <file.tex> ...` | only the wording and code rules, for any worksheet of the repository |

After changing anything in `engine/` or `scripts/`, run `python tests/all.py` in this folder (about a minute). It compares the simulator with .NET and breaks the example lesson on purpose in many ways.

Needed on the computer: .NET SDK, Node.js, `pip install playwright pymupdf pillow` and Chrome or Edge. If one is missing, the script says which check was not done. Tell the user, too.

The idea and the order of work come from the Hebrew skill `mifal-shiurim` by guyelram (MIT, see `LICENSE-original.txt`). The tools, the lab and the texts here are new.
