# Authoring & Teaching Style Guide (AGENTS.md)

This document defines the authoring conventions, pedagogical style, LaTeX architecture, build system, and coding standards used across all course materials in this repository.

**Any AI assistant or contributor generating or editing worksheets, booklets, homeworks, lesson notes, summaries, Bagrut solutions, exams, or textbooks in this workspace MUST follow the rules in this document.** When a rule here conflicts with an older file in the repository, this document wins.

---

## 0. Quick Checklist (Read First)

Before finishing any task, verify that every item below holds. Each item links to its detailed section.

1. **Compile with `make`, never with `xelatex` directly**, and confirm the PDF builds without errors ([Section 2.2](#22-build--mandatory-compilation-check)).
2. **Terminology:** use the mandatory Arabic terms (`عملية` not `دالة`, `نمط` not `نوع`, `حد` not `عنصر`, `مؤشر`, `مسح`, `تعريف`, ...) and keep code identifiers in `\textenglish{...}` ([Section 3](#3-strict-pedagogical-terminology-arabic--cs-concepts)).
3. **Math mode `$...$` for numbers, single-letter variables, operators & LTR arrows; never `\textenglish` inside `$...$`:** wrap inline numbers (`$0$`, `$10$`, `$-5$`), single-letter variables/labels (`$x$`, `$a$`, `$A$`), and operators in `$...$`, **never** in `\textenglish{...}`. Inside `$...$`, use `\text{...}` for multi-letter identifiers, and never mix `\textenglish{...}` next to `$\rightarrow ...$` (write `$\text{Math.Abs}(-9) \rightarrow 9$` instead) ([Section 3.1](#31-language-policy-technical-concepts-vs-code-identifiers)).
4. **No Arabic in code (strictly forbidden without any exception)** — never write any Arabic text anywhere inside code (`minted` blocks, `.cs` files, `.py` files, etc.), neither in print/console commands (`Console.WriteLine`, `print`) nor in comments ([Sections 2.1](#21-engine-fonts--document-skeleton) and [7](#7-solution--code-standards)).
5. **Pedagogical & code boxes never split across pages** — keep every callout box and `boxCode` concise so it fits intact on one page; split long solutions into logical boxes (in books, only `boxSolution` and rare >32-line `boxCodeLong` are breakable) ([Section 4.1](#41-critical-rule-tcolorbox-environments-do-not-split-across-pages)).
6. **Pagination:** use `\filbreak` after every `\item` (outside any `\fi`) and liberally between pedagogical units; put `\clearpage` before `\section*` in worksheets (and major exercise sections in books) ([Sections 8](#8-pagination--spacing-rules) and [9.7](#97-unit-keeping-pagination-filbreak--mandatory-page-layout-inspection)).
7. **Tables:** use `longtable` (with `\endhead` and `\tablekeep{n}` in books) for multi-row or code-cell tables, size columns proportionally to content length, put class descriptions in the standard two-column `longtable`, and visually distinguish Given/Input columns from Computed/Output columns in books ([Sections 5.7](#57-standard-latex-table-patterns) and [9.6](#96-book-tables-proportional-widths-given-vs-output-visual-system--tablekeep)).
8. **Solutions** go in `\ifwithsols \begin{boxSolution} ... \end{boxSolution} \fi`, or — for OOP booklets — in standalone `.cs` files ([Sections 5.2](#52-progressive-multi-stage-oop-booklets--standalone-c-solutions) and [7](#7-solution--code-standards)).
9. **Every C# `if`/`else`/`for`/`while` has braces**, and fields are accessed with `this.` ([Section 7](#7-solution--code-standards)).
10. **Never put worksheet/exercise solutions as examples in lesson notes or summaries** — all examples in summaries/lesson notes must be different from the questions in the practice worksheets ([Section 5.4](#54-lesson-notes--student-summaries-lessonnotes)).
11. **Textbooks (`src/<subject>/book/`):** follow the unified 5-station chapter structure, gamified `gameHook` openers, `[— ...]` callout titles, `ideaCard[...]` templates, `\label`/`\ref` cross-references (with `\isbookmaster` guards for cross-file refs), non-commercial copyright notices, and 3-appendix layout ([Section 9](#9-textbook-authoring--unified-book-style-srcsubjectbook--book_preambletex)).
12. **Git cleanup:** once a PR/branch is merged, delete the branch remotely and locally, and delete its worktree if there is one ([Section 10](#10-git-workflow--cleanup-after-a-merge)).

---

## 1. Overview, Context & Repository Layout

- **Course:** High School Computer Science (Grades 10–12, Israeli Bagrut matriculation curriculum — 899371 / 899222 / 899205).
- **Core Subjects & Languages:**
  - **C# Fundamentals (`src/basics/`, `history_src/2025_26/basics/`):** Variables, I/O, math/division/modulo, conditionals (`if`/`else`), loops (`while`, `for`, nested loops), helper methods, strings, 1D/2D arrays, and introduction to classes.
  - **C# Object-Oriented Programming (`src/oop/`):** Encapsulation (`Get`/`Set`), constructors (default, parameterized, copy), composition & defensive copying, arrays of objects, inheritance (`: base(...)`, `protected`), polymorphism (upcasting, `virtual`/`override`, downcasting with `is`/`as`, `Object.Equals`), abstract classes (`abstract`), and interfaces (`IComparable`).
  - **Python (`src/python/pythonA/`):** Variables, I/O, conditionals, `for`/`while` loops, strings (indexing & slicing), and lists.
  - **Computational Models & Automata (`history_src/2025_26/computational_models/`):** Formal languages, regular operations, DFA, NFA, product automaton, closure properties, PDA, and Turing Machines.
- **Language of Instruction:** Formal, clear Arabic for explanations and requirements, combined seamlessly with English (`\textenglish{...}`) for code tokens, keywords, identifiers, and console I/O.
- **School & Instructor Identity:** The page headers are already set by the preamble — do NOT redefine them in individual files:
  - Header Right: `\fancyhead[R]{الأستاذ محمود اغبارية}`
  - Header Left: `\fancyhead[L]{مدرسة التسامح الشاملة}`
  - **Per-file override — ONLY when the instructor explicitly asks for it:** the preamble provides `\setheaderleft{...}`, `\setheaderright{...}`, and `\setfootercenter{...}` (put them after the `\input{...tex_preamble.tex}` line). Never change the headers/footer on your own initiative; without an explicit request every document keeps the default identity above.
- **Standard Document Closing** (end every student-facing document with it):

  ```latex
  \vspace{1cm}
  \begin{flushleft}
  أرجو لكم وقتًا ممتعًا.

  الأستاذ محمود اغبارية.
  \end{flushleft}
  ```

### 1.1. Repository Directory Structure
- [`src/`](file:///c:/dev/workspace/school_workspace/src): Current active teaching materials (`basics/`, `oop/`, `python/pythonA/`). Inside each subject: `book/` (full modular LaTeX textbooks, e.g. [`src/basics/book/`](file:///c:/dev/workspace/school_workspace/src/basics/book)), `exs/` (worksheets, booklets, homework), `lessonNotes/` (lesson notes and summaries), `exams/`, `topicPlans/` (teacher-facing guides), and `lessons/<NN-name>/` (complete lessons: timed plan, teacher guide, HTML slides with a PDF copy, worksheet, summary, C# files and an interactive lab). Lessons are made and checked with the [`lesson-maker`](file:///c:/dev/workspace/school_workspace/.claude/skills/lesson-maker/SKILL.md) skill; its `lesson.py lint <file.tex>` checks the wording rules of Section 3 in any document.
- [`history_src/2025_26/`](file:///c:/dev/workspace/school_workspace/history_src/2025_26): Full archive of previous year materials (`basics/`, `computational_models/`). *Authoring conventions evolved over that year; when an archive file contradicts this document, follow this document.*
- [`bagrut_questions/`](file:///c:/dev/workspace/school_workspace/bagrut_questions): Cropped Bagrut exam question images (`.png`/`.pdf`) and their modular `.tex` solution fragments.
- [`scripts/`](file:///c:/dev/workspace/school_workspace/scripts): Shared LaTeX preambles ([`common_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/common_preamble.tex) for shared packages, fonts, `polyglossia`, `minted`, callout boxes, `boxCode`, `pycell`, `C` column type, `dotted` date style, and header/footer state macros; imported by [`tex_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/tex_preamble.tex) for worksheets, homework, exams and lesson notes, [`book_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/book_preamble.tex) for the two-sided right-bound book, and [`beamer_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/beamer_preamble.tex) for slides) and Python automation utilities (`scripts/bagrut_questions/`).
- `out/`: Compiled PDFs mirroring the `src/` directory structure (generated by the [`Makefile`](file:///c:/dev/workspace/school_workspace/Makefile)). Never edit files in `out/` by hand.

---

## 2. LaTeX Technical Architecture & Build System

### 2.1. Engine, Fonts & Document Skeleton
- **Engine:** `XeLaTeX` with `-shell-escape` (required for `minted` v3) and `polyglossia`.
  - Main language: Arabic (`\setmainlanguage[numerals=western]{arabic}`); second language: English (`\setotherlanguage{english}`).
  - Fonts: `Calibri` (Arabic), `Courier New` (monospace/code), `Segoe UI Emoji` (`\emoji` for box icons).
- **CRITICAL Rule — Arabic in Code is Strictly Forbidden (Without Any Exception):** It is **totally forbidden** to write any Arabic text anywhere inside code (`\begin{minted}{csharp}`, `\begin{minted}{python}`, standalone `.cs` / `.py` files, etc.) — **neither in print/output commands (`Console.WriteLine`, `Console.Write`, `print`, `input`) nor in comments (`//`, `/* ... */`, `#`) nor in string literals**. Apart from the Latin monospace font lacking Arabic glyphs in `minted` (rendering them as blank spaces), all code, console messages, string literals, and comments MUST be 100% in English without any exception. Even if a question in Arabic asks to print a message (e.g., "اطبع أنّ العدد زوجي"), the code MUST print it in English (`Console.WriteLine("Even");`).
- **Document Skeleton:**
  ```latex
  \documentclass[14pt]{extarticle}
  \input{../../../scripts/tex_preamble.tex}  % adjust ../ depth to the file's location

  \title{...}

  \begin{document}
  \maketitle
  ...
  \end{document}
  ```

### 2.2. Build & Mandatory Compilation Check
- **Every `.tex` file you create or modify MUST be compiled to PDF and the build must succeed without errors.**
- **Always compile with `make` — NEVER run `xelatex` manually.** The [`Makefile`](file:///c:/dev/workspace/school_workspace/Makefile) sets `TEXMF_OUTPUT_DIRECTORY`, runs two passes, and passes the conditional flags (Section 2.3).
- **Targets** (path under `out/` mirrors the path under `src/`):

  | Command | Output | Flags |
  | :--- | :--- | :--- |
  | `make out/<path>/<name>.pdf` | Regular PDF | `detailed=true`, `withsols=false` |
  | `make out/<path>/<name>_printable.pdf` | Compact student handout | `detailed=false`, `withsols=false` |
  | `make out/<path>/<name>_sols.pdf` | Solutions | `detailed=true`, `withsols=true` |
  | `make out/<path>/<name>_wb.pdf` | Black-and-white landscape | `whiteblack=true` |
  | `make out/<path>/<name>_wb_sols.pdf` | Black-and-white landscape + solutions | `whiteblack=true`, `withsols=true` |

  For the basics textbook use `make basics_book` (Section 9.2).

  Example: `make out/oop/exs/ex02-Company.pdf`, then `make sclean` to remove temporary files. Bulk targets: `make tex`, `make pdf`, `make printable`, `make sols`, `make wb`, `make wbsols`, `make all`.
- **If a file contains `\ifwithsols` or `\ifdetailed` blocks, also build the `_sols` / `_printable` variant** to make sure both branches compile. The only exception is a lesson (`src/<subject>/lessons/<name>/`): it has no `_printable` version, so only `_sols` is built.
- **A build that hangs is a LaTeX error:** `xelatex` is not run in non-stop mode, so on an error it waits for input. Stop it and read the end of `out/<path>/<name>.log` (look for lines starting with `!`).

### 2.3. Conditional Compilation Flags
- `\ifdetailed` — sample console runs (`boxExample`) and visual hints. `true` in regular builds, `false` in `_printable` handouts (keeps them short and paper-efficient).
- `\ifwithsols` — reference solution boxes (`boxSolution`). `true` only in `_sols` builds.
- `\ifwhiteblack` — black-and-white A4 landscape presentation mode (`\LARGE` font, `bw` minted style, black borders). Use `\ifwhiteblack \clearpage \fi` (right after an item's `\filbreak`) only when an exercise must get its own landscape page (see Section 8).

### 2.4. Helper Macros & Global Defaults (in [`tex_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/tex_preamble.tex))
- `\newcolumntype{C}[1]{>{\centering\arraybackslash}p{#1}}` — centered fixed-width table column (`|C{2.5cm}|`).
- `\importpdfpage{filepath}{pagenum}` — imports a full-page PDF graphic.
- `\insertFullImg{filepath}` — centers an image at `0.9\paperwidth`.
- `\begin{pycell} ... \end{pycell}` — frameless, full-width cell for putting `minted` code inside an RTL table cell (see Section 5.7).
- **Global `minted` look:** `\setminted{fontsize=\small, breaklines=true, vspace=2pt}` (in `\ifwhiteblack` mode only `vspace=2pt` is set, since that mode uses `\LARGE`). `vspace` is the gap above and below a code block.
- **Compact `boxCode`:** the `simplecode` style sets `fontupper=\setstretch{0.95}, top=4pt, bottom=4pt, before skip=6pt, after skip=6pt`, so code boxes stay compact despite the global `onehalfspacing`.
- **Compact global layout:** the preamble also sets compact padding/skips for all callout boxes (`\tcbset`), tight line spacing for every `minted` block (`\setstretch{0.95}`), compact `\titlespacing*` for section headings, a default `\setlist{topsep=4pt, partopsep=0pt, parsep=2pt, itemsep=4pt}` (an explicit `itemsep=...` on a list still wins), `\widowpenalty`/`\clubpenalty` of $10000$, and page margins of $2.4$cm (top/bottom) and $2.2$cm (left/right).
- **Shared print style (worksheets, exams, lesson notes and books look alike):** [`common_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/common_preamble.tex) holds one palette and one set of helpers for all printed documents (slides keep their own theme). It applies automatically: navy title and headings with a thin rule, light callout boxes with a coloured bar on the right, and code boxes with a navy bar on the left. In `\ifwhiteblack` mode everything turns black and white. These are also available in every worksheet and lesson note:
  - **Given vs. Result tables:** the columns `G`/`g`/`e`, `O`/`o`, `U`/`u`, the dividers `I`/`J`, and `\inHead`, `\stepHead`, `\outHead`, `\inCode`, `\outCode`, `\resTrue`, `\resFalse`, `\resVal` (full table in [Section 9.6](#96-book-tables-proportional-widths-given-vs-output-visual-system--tablekeep)). Use them in new tracing and expression-evaluation tables.
  - **Boxes for lesson notes:** `lessonGoals` (goals of the lesson), `gameHook` (a real-life or game opener), `ideaCard[...]` (a reusable solution template), `chapterSummary` (key points for the exam), and `\recallPrompt{...}` / `\recallCheck{...}` (a question before the lesson and its answer at the end). In exercises keep using the boxes of Section 4.
  - **Badges:** `\bagrutTag{بمستوى البجروت}` and `\skillTag{...}` right after `\item`.
  - **Page-break helpers:** `\tablekeep{n}` before a `longtable`, `\item\besidebox` before a `boxCode` that opens an item, `\bookjoinnext`, `\bookkeepsols{n}` ([Section 9.2](#92-dual-compilation-architecture-extbook--isbookmaster--build-rules)), and `boxCodeLong` for a rare listing longer than a page. A heading never stays alone at the bottom of a page. A long table starts on the current page if at least its first rows fit; a question with code **and** a table that must stay together gets `\tablekeep{n}` before its `\item`.
- **Do NOT redefine any of the above** (the palette, `pycell`, `\setminted`, `\tcbset{...}`, `\setlist`, `\titlespacing`, geometry) in individual `.tex` files. Add a per-file override only when a specific document genuinely needs a different value.
- **List Spacing (`itemsep`):**
  - When the questions in a section/list are **short** (1–2 lines each), use `\begin{enumerate}[itemsep=1em]` (or `[resume, itemsep=1em]`).
  - When the questions are **longer** (multi-line descriptions, sub-questions, or examples), use `\begin{enumerate}[itemsep=2em]` (or `[itemsep=2.2em]` in multi-stage booklets).
  - To continue numbering across sections, use `\begin{enumerate}[resume, ...]`.

---

## 3. Strict Pedagogical Terminology (Arabic ↔ CS Concepts)

In high school CS and Bagrut exams, verb and noun choices convey exact technical specifications. **Never interchange these terms:**

| Arabic Term | Exact Technical Meaning | Code Equivalent |
| :--- | :--- | :--- |
| **تستقبل** | Reads input from the user via keyboard/console | `Console.ReadLine()` / `input()` |
| **تتلقى** | Receives values as method/function parameters | `public static void Foo(int x)` |
| **تطبع** | Outputs text/data directly to the console | `Console.WriteLine(...)` / `print(...)` |
| **تعيد** | Returns a value to the caller | `return value;` |
| **برنامج** | A full runnable program | Code executed inside `Main()` |
| **مقطع برنامج** | A focused code snippet | Logic lines without class/method boilerplate |
| **عملية خارجية** / **عملية** | Method / function (static or instance) | `public static ...` / `public ...` |
| **عملية داخلية** | Instance method belonging to a class | `public double GetSalary()` |
| **عملية مساعدة** | Private helper method (`private`) | `private int Clamp(int val)` |
| **فئة** | Class | `class ...` |
| **كائن** | Object / instance | `new ClassName(...)` |
| **عملية بنائية** | Constructor | `public Point(...)` |
| **صفات** | Fields / attributes of a class | `private double x;` |
| **مُعطى / معطيات** | Parameter(s) passed to a method | `(int amount, ScoutShip target)` |
| **جدول متابعة** | Tracing / dry-run table | Table tracking variables, conditions, outputs |

### 3.1. Language Policy: Technical Concepts vs. Code Identifiers
- **Technical Concepts (المصطلحات التقنية):** If an established Arabic term exists (e.g. `الوراثة` for Inheritance, `تعدد الأشكال` for Polymorphism, `مخطط الهرمية` for Hierarchy, `البرمجة كائنية التوجه` for OOP, `العمليات البنائية` for Constructors, `التحميل الزائد` for Overloading, `التحويل لأعلى` for Upcasting, `التحويل لأسفل` for Downcasting, `إعادة تعريف العمليات` for Overriding, `الفئة المجردة` for Abstract Class, `الواجهة` for Interface), **write the Arabic term only**. Do NOT append English translations in parentheses (avoid: `الوراثة (Inheritance)`, `البرمجة كائنية التوجه (OOP)`).
- **Code Identifiers, Keywords & Console Strings (أسماء الفئات والعمليات والمتغيرات والكلمات المحجوزة):** Keep multi-letter English identifiers, keywords, and strings wrapped in `\textenglish{...}` in questions, headings, tables, and prompts (e.g. `\textenglish{Employee}`, `\textenglish{ToString}`, `\textenglish{GetScore}`, `\textenglish{AddEmployee}`, `\textenglish{Get}` / `\textenglish{Set}`, `\textenglish{MAX}`, `\textenglish{virtual}`, `\textenglish{override}`, `\textenglish{protected}`, `\textenglish{base}`, `\textenglish{is}`, `\textenglish{as}`). This makes students implement the exact, unified identifiers. Escape underscores and `#` in text mode (`\textenglish{student\_name}`, `\textenglish{C\#}`).
- **Inline Numbers, Single-Letter Variables & Math Expressions Wrapped in `$` (كتابة الأرقام والمتغيرات أحادية الحرف داخل `$`):**
  - Every time a number appears inline with text (in questions, requirements, explanations, headings, grade allocations, constraints, ranges, loops, or indices), **wrap it in math mode with `$` (e.g. `$0$`, `$1$`, `$10$`, `$100$`, `$-5$`, `$3.14$`), and NEVER with `\textenglish{...}`**.
  - **Do NOT use `\textenglish{...}` when `$...$` can be used instead** — such as for single-letter variable names (`$a$`, `$b$`, `$c$`, `$i$`, `$k$`, `$n$`, `$x$`, `$y$`), single-letter option labels (`$A$`, `$B$`, `$C$`, `$D$`), arithmetic/comparison operators (`$+$`, `$-$`, `$/$`, `$//$`, `$\%$`, `$>$`, `$<$`), or simple mathematical assignments (`$a = 10$`, `$i = 0$`).
  - **NEVER use `\textenglish{...}` inside math mode `$...$`** (this is invalid in LaTeX). Whenever a multi-letter identifier must appear inside `$...$`, use `\text{...}` (e.g. `$\text{num1} = 9$`, `$\text{num1} \geq \text{num2}$`).
  - **CRITICAL Bidirectional Arrows Rule (منع انقلاب الأسهم بين العربية والإنجليزية):** NEVER place `\textenglish{...}` immediately adjacent to `$\rightarrow ...$` inside an Arabic RTL paragraph — `bidi` reorders the two runs and flips the visual meaning (e.g., **FORBIDDEN:** `\textenglish{Math.Abs(-9)} $\rightarrow 9$`, which renders backwards as `→9 Math.Abs(-9)`!). Instead:
    - For an **LTR code/math evaluation**, put the **entire** expression, arrow, and result inside a **single** `$...$` block using `\text{...}` (e.g. `$\text{Math.Abs}(-9) \rightarrow 9$`, `$\text{Step1}(3) \rightarrow 7$`) or inside `\begin{english}...\end{english}`.
    - For an **Arabic RTL prose transition** ("leads to / therefore"), use the RTL leftward arrow `$\leftarrow$` between Arabic clauses (e.g. `بما أنّ الشرط متحقّق $\leftarrow$ ندخل الحلقة`).

### 3.2. Mandatory Word Choices (تفضيلات المصطلحات الإلزامية)
1. **استخدام "تعريف" بدلاً من "ترويسة":** عند الإشارة إلى توقيع أو رأس الفئة أو العملية البرمجية (Header / Signature / Definition)، استخدم دائمًا مصطلح **"تعريف"** (مثل: `تعريف الفئة`، `تعريف العملية`) وتجنّب استخدام كلمة "ترويسة".
2. **استخدام "عملية" بدلاً من "دالة":** في جميع الأسئلة والملاحظات والحلول، اعتمد دائمًا مصطلح **"عملية"** (أو `عملية خارجية`، `عملية بنائية`، `عملية بنائية ناسخة`، `عملية بنائية افتراضية`، `عملية مساعدة`، `عمليات`) وتجنّب استخدام لفظ "دالة" أو "دوال".
3. **استخدام "نمط" بدلاً من "نوع" (Type):** عند الإشارة إلى نمط المعطيات أو الكائنات (`int`، `string`، `Employee`، `object`)، استخدم **"نمط"** (`من نمط`، `نمط الإرجاع`، `النمط الساكن`، `النمط الفعلي`، `فحص النمط`).
4. **استخدام "مؤشر" بدلاً من "مرجع" أو "فهرس" (Reference / Pointer & Index):** استخدم **"مؤشر"** (وجمعه `مؤشرات`) للإشارة إلى عنوان الكائن في الذاكرة (Reference) وكذلك للإشارة إلى رقم المكان في المصفوفة (Index).
5. **استخدام "حد / حدود" بدلاً من "عنصر / عناصر" (Array Element):** عند الحديث عن عناصر المصفوفة، استخدم **"حد"** و**"حدود المصفوفة"** (`الحدود الفارغة`، `الحدود المطابقة`).
6. **استخدام "مسح" بدلاً من "مرور" (Scan):** عند المرور على حدود مصفوفة أو مبنى معطيات، استخدم **"مسح المصفوفة"** (`نمسح المصفوفة`، `تمسح العملية`).
7. **استخدام "عامل" بدلاً من "معامل" (Operator):** مثل `العامل is`، `العامل as`، `العوامل المنطقية`.
8. **استخدام "أذونات الوصول" بدلاً من "الصلاحية" (Access Modifiers):** مثل `أذونات الوصول protected`، `بإذن وصول private`.
9. **استخدام "تطبيق" (Implementation):** عند الحديث عن كتابة كود الفئة أو العملية أو الواجهة (`تطبيق الفئة`، `تطبيق العملية`، `تطبّق الواجهة`).

### 3.3. Trilingual Terminology Glossary (عربي – עברית – English)

المصطلحات المعتمدة ثلاثية اللغة (عربية / عبرية / إنجليزية) كما ترد في ورقة المصطلحات الرسمية. عند صياغة الأسئلة والملاحظات والحلول استخدم هذه المصطلحات حصرًا:

| المصطلح بالعربية | המונח בעברית | Term in English |
| :--- | :--- | :--- |
| مصفوفة | מערך | Array |
| فئة | מחלקה | class |
| عملية | פעולה | function/method |
| كائن / كائنات | עצם\עצמים | Object/s |
| صفات | תכונות | property/attribute |
| عملية بنائية | פעולה בונה | constructor |
| عملية بنائية ناسخة | — | Copy constructor |
| عملية بنائية افتراضية | — | Default constructor |
| نمط | טיפוס | type |
| مباني معطيات | מבני נתונים | data structure |
| دور | תור | Queue |
| راصة | מחסנית | Stack |
| شجرة بينارية | עץ בינארי | Binary Tree |
| عقدة | חוליה | Node |
| سلسلة عُقَد | שרשרת חוליות | Node list |
| قائمة مترابطة | רשימה מקושרת | Node list |
| حد | איבר | element |
| ليست فارغة | לא ריקה | not empty |
| عملية تراجعية | פעולה רקורסיבית | recursive operation |
| حل تراجعي | פתרון רקורסיבי | recursive solution |
| حلقة | לולאה | loop |
| مسح | סריקה | scan |
| ادعاء الدخول | טענת כניסה | Precondition |
| ادعاء الخروج | טענת יציאה | Postcondition |
| عامل | אופרטור | operator |
| تعبير منطقي | ביטוי לוגי | logical expression |
| تعبير بولياني | ביטוי בוליאני | boolean expression |
| مؤشر | אינדקס | Index |
| مؤشر | הפניה | Reference / Pointer |
| ظهور | מופע | Instance |
| هدف العملية | מטרת הפעולה | Function Purpose |
| تعقيدات زمن التشغيل | סיבוכיות זמן ריצה | Complexity |
| عقدة في الشجرة | צומת בעץ | Node (Vertex) |
| جذر | שורש | Root |
| تفرعات في الشجرة | הסתעפות בעץ | Branch |
| ورقة | עלה | Leaf |
| مستوى | רמה | Level |
| مسار | מסלול | Path |
| شجرة فرعية | תת עץ | Sub-Tree |
| ابن أيسر | בן שמאלי | Left-Child |
| ابن أيمن | בן ימני | Right-Child |
| المسح الأولي | סריקה תחילית | Pre-Order |
| المسح الداخلي | סריקה תוכית | In-Order |
| المسح النهائي | סריקה סופית | Post-Order |
| المسح العرضي | חיפוש לרוחב | BFS: Breadth-First-Search |
| المسح للعمق | חיפוש לעומק | DFS: Depth-First-Search |
| أذونات الوصول | הרשאות הגישה | — |
| تطبيق | מימוש | Implementation |

**مصطلحات إضافية وردت نصًّا في امتحانات البجروت الرسمية (قسم البرمجة الموجّهة كائنات):**

| المصطلح بالعربية | המונח בעברית | Term in English |
| :--- | :--- | :--- |
| البرمجة الموجّهة كائنات | תכנות מונחה עצמים | Object-Oriented Programming (OOP) |
| توريث | הורשה | Inheritance |
| احتواء | הכלה | Composition / Containment |
| تعدّد الأشكال | פולימורפיזם | Polymorphism |
| واجهة التطبيق | ממשק | Interface |
| مخطّط هرميّ / مخطّط الفئات | תרשים היררכיה / תרשים מחלקות | Hierarchy / Class Diagram |
| مخطّط الكائنات | תרשים עצמים | Object Diagram |
| عملية رئيسية | פעולה ראשית | Main method |
| قطعة كود | קטע קוד | Code snippet |
| سليم / غير سليم | תקין / לא תקין | Valid / Invalid |
| مُخرَج / مُخرَجات | פלט | Output |
| خطأ في التجميع (مسح أوامر) | שגיאת הידור (קומפילציה) | Compilation error |
| خطأ في زمن التشغيل (تنفيذ أوامر) | שגיאת זמן ריצה | Runtime error |
| تحويل | המרה | Casting |
| تفعيل العملية | הפעלת פעולה | Method invocation / call |
| معطيات ثابتة | קבועים | Constants |
| منظومة مُحَوسَبة | מערכת ממוחשבת | Computerized system |

**ملاحظات:**
- الخلايا المعلّمة بـ (—) فارغة في ورقة المصطلحات الرسمية.
- المصطلحان "مؤشر" و"ابن أيسر" مكتوبان في الورقة الرسمية بصيغة ناقصة ("مؤش"، "أيس")؛ الصيغة المعتمدة هنا هي الصيغة الكاملة.
- في بعض امتحانات البجروت ترد أيضًا كلمات مثل `عنوان الفئة/العملية` (כותרת) أو `نوع التوجيه` (סוג ההפנייה)؛ في موادّنا نلتزم بالتفضيلات الإلزامية في القسم 3.2 (`تعريف`، `نمط`، `مؤشر`).

---

## 4. Semantic Callout Boxes (`tcolorbox`)

All callout boxes are defined in [`common_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/common_preamble.tex) with a coloured side bar and emoji icons. The optional argument is appended to the title; pass a leading dash for a subtitle (`\begin{boxNote}[- عنوان فرعي]`).

| Environment | Title / Icon | Primary Pedagogical Use |
| :--- | :--- | :--- |
| `\begin{boxDef}[#]` | `📘 تعريف # :` | Formal concept definitions or project story/domain framing (`[قصة السلسلة: ...]`). |
| `\begin{boxExercise}[#]` | `🧩 تمرين # :` | Standalone exercise blocks inside lesson notes. |
| `\begin{boxExample}[#]` | `📝 مثال # :` | Sample console input/output runs and illustrative scenarios (wrapped in `\ifdetailed`). |
| `\begin{boxNote}[#]` | `✨ ملاحظة # :` | Helpful hints, type selection reminders, or rules tables. |
| `\begin{boxAttention}[#]` | `🔔 تنبيه # :` | Important pedagogical reflections (`[- نقطة للتفكير]`), pre-submission checklists, or key distinctions. |
| `\begin{boxWarning}[#]` | `⚡ ملاحظة هامة # :` | Common pitfalls (e.g. integer division truncation) or mandatory workflow instructions (testing in `Main`). |
| `\begin{boxSolution}[#]` | `✅ حل # :` | Reference solutions wrapped inside `\ifwithsols ... \fi`. Labels like `[1]`, `[بديل]`, `[فرع أ]`. |
| `\begin{boxSymbol}[#]` | `🔣 رمز # :` | Mathematical or formal notation (Automata / Computational Models). |
| `\begin{boxHint}[#]` | `💡 تلميح # :` | Guided hints for challenging problems. |
| `\begin{boxCode}` | *(No title bar)* | Compact gray box for method signatures, localized code snippets, or exam cover instructions. |

### 4.1. Critical Rule: `tcolorbox` Environments Do NOT Split Across Pages
None of the boxes above can break across pages. A box taller than the remaining space jumps to the next page (leaving a large gap), and a box taller than a whole page overflows the bottom margin and is **clipped in print**.
- **Keep code boxes short and localized:** In summaries and lesson notes, avoid full-program listings in one `boxCode`. Write focused 8–15 line snippets showing the exact concept, plus 2–3 lines of `// Usage in Main:`.
- **Split long solutions** into several consecutive `boxSolution`s (see Section 7).
- **Keep tables inside boxes short** — a table row cannot break either.
- **Book rules (`book_preamble.tex`):** In [`book_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/book_preamble.tex), **all pedagogical callout boxes** (`chapterGoals`, `gameHook`, `ideaCard`, `chapterSummary`, `boxDef`, `boxNote`, `boxAttention`, `boxWarning`, `boxHint`, `boxExample`) **and `boxCode` are ALSO strictly unbreakable** so short/medium code listings and concept cards never split awkwardly across two pages (keep every unbreakable box under $\approx 28\text{–}30$ lines). **Only two environments are `breakable` in `book_preamble.tex`:**
  1. `boxSolution` (`lines before break=22`, `pad at break*=3pt`) — though very long multi-class OOP solutions should still be partitioned into logical labeled boxes (`\begin{boxSolution}[— الجزء الأوّل: ...]`, `\begin{boxSolution}[— الجزء الثاني: ...]`) separated by `\filbreak`.
  2. `boxCodeLong` (`lines before break=24`) — reserved **strictly** for rare full-class listings ($>32$ lines) in explanation/appendices that physically cannot fit on a single page. Never use `boxCodeLong` for short or medium snippets!

---

## 5. Document Types, Templates & Subject Conventions

### 5.1. Standard Worksheets & Practice Sheets (`exs/exXX-*.tex`)
- **Location:** `src/<subject>/exs/exXX-<TopicName>.tex`
- **Title Scheme** (adjust the sheet number, grade, and topic):
  ```latex
  \ifwithsols
  \title{حل ورقة تمرن X للصف العاشر $10$ - [الموضوع]}
  \else
  \title{ورقة تمرن X للصف العاشر $10$ - [الموضوع]}
  \fi
  ```
- **Reference Examples:**
  - C# Basics: [src/basics/exs/ex05-ifStatement.tex](file:///c:/dev/workspace/school_workspace/src/basics/exs/ex05-ifStatement.tex)
  - C# OOP Single Class: [src/oop/exs/ex01-PointClass.tex](file:///c:/dev/workspace/school_workspace/src/oop/exs/ex01-PointClass.tex)
  - C# Arrays & Classes Archive: [history_src/2025_26/basics/exs/ex10D-classes2-classesWithArrays.tex](file:///c:/dev/workspace/school_workspace/history_src/2025_26/basics/exs/ex10D-classes2-classesWithArrays.tex)

### 5.2. Progressive Multi-Stage OOP Booklets & Standalone C# Solutions
Progressive booklets (`كراس تمارين متدرج`) in `src/oop/exs/` teach object-oriented design, inheritance, polymorphism, abstract classes, and interfaces step by step through one domain story.

- **Files:** Each booklet exists as one full file (`exXX-<Name>.tex`) and as one file per stage (`exXX-<Name>_part1.tex`, `_part2.tex`, ...). Each stage's reference solution is in its own folder `exXX-<Name>_sol/partN/` (or `exXX_<name>_sol/partN/`).
- **Reference Examples:**
  - Employees & Company (5 stages): [ex02-Company.tex](file:///c:/dev/workspace/school_workspace/src/oop/exs/ex02-Company.tex), parts `ex02-Company_part1..5.tex`, solutions in [`ex02-Company_sol/`](file:///c:/dev/workspace/school_workspace/src/oop/exs/ex02-Company_sol)
  - Galactic Fleet (4 stages): [ex03-galacticFleet.tex](file:///c:/dev/workspace/school_workspace/src/oop/exs/ex03-galacticFleet.tex), solutions in [`ex03_galactic_fleet_sol/`](file:///c:/dev/workspace/school_workspace/src/oop/exs/ex03_galactic_fleet_sol)
  - Dragon Riders Academy (4 stages): [ex04-dragonRiders.tex](file:///c:/dev/workspace/school_workspace/src/oop/exs/ex04-dragonRiders.tex), solutions in [`ex04_dragon_riders_sol/`](file:///c:/dev/workspace/school_workspace/src/oop/exs/ex04_dragon_riders_sol)
- **Required Architectural Pattern:**
  1. **Header Boxes:** Open with `\begin{boxDef}[قصة السلسلة: ...]` introducing the narrative, followed by `\begin{boxWarning}` instructing students to update and run `Main` in every exercise.
  2. **Continuous Exercise Numbering:** `\begin{enumerate}[label=\textbf{تمرين \arabic*:}, wide=0pt, itemsep=2.2em]`, continued in later stages with `\begin{enumerate}[resume, ...]`.
  3. **Stage Progression** (one `\section*{المرحلة ...}` per stage):
     - **مقدمة للوراثة:** Build 2 sibling classes *without* inheritance (some identical fields/methods, some unique), then extract only the identical members into a common base class, followed by `\begin{boxAttention}[- نقطة للتفكير]` motivating inheritance.
     - **تطبيق الوراثة بين الفئات:** Refactor the base class (`protected` fields) and derived classes (`: base(...)`, `override ToString()` calling `base.ToString()`), and add a third derived class holding an array of objects (e.g. `Supervisor`, `MotherShip`, `AlphaDragon`).
     - **تعدد الأشكال وإدارة المجموعة:** A management/registry class holding a polymorphic array of the base type; `virtual`/`override` methods; downcasting with `is` and `as`; overriding `Equals(object obj)`.
     - **الفئات المجردة والواجهات:** Convert the base class to `abstract class` with an `abstract` method taking `object`, implement `IComparable` (`CompareTo(object obj)`), build `SortServices`, and write methods that filter by type (`is`) and return sorted sub-arrays.
     - A booklet may split one of these stages into two (e.g. the Company booklet has 5 stages).
  4. **Mandatory `Main` Verification in Every Exercise:** Every exercise MUST end with `\textbf{الفحص في \textenglish{Main}:}` specifying which objects to create, which methods to call (both valid and edge/failure cases), and what to print.
  5. **Standalone C# Solution Files:** Do NOT embed the evolving C# code inside `boxSolution` in the booklet. Put compilable C# classes (one `.cs` file per class + `Program.cs`) in the stage's solution folder; the full booklet's final solution equals the last stage's solution.

### 5.3. Homework (`exs/hwXX-*.tex`)
- **Location:** `src/<subject>/exs/hwXX-<TopicName>.tex`
- **Title Scheme:** `\title{وظيفة بيتية X للصف العاشر $10$: [الموضوع]}`
- **Header Boxes:** An imperative `boxWarning` reminding students to run and test their code before submission, followed by a `boxNote` about choosing proper types (`int` vs `double`).
- **Reference Examples:** [src/basics/exs/hw01-VariablesMathOperations.tex](file:///c:/dev/workspace/school_workspace/src/basics/exs/hw01-VariablesMathOperations.tex), [src/oop/exs/hw00-DateClass.tex](file:///c:/dev/workspace/school_workspace/src/oop/exs/hw00-DateClass.tex).

### 5.4. Lesson Notes & Student Summaries (`lessonNotes/`)
- **Location:** `src/<subject>/lessonNotes/`
- **Title Scheme:** `\title{ملخص: [الموضوع]}` or `\title{ملخص شامل للطلاب: [الموضوع]}` with `\author{أ. محمود اغبارية}`.
- **CRITICAL Rule — Never Use Worksheet Questions as Examples:** It is **strictly forbidden** for lesson notes, summaries, or slides to include code examples that are solutions to the questions in the worksheets (`exs/`). Always invent distinct, parallel examples (different numbers, conditions, or scenarios) that teach the same concept without giving away the answers to the exercises.
- **Two Formats:**
  1. **Detailed Lesson Notes:** Formal syntax in `boxCode`, rules tables, memory/TikZ diagrams, and in-class `boxExercise` blocks. Examples: [src/basics/lessonNotes/01-variables_math_string_operations_new.tex](file:///c:/dev/workspace/school_workspace/src/basics/lessonNotes/01-variables_math_string_operations_new.tex), [history_src/2025_26/basics/lessonNotes/12-classes.tex](file:///c:/dev/workspace/school_workspace/history_src/2025_26/basics/lessonNotes/12-classes.tex).
  2. **Compact Printable Student Summaries:** Each numbered topic (`\subsection*{1. ...}`, preceded by `\filbreak`) has a strict 3-part structure:
     - `\textbf{الفكرة:}` — concise 1–2 sentence explanation using exact terminology.
     - `\begin{boxCode} ... \end{boxCode}` — short, localized, self-contained example + `// Usage in Main:`.
     - `\textbf{تنبيه:}` — a common exam mistake to avoid (optional when there is no typical mistake).
     - Reference examples: [src/oop/lessonNotes/student_summary_csharp_oop.tex](file:///c:/dev/workspace/school_workspace/src/oop/lessonNotes/student_summary_csharp_oop.tex), [src/basics/lessonNotes/01-variables_math_string_operations_new_summary.tex](file:///c:/dev/workspace/school_workspace/src/basics/lessonNotes/01-variables_math_string_operations_new_summary.tex).

### 5.5. Exams & Quizzes (`exams/`)
- **Title Scheme:** `\title{اختبار شهري للصف $10$-$10$}` or `\title{امتحان فصلي ...}`
- **Exam Rules Header Box:** Inside `\ifwithsols \else \begin{boxCode} ... \end{boxCode} \fi`: exam duration, ink-only requirement, external answer sheet instructions, and allowed materials.
- **Point Allocations:** Next to question headers as `\item \textbf{السؤال الأوّل} ($25$ علامة)`, and next to sub-questions as `($10$ علامات)` or `\textbf{(بونوس $+5$ علامات)}`.
- **Detached Student Tear-Off Answer Sheet (`ورقة تسليم للطالب`):** When students must hand in tracing tables (`جدول متابعة`) or fill-in tables, duplicate those tables at the very end of the document inside `\ifwithsols \else ... \fi`, preceded by an empty spacer page (`\clearpage \thispagestyle{empty} \mbox{} \clearpage`), so in double-sided printing the tear-off sheet is on its own physical sheet.
- **Reference Examples:** [history_src/2025_26/basics/exams/exam01-BasicsMathIf1.tex](file:///c:/dev/workspace/school_workspace/history_src/2025_26/basics/exams/exam01-BasicsMathIf1.tex), [history_src/2025_26/basics/exams/exam04-final_untilClasses2.tex](file:///c:/dev/workspace/school_workspace/history_src/2025_26/basics/exams/exam04-final_untilClasses2.tex).

### 5.6. Bagrut Question Fragments (`bagrut_questions/`)
- **Architecture:** Each Bagrut question file `bagrut_questions/<subject>/<topic>_<year>_<examId>_<qNum>.tex` is a **document fragment** (no `\documentclass`, no `\begin{document}`) that is `\input{...}` into topic compilations or full exam booklets (e.g. [src/oop/review_basics/bagrut371-2026.tex](file:///c:/dev/workspace/school_workspace/src/oop/review_basics/bagrut371-2026.tex)). Verify a fragment by building the document that includes it.
- **Splitting Long `boxSolution` Blocks:** A `boxSolution` does NOT split across pages on its own; if its content is too tall for a single page, it overflows into the invisible bottom area of the page and gets clipped. Whenever a Bagrut solution is long or has multiple branches (`أ`, `ب`, `ج`), split it into several consecutive `boxSolution` blocks separated by `\filbreak` so it continues cleanly on the next page (see Sections 4.1 and 7).
- **Bullet Alignment Inside `boxSolution`:** When an `\item` inside `\begin{enumerate}` is immediately followed by a `\begin{boxCode}` or a table, write `\item .` (with a period) so `polyglossia`/`bidi` does not misalign the bullet vertically.
- **Reference Example:** [bagrut_questions/basics/classes2_2026_899371_5.tex](file:///c:/dev/workspace/school_workspace/bagrut_questions/basics/classes2_2026_899371_5.tex).

### 5.7. Standard LaTeX Table Patterns

- **Mandatory Rule — Use `longtable` Whenever Relevant (Tables With Long Text, Code Cells, or Many Rows):**
  - Always use `\begin{longtable}{...} ... \end{longtable}` instead of `\begin{tabular}{...} ... \end{tabular}` for any table that contains long/multi-line text, `pycell` code blocks, TikZ figures, or many rows (including class specification tables, code-output tables, loop-matching tables, boolean-expression tables, and multi-row fill-in tables). Unlike `tabular`, `longtable` splits cleanly across page boundaries and prevents large vertical gaps or bottom-margin overflows.
  - Note: `longtable` centers itself automatically (`\LTleft=\fill`, `\LTright=\fill`), so do not wrap it in `\begin{center}`; wrap it in a group `{\renewcommand{\arraystretch}{...} \begin{longtable}{...} ... \end{longtable}}` when adjusting row spacing.
  - **Exception:** `longtable` cannot be used inside a `tcolorbox` (`boxSolution`, `boxNote`, etc.) or inside another table cell; keep tables that are inside a `tcolorbox` or tiny 1–2 row diagrams (like 1D array visuals) as `tabular`.

1. **Two-Column RTL Class Specification Table (واجهة الفئة / ملخص الفئة):**
   - **When to use:** Every time a question describes a class (its attributes and/or several methods), present it in this table. If a question only asks to add **a single method** to an existing class, write it as regular text instead.
   - **Exact style:** use `longtable` with the columns `|>{\raggedleft\arraybackslash}p{0.4\textwidth}|>{\raggedright\arraybackslash}p{0.5\textwidth}|` (Arabic description on the right, English definition on the left):
   ```latex
   {\renewcommand{\arraystretch}{1.2}
   \small
   \begin{longtable}{|>{\raggedleft\arraybackslash}p{0.4\textwidth}|>{\raggedright\arraybackslash}p{0.5\textwidth}|}
   \hline
   \multicolumn{2}{|c|}{\textbf{الفئة الأساسية: \textenglish{Employee}}} \\
   \hline
   صفات محمية: رقم الهوية، الاسم، وسنوات الأقدمية. & \textenglish{protected string id, name;} \newline \textenglish{protected int seniority;} \\
   \hline
   عمليتان بنائيتان لتهيئة صفات الموظف. & \textenglish{public Employee(string id, string name, int seniority)} \newline \textenglish{public Employee(string id, string name)} \\
   \hline
   عمليات \textenglish{Get}، \textenglish{SetName}، \textenglish{AddSeniorityYear}، و \textenglish{ToString}. & \textenglish{GetId(), GetName(), GetSeniority(), SetName(...), AddSeniorityYear(), ToString()} \\
   \hline
   \end{longtable}}

   \vspace{1em}
   ```
2. **Left-to-Right Tracing Table (`جدول متابعة`):** Always wrap tracing tables in `\begin{english}` so columns flow left-to-right like code execution. Use `longtable` when the tracing table is outside a `tcolorbox` and has many rows, or `tabular` when inside `boxSolution`:
   ```latex
   {\begin{english}
   \renewcommand{\arraystretch}{1.6}
   \begin{longtable}{|C{2cm}|C{2cm}|C{3cm}|C{3.5cm}|}
   \hline
   \textbf{a} & \textbf{b} & \textbf{a > b} & \textarabic{\textbf{المخرجات}} \\
   \hline
    & & & \\ \hline
   \end{longtable}
   \end{english}}
   ```
3. **Visual 1D Array Diagram (رسم مصفوفة مع مؤشراتها):**
   ```latex
   \begin{center}
   \begin{english}
   \begin{tabular}{c|c|c|c|c|}
   \multicolumn{1}{c}{} & \multicolumn{1}{c}{\small 0} & \multicolumn{1}{c}{\small 1} & \multicolumn{1}{c}{\small 2} & \multicolumn{1}{c}{\small 3} \\ \cline{2-5}
   \textbf{arr} & 14 & 7 & 22 & 5 \\ \cline{2-5}
   \end{tabular}
   \end{english}
   \end{center}
   ```
4. **Table With Code Cells (جدول يحوي مقاطع برنامج):** When a cell must contain code (e.g. a "what does each method print" table with columns *البند / العملية / المُخرج* or a two-column loop matching table), use `longtable` and put the code in a `pycell` inside a **fixed-width `p{...}` column**, so it stays left-to-right inside the RTL table and the table can break across pages between rows:
   ```latex
   {\renewcommand{\arraystretch}{1.3}
   \begin{longtable}{|C{1.2cm}|p{8cm}|C{3.5cm}|}
   \hline
   \textbf{البند} & \textbf{العملية} & \textbf{المُخرج} \\
   \hline
   أ &
   \begin{pycell}
   \begin{english}
   \begin{minted}{python}
   def ex1():
       a = 5
       print(a * 2)

   ex1()
   \end{minted}
   \end{english}
   \end{pycell}
   & \\
   \hline
   \end{longtable}}
   ```

### 5.8. Python (`src/python/pythonA/`) & Computational Models (`computational_models/`)
- **Python Conventions:**
  - Wrap code in `\begin{english} \begin{minted}{python} ... \end{minted} \end{english}`.
  - Use `snake_case` for all Python variable and function identifiers (`sum_even`, `user_age`).
  - Reference example: [src/python/pythonA/pythonA_review2.tex](file:///c:/dev/workspace/school_workspace/src/python/pythonA/pythonA_review2.tex).
- **Computational Models / Automata Conventions:**
  - Formal notation: alphabet $\Sigma$, stack alphabet $\Gamma$, word length $|w|$, character count $\#_a(w)$, concatenation $w_1 \cdot w_2$ / $L_1 \bullet L_2$, reversal $w^R$ or $R(w)$, complement $\overline{L}$, Turing left-end marker $\vdash$, blank symbol $\triangle$.
  - State diagrams use TikZ `automata` (`\begin{tikzpicture}[shorten >=1pt, node distance=2.8cm, on grid, auto, >={Stealth[round]}]`) wrapped inside `\begin{english}`.
  - Reference examples: [history_src/2025_26/computational_models/lessonNotes/01-DFA.tex](file:///c:/dev/workspace/school_workspace/history_src/2025_26/computational_models/lessonNotes/01-DFA.tex), [history_src/2025_26/computational_models/lessonNotes/03-TuringMachine.tex](file:///c:/dev/workspace/school_workspace/history_src/2025_26/computational_models/lessonNotes/03-TuringMachine.tex), [history_src/2025_26/computational_models/exams/diplomme2026.tex](file:///c:/dev/workspace/school_workspace/history_src/2025_26/computational_models/exams/diplomme2026.tex).

---

## 6. Question Formulation & Pedagogical Guidelines

### 6.1. Scaffolding & Section Structure
- Group questions into clear thematic sections (`\section*{القسم الأول: ...}` or `\section*{المرحلة الأولى: ...}`). Each section starts on a new page and every `\item` ends with `\filbreak` (see Section 8).
- Questions must be graduated:
  - Start with direct, single-variable or single-concept questions.
  - Progress through compound conditions and multi-variable logic.
  - Continue with real-world application scenarios (tax tiers, cinema pricing, date validation, company management).
  - Only the final general section includes 1–2 challenging multi-step questions.

### 6.2. When to Include `boxExample` Blocks
- **Do NOT add `boxExample` to easy, clear questions** (positive/negative, even/odd, pass/fail, password match, simple comparisons). Text-only questions let several fit on one page of the student handout.
- **Add `boxExample` (always wrapped in `\ifdetailed ... \fi`) ONLY for:**
  1. Non-obvious output formatting (e.g. `3 < 9 < 15`, `Result = 15`).
  2. Multi-input or conditional pricing/tier calculations (e.g. cinema discounts, electricity brackets).
  3. Boundary and error cases (e.g. division by zero, invalid dates, leap years).
- **Arithmetic Breakdown Rule:** When an example involves a multi-step calculation, write the step-by-step arithmetic in Arabic right below the example box:

  ```latex
  \begin{boxExample}
  ...
  \end{boxExample}
  لأنّ $30 + 0.18 \cdot 30 = 35.4$
  ```

### 6.3. Formatting Prompts
- **Class Descriptions Use a Table:** Whenever a question describes a class's attributes and/or methods, use the class table from Section 5.7. A request to add a **single method** is written as regular text.
- **Inline Numbers Wrapped in `$:`** Always wrap inline numbers in math mode (e.g. `$0$`, `$5$`, `$10$`, `$-1$`, `$100$`) instead of `\textenglish{...}` or bare digits.
- **Bold Key Terms:** Bold critical words to prevent misreading, e.g. `الراتب \textbf{الشهري}`, `الضريبة \textbf{السنوية}`, `\textbf{موجب}`, `\textbf{سالب}`, `\textbf{غير سالب}`.
- **Explicit Assumptions:** State domain constraints in parentheses, e.g. `(افترض أنّ الرقمين ليسا صفرًا.)`, `(عدد صحيح موجب)`.

---

## 7. Solution & Code Standards

- **Strict Bracing Rule:** Every `if`, `else if`, `else`, `for`, and `while` block in C# solutions and examples MUST have curly braces `{ }`, even for a single statement:

  ```csharp
  // CORRECT:
  if (num > 0)
  {
      Console.WriteLine("Positive");
  }
  else
  {
      Console.WriteLine("Negative");
  }

  // FORBIDDEN:
  if (num > 0) Console.WriteLine("Positive");
  ```

- **Solution Wrapping:** Code always goes in `english` + `minted`; in worksheets, solutions go in `\ifwithsols` + `boxSolution`:

  ```latex
  \ifwithsols
  \begin{boxSolution}
  \begin{english}
  \begin{minted}{csharp}
  ...
  \end{minted}
  \end{english}
  \end{boxSolution}
  \fi
  ```

- **Identifier Naming & `this.` in C#:**
  - Fields (`private` or `protected`), local variables, and parameters: meaningful `camelCase` (`temperature`, `birthYear`, `totalCost`, `seniority`).
  - Methods and classes: `PascalCase` (`GetSalary`, `AddEmployee`, `Technician`).
  - Inside constructors and methods, access fields with `this.` (`this.name = name;`, `return this.score;`).
- **Zero Arabic in Code (Console Messages, String Literals & Comments):** It is **strictly and totally forbidden (without any exception)** to write any Arabic characters inside code — neither in print/output commands (`Console.WriteLine(...)`, `print(...)`) nor in inline/block comments (`// ...`, `# ...`) nor in string literals. Always write all console prompts, outputs, and code comments in English (`Console.WriteLine("Enter temperature:");`, `// Reject negative values`), even when the Arabic question prompt phrases the output requirement in Arabic.
- **Alternative Solutions:** When showing two valid approaches (e.g. nested `if` vs. `&&`), use consecutive boxes labeled `\begin{boxSolution}[1]` and `\begin{boxSolution}[2]` (or `[بديل]`).
- **Partitioning Long Solutions:** A single `boxSolution` cannot break across pages, so a long solution (a full class, several helper methods, a long decision tree) would be clipped. **Long solutions MUST be split into several consecutive boxes:**
  - Split at logical points (e.g. Part 1: fields & constructors, Part 2: methods & `Main`; or `[فرع أ]` / `[فرع ب]`).
  - Label each box: `\begin{boxSolution}[الجزء الأول: ...]`, `\begin{boxSolution}[الجزء الثاني: ...]`.
  - Put `\filbreak` (not `\clearpage`) between the boxes, so the next box moves to a new page only if it does not fit:
    ```latex
    \ifwithsols
    \begin{boxSolution}[الجزء الأول: تعريف الفئة والعمليات البنائية]
    \begin{english}
    \begin{minted}{csharp}
    // ... Part 1 code ...
    \end{minted}
    \end{english}
    \end{boxSolution}

    \filbreak

    \begin{boxSolution}[الجزء الثاني: العمليات الإضافية والعمليات المساعدة]
    \begin{english}
    \begin{minted}{csharp}
    // ... Part 2 code ...
    \end{minted}
    \end{english}
    \end{boxSolution}
    \fi
    ```

---

## 8. Pagination & Spacing Rules

These two rules are **mandatory** in every document. Any older pattern that contradicts them (e.g. `\clearpage` every 2–3 questions) is obsolete.

1. **`\filbreak` after every `\item` (always, outside any `\fi`):**
   At the end of each `\item` block — after the question text and after any `\ifdetailed ... \fi` / `\ifwithsols ... \fi` blocks belonging to it — put `\filbreak` on its own line, **outside** the conditional, so it applies in every build (regular, printable, solutions, white/black). The next item stays on the current page if it fits and moves to a new page only if it does not, so a question is never separated from its example/solution box.
   ```latex
   \begin{enumerate}[label=\textbf{تمرين \arabic*:}, wide=0pt, itemsep=2.2em]
   \item اكتب برنامجًا يستقبل ...
   \ifdetailed
   \begin{boxExample}
   ...
   \end{boxExample}
   \fi
   \ifwithsols
   \begin{boxSolution}
   ...
   \end{boxSolution}
   \fi
   \filbreak

   \item ...
   \filbreak
   \end{enumerate}
   ```
   - Applies to items at every nesting level of question/exercise lists (including sub-questions `أ.`, `ب.`).
   - Does NOT apply to short lists inside a `tcolorbox` (`boxNote`, `boxAttention` checklists, ...) or inside tables, since a box cannot break anyway.
2. **`\clearpage` before every `\section` / `\section*`:**
   Every new section (`القسم ...`, `المرحلة ...`, `الجزء ...`) starts on a new page. Put `\clearpage` on its own line directly before `\section*{...}`.
   - **Only exception:** the first section of the document (it follows the title and any opening boxes directly) — do not push it to a new page.
   - If an `enumerate` list continues across sections, close it before `\clearpage \section*{...}` and reopen it with `\begin{enumerate}[resume, ...]`.

**Other pagination & spacing rules (consistent with the two rules above):**
- **Question list spacing (`itemsep`):** Use `\begin{enumerate}[itemsep=1em]` when questions are short (1–2 lines each), and `\begin{enumerate}[itemsep=2em]` when questions are longer (see Section 2.4).
- **Subsections:** Use `\filbreak` (not `\clearpage`) before each `\subsection*`, so a topic heading and its code box stay together on the same page.
- **Between partitioned solution boxes** inside one item: use `\filbreak` (Section 7).
- **No other `\clearpage`:** Do not add `\clearpage` between questions or inside `\ifwithsols`; the `\filbreak` after each `\item` already handles it. The only other allowed forced breaks are the exam tear-off spacer page (`\clearpage \thispagestyle{empty} \mbox{} \clearpage`, Section 5.5), standalone open-book exam cheat-sheets (Section 9.8), and `\ifwhiteblack \clearpage \fi` right after an item's `\filbreak` when an exercise must get its own page in landscape presentation mode.

---

## 9. Textbook Authoring & Unified Book Style (`src/<subject>/book/` & `book_preamble.tex`)

All textbooks in this repository (reference implementation: C# Basics textbook in [`src/basics/book/`](file:///c:/dev/workspace/school_workspace/src/basics/book) with [`scripts/book_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/book_preamble.tex)) MUST follow every convention below so that every chapter—even when drafted across multiple sessions or subagents—reads with **one cohesive authorial voice, identical visual grammar, and print-ready page layout**.

### 9.1. Curriculum Scope, External Sources & Preserving Diagnostic Questions
1. **Bagrut-Focused Scope (التركيز على ما يرد فعليًّا في البجروت):**
   - Depth of explanation and question volume per chapter must reflect the **official Ministry teaching-hour allocation** and **what actually appears in Bagrut exams**.
   - Topics mentioned in the Ministry syllabus that **never appear in Bagrut exams**: either omit them or mention them conceptually in a brief `boxNote` without chapter exercises. When full coverage of major non-Bagrut algorithmic topics is desired (e.g., Binary Search, Selection Sort, Insertion Sort), place them in a dedicated **Enrichment Appendix** (`ملحق الإثراء`, Section 9.8) and add a pointer from the relevant chapter (`راجع ملحق الإثراء — الملحق~\ref{...}`).
   - **Exclude Non-Bagrut / Rubric-Penalized Constructs:** Do NOT teach or use constructs absent from the official Bagrut reference sheet or penalized by Bagrut graders — such as `break` / `continue` inside loops (always write proper compound boolean loop conditions instead!), `switch`, `do-while`, ternary `?:`, `ref` / `out`, jagged arrays `[][]`, legacy `{0}` string formatting, or unapproved `string` methods (`Replace`, `Insert`, `Remove`).
2. **Originality Policy for External Sources:**
   - Materials authored in this repository (`src/`, `history_src/`) may be reused or adapted freely.
   - When drawing inspiration from external teachers' worksheets or exams, **never copy their questions verbatim** — extract the underlying algorithmic idea and author a completely fresh scenario, wording, numbers, and solution.
3. **Smooth Gradation & Preserving Diagnostic Questions:**
   - Bridge every conceptual leap with intermediate scaffolding questions so there are no abrupt jumps in difficulty.
   - **Never delete diagnostic/pre-coding questions** ("find the bug", "a student wrote X — critique and fix it", dry-run tracing tables, reverse tracing, fill-in-the-blanks) even if their code boxes take vertical space. The master book serves as the comprehensive single source from which teacher slides and compact coding-only student editions are derived later.

### 9.2. Dual-Compilation Architecture (`extbook` & `\isbookmaster`) & Build Rules
- **Master Book (`src/<subject>/book/<subject>_book.tex`):**
  - Uses `\documentclass[14pt,openany]{extbook}`, `\input{../../../scripts/book_preamble.tex}`, and defines `\newcommand{\isbookmaster}{1}` **before** `\begin{document}`.
  - Order of front/main/back matter:
    1. Custom `titlepage` (with `\ifwithsols` teacher-edition badge vs. student-edition badge, TikZ topic-flow graphic, author box, and bottom non-commercial notice).
    2. Dedicated copyright & non-commercial license page (Section 9.3).
    3. Unnumbered introduction `\chapter*{...}` (e.g. `كيف تدرس بهذا الكتاب؟`) + `\addcontentsline{toc}{chapter}{...}` explaining the 5-station chapter methodology, how to use the book in an open-book Bagrut exam, and a **Core Track vs. Extended Track (`المسار الأساسي والمسار الموسَّع`)** pacing table for teachers and students.
    4. `\tableofcontents` (`tocdepth=2` so chapters, sections, and subsections are indexed for fast exam-day lookup).
    5. `\input{src/<subject>/book/ch01-...tex}` through `chNN-...tex`.
    6. `\appendix` followed by `\input{src/<subject>/book/appA-...tex}`, `appB-...tex`, `appC-...tex`.
    7. A **single** `\bookclosing` at the very end of `<subject>_book.tex`. **Individual chapter and appendix files MUST NOT end with `\bookclosing` or "أرجو لكم وقتًا ممتعًا — الأستاذ محمود اغبارية"!**
- **Standalone + Master Dual Wrapper on Every Chapter & Appendix:**
  Every `chXX-*.tex` and `appX-*.tex` MUST compile cleanly **both** when `\input`-ed into `<subject>_book.tex` **and** when built standalone via `make`:
  ```latex
  \ifdefined\isbookmaster\else
  \documentclass[14pt,openany]{extbook}
  \input{../../../scripts/book_preamble.tex}
  \begin{document}
  % In chXX files (where XX > 1), optionally: \setcounter{chapter}{<XX-1>}
  % In appX files: \appendix \setcounter{chapter}{<index-1>}  % 0 for A, 1 for B, 2 for C
  \fi

  \chapter{عنوان الفصل}
  ...
  \ifdefined\isbookmaster\else\expandafter\bookstandaloneend\fi
  ```
- **Dynamic Cross-References (`\label` / `\ref`) & Cross-File Guards:**
  - **Within a chapter:** NEVER hardcode question numbers (forbidden: `من السؤال $15$`). Always place `\label{q:chXX_topic}` right after `\item` (`\item\label{q:ch11_point} ...`) and cite it via `السؤال~\ref{q:ch11_point}` (`chapterExs` automatically formats `ref=\arabic*`).
  - **Across separate files** (e.g. a chapter pointing to an appendix, or Appendix A pointing to Appendix B): always guard `\ref{...}` with `\ifdefined\isbookmaster` so standalone chapter/appendix builds never print `??`:
    ```latex
    راجع ملحق الإثراء (الملحق~\ifdefined\isbookmaster\ref{app:search_sort}\else\textenglish{C}\fi).
    ```
- **Book Build Rule:**
  - Build the basics book with **`make basics_book`**. It builds the master book (regular, `_printable`, `_sols`) and every standalone chapter/appendix, rebuilds only what is out of date (it tracks the `\input`-ed chapters and the preambles), repeats `xelatex` until the table of contents and references stop changing, and runs the builds in parallel (`BOOK_JOBS=n` sets how many, default $6$). To build one file, name it: `make out/basics/book/ch05-loops_basics_sols.pdf`.
  - Parallel builds are safe there because every PDF has its own `minted` cache folder. The generic `out/%.pdf` rules share one `_minted/` folder and do not track `\input`-ed files, so **a new textbook needs its own `book_rule` lines in the [`Makefile`](file:///c:/dev/workspace/school_workspace/Makefile)** instead of the generic rules.
- **Layout Helpers from `common_preamble.tex` (use them instead of manual `\vspace` / `\clearpage`):**
  - `\item\besidebox` — for an `\item` that starts directly with a `boxCode`, so the number sits beside the box.
  - `\bookjoinnext` — replaces the `\filbreak` between the last short questions of a section, so they do not end up alone on a nearly empty page (it still breaks normally in `_sols`).
  - `\bookkeepsols{n}` — in `_sols` only, moves the next block to a new page if fewer than `n` lines remain.

### 9.3. Copyright & Free Non-Commercial Educational License
Every textbook in this workspace is released free for non-commercial educational use and strictly closed to commercial exploitation. Ensure all three layers are present:
1. **Cover Notice (Title Page bottom):**
   `متاح مجّانًا للاستعمال التعليمي غير التجاري — يُمنع استخدامه للتجارة أو التكسّب بأيّ طريقة`
2. **Copyright Page (Page 2 of `<subject>_book.tex`):** Formal `tcolorbox` stating `© جميع حقوق التأليف محفوظة للمؤلّف — الأستاذ محمود اغبارية`, granting free personal/classroom reading and printing with attribution (`الإتاحة المجّانية للاستعمال غير التجاري`) and prohibiting any sale, paid course/platform bundle, or commercial redistribution (`حظر الاستخدام التجاري والتكسّب المادّي`) without prior written permission.
3. **Chapter-Opener Footer (`book_preamble.tex`):** Automatically rendered on every `plain` chapter/appendix opening page via `\bookcopyrightshort` — do not override `\fancypagestyle{plain}`.

### 9.4. Unified 5-Station Chapter Structure & Authorial Voice
Every chapter (`ch01`..`chNN`) MUST follow the exact same five stations and section-naming conventions:

1. **Station 1 — Chapter Opener & Learning Roadmap:**
   - `\chapter{عنوان الفصل}` followed immediately by `\begin{chapterGoals} ... \end{chapterGoals}` with 3–5 concise bullets (`\begin{itemize}[nosep]`) summarizing what the student will master.
2. **Station 2 — Gamified Hooks, Focused Explanations & Algorithmic Idea Cards:**
   - Divided into 2–5 thematic `\section{...}` blocks (and `\subsection{...}` subtopics).
   - **Gamification & Real-Life Analogy First (`gameHook`):** Introduce major concepts with `\begin{gameHook}[عنوان التشبيه من الواقع أو الألعاب]` *before* diving into code syntax (e.g., secret-number guessing game, numbered bus seats, padlock/safe digits, hospital director & department heads). Keep each `gameHook` vivid, concrete, and concise (4–9 lines).
   - **Algorithmic Pattern Cards (`ideaCard`):** Encapsulate every reusable Bagrut coding template in `\begin{ideaCard}[عنوان القالب البرمجي]` (**always pass a descriptive unnumbered title in `[...]`, e.g. `[قالب التصفية على مرحلتين بمؤشر كتابة مستقلّ]`** — never leave `ideaCard` without `[...]` and never number cards inside `[...]`).
   - **CRITICAL Section-Naming Boundary:** NEVER use `الفكرة الأولى:` / `الفكرة الثانية:` in **explanation** `\section` or `\subsection` titles! Those prefixes belong **exclusively** to the exercise subsections in Station 4.
   - **End-of-Explanation Exam Cheat-Sheet (`chapterSummary`):** Right before the first exercise section, close the explanation with `\begin{chapterSummary}` containing 3–5 high-yield bullets, where **every bullet starts with a bold lead-in** (`\item \textbf{عنوان المفتاح:} ...`).
3. **Station 3 — Foundational & Diagnostic Exercises (`\clearpage \section{أسئلة تأسيسية — ...}`):**
   - Starts `\begin{chapterExs}` (continuous numbering `1.`, `2.`, ...).
   - Contains non-from-scratch diagnostic tasks: expression evaluation, dry-run tracing tables (`جدول متابعة`), reverse tracing ("find the input that prints X"), bug hunting (compilation/runtime/logical), evaluating flawed student solutions (`طُلب من طالب... فكتب...`), fill-in-the-blanks, writing preconditions/postconditions (`ادّعاء الدخول وادّعاء الخروج`), and stating a mystery method's purpose (`هدف العملية`).
4. **Station 4 — Graduated Core Ideas (`\clearpage \section{الأفكار الأساسية — ...}`):**
   - Partitioned into `\subsection{الفكرة الأولى: ...}`, `\subsection{الفكرة الثانية: ...}`, `\subsection{الفكرة الثالثة: ...}` (up to 4–5 core ideas per chapter).
   - Each subsection reopens `\begin{chapterExs}[resume]` and closes `\end{chapterExs}`.
   - Graduated coding exercises progressing smoothly from direct single-step implementations to intermediate variations.
5. **Station 5 — General Ideas & Bagrut-Level Synthesis (`\clearpage \section{أفكار عامّة وأسئلة بمستوى البجروت}`):**
   - Reopens `\begin{chapterExs}[resume]`.
   - Multi-part integrated questions (sub-parts numbered `1.`, `2.`, `3.` via `\begin{enumerate}` — where later parts explicitly invoke methods written in earlier parts, mirroring Bagrut rubric design). Prefix full Bagrut-caliber items with `\bagrutTag{بمستوى البجروت}` right after `\item`.
   - **Strict 3-Section Exercise Rule:** NEVER append a 4th exercise section (e.g., `أسئلة إضافية لتعميق الفهم`) at the end of a chapter. Any new exercises added during future edits must be integrated into Stations 3, 4, or 5 according to their type and difficulty.

### 9.5. Book Callout Boxes, Badges, Subtitles & PDF Bookmark Safety
- **Box Subtitle Punctuation Rule (Crucial Distinction!):**
  - Standard callout boxes from `common_preamble.tex` (`boxDef`, `boxNote`, `boxAttention`, `boxWarning`, `boxHint`, `boxExample`, and multi-part `boxSolution`) concatenate `#1` directly after the box name (`ملاحظة ~#1 :`). In books, **always start their optional `[...]` subtitle with an em-dash `—`**:
    ```latex
    \begin{boxWarning}[— فخّ القسمة الصحيحة قبل التحويل]
    \begin{boxAttention}[— ثلاثة أسئلة تكشف الفهم]
    \begin{boxSolution}[— الجزء الأوّل: تطبيق الفئة \textenglish{Point}]
    ```
  - The boxes `chapterGoals`, `lessonGoals`, `gameHook`, `chapterSummary`, and `ideaCard` **already insert their own separator** (`~— ` or `: `). Pass their optional `[...]` title **WITHOUT** a leading dash:
    ```latex
    \begin{gameHook}[حافلة الأرقام: لكلّ كرسي رقمه]
    \begin{ideaCard}[دمج مصفوفتين مرتّبتين بثلاثة مؤشرات (\textenglish{MergeSorted})]
    ```
- **RTL-Safe Inline Badges:** Always use `\bagrutTag{بمستوى البجروت}` and `\skillTag{...}` (implemented with `\mbox{\tikz[baseline=...]{...}}` in `common_preamble.tex`). Never define inline badges with `\newtcbox`, which leaks LTR direction into Arabic paragraphs.
- **PDF Bookmark Safety (`\texorpdfstring`):** Whenever math mode (`$N \times N$`, `$/$`, `$\%$`, `$=$`, `$1$`) appears inside `\chapter`, `\section`, `\subsection`, or `ideaCard[...]` titles, wrap the math expression in `\texorpdfstring{$N \times N$}{N x N}` so `hyperref` generates clean PDF bookmarks without `removing 'math shift'` warnings.

### 9.6. Book Tables: Proportional Widths, Given-vs-Output Visual System & `\tablekeep`
1. **Proportional Column Sizing:** Distribute column widths according to actual text length — keep narrow columns (`1.2cm`–`2.2cm` or `0.12\textwidth`–`0.20\textwidth`) for short tokens, types, indices, or boolean results, giving the generous width to explanation or code columns.
2. **Mandatory Visual Distinction Between Given/Input and Computed/Output Columns:**
   In every table that maps **Givens / Inputs / Prompts / Conditions** (on the right in RTL) to **Computed Values / Outputs / Meanings / Target Code** (on the left in RTL) — including truth tables, expression-evaluation tables, trace tables, prompt-to-template tables, and concept-comparison tables — use the two-tone colour + B&W-print-safe system in [`common_preamble.tex`](file:///c:/dev/workspace/school_workspace/scripts/common_preamble.tex):

   | Macro / Column | Role | Visual Appearance (Color & B&W Safe) |
   | :--- | :--- | :--- |
   | `G{w}` / `g{w}` / `e{w}` | Given/Input column (centered / RTL right / LTR left) | Subtle cool tint (`bookincellbg`) |
   | `I` | Primary vertical divider between Given and Output | Thick `2.0pt` dark Oxford-navy rule |
   | `J` | Secondary divider (intermediate trace $\rightarrow$ final output) | Medium `1.2pt` warm bronze rule |
   | `O{w}` / `o{w}` | Computed/Result/Output column (centered / RTL right) | Soft warm ivory tint (`bookoutcellbg`) |
   | `U{w}` / `u{w}` | Blank student write-in Output cell (exercises) | Pure white background for handwriting |
   | `p{w}` (under `\outHead`) | Cell containing a `pycell` `minted` code block | Clean code cell without background clash |
   | `\inHead{...}` | Header cell for Given/Input columns | Cool blue header bar (`bookinheadbg`) |
   | `\stepHead{...}` | Header cell for intermediate trace columns | Neutral light-slate bar (`bookstepheadbg`) |
   | `\outHead{...}` | Header cell for Computed/Output columns | Warm amber-gold bar (`bookoutheadbg`) |
   | `\inCode{...}` / `\inBool{...}` | Inline code/bool inside a Given cell | `Consolas` Regular in dark slate |
   | `\outCode{...}` / `\resVal{...}` | Inline code/value inside an Output cell | `Consolas` **Bold** / bold warm bronze |
   | `\resTrue` / `\resFalse` | Computed boolean result inside an Output cell | `Consolas` **Bold** emerald / crimson |

   - For multi-column truth tables or trace tables, include a **two-tier group super-header** (`\multicolumn{2}{|cI}{\inHead{المعطيات}} & \multicolumn{3}{c|}{\outHead{النتائج المحسوبة}} \\ \hline`) above the column names.
   - **When to keep neutral white columns:** Only when columns are symmetric peers with no Given$\rightarrow$Output direction (e.g., a trilingual Arabic–Hebrew–English glossary, side-by-side `المقطع (أ)` vs. `المقطع (ب)` code comparison, class specification tables in exercises, or 1D/2D array cell diagrams).
3. **Preventing Orphan Table Headers (`\tablekeep{n}` & `\endhead`):**
   - End the header block of every `longtable` with `\endhead` so multi-page tables repeat their header automatically.
   - Place `\tablekeep{n}` (e.g. `\tablekeep{10}`) immediately before `{\renewcommand{\arraystretch}{...}\begin{longtable}...` so TeX moves the table to the next page if fewer than `n` lines remain, preventing an orphan header row at the bottom of a page.

### 9.7. Unit-Keeping Pagination (`\filbreak`) & Mandatory Page-Layout Inspection
- **Liberal `\filbreak` Between Cohesive Units:** Place `\filbreak` after every `\item` (outside `\fi`), between consecutive callout boxes, and before standalone tables or TikZ diagrams so related units stay together on one page.
- **CRITICAL Rule — Put `\filbreak` Before Tall Boxes (`>18` lines) That Follow Subsection Prose:**
  In books, the shared style (`common_preamble.tex`) automatically injects `\filbreak\bookkeepwithnext{5.5\baselineskip}` before `\subsection` (worksheets and lesson notes get only a small keep, so write `\filbreak` there yourself). If a `\subsection` starts with a 5–10 line paragraph or list followed immediately by a 25–35 line `ideaCard` or `boxCode` *without* `\filbreak` between the prose and the tall box, TeX glues all 35–45 lines into one indivisible block—pushing the entire `\subsection` to the next page and leaving the previous page 75%–85% empty!
  - **Do:** put `\filbreak` right before the tall `ideaCard` / `boxCode` whenever there are already $\ge 4$ lines of introductory text/bullets after `\subsection{...}`.
  - **Do NOT:** put `\filbreak` immediately after `\subsection{...}` with zero text in between (that would defeat orphan-heading protection!).
- **Mandatory Post-Build PDF & Log Inspection:** Before finishing edits to any book chapter or appendix, check:
  1. `.log` files have **zero** lines starting with `!` and **zero** `Reference ... undefined` warnings.
  2. Compiled PDFs (both `<subject>_book*.pdf` and standalone `chXX*.pdf` / `appX*.pdf`) contain **zero** `??` strings.
  3. No short/medium code block splits across two pages, no `longtable` header sits orphaned at a page bottom, and no mid-section page is left awkwardly $<40\%$ full due to glued tall boxes or redundant `\clearpage` commands after a short `chapterGoals` box.

### 9.8. Three-Appendix Book Architecture
Maintain clear separation of concerns across book appendices (no duplicated template code across appendices):
1. **Appendix A (`appA-bagrut_reference.tex` — الدليل المرجعي الرسمي ليوم امتحان البجروت):** Official exam-day reference: the 4 prompt verbs (`تستقبل`, `تتلقى`, `تطبع`, `تعيد`) & method/class kinds, allowed standard library methods/properties table, official Trilingual Terminology Glossary (Arabic – Hebrew – English), and pre-submission checklist (points to Appendix B for code templates instead of duplicating them).
2. **Appendix B (`appB-exam_sheets.tex` — أوراق القوالب السريعة للامتحان المفتوح):** Rapid open-book lookup packet: Sheet 1 starts right below `chapterGoals` on Appendix B's opening page and maps **exam question trigger-phrases** (`«كم مرّة»`, `«هل كلّ»`, `«مصفوفة جديدة تحوي فقط...»`) to the exact template & sheet number; Sheets 2..$N-1$ (each preceded by `\clearpage`) present concise `المطلوب في السؤال | القالب البرمجي` tables per topic; the final sheet covers **trace-table rules & rapid bug-hunting checks**. Compiles both inside the master book and standalone as a thin printable exam packet.
3. **Appendix C (`appC-enrichment_*.tex` — ملحق الإثراء):** Houses substantial syllabus/CampusIL algorithmic enrichments outside standard Bagrut questions (e.g., Binary Search, Selection Sort, Insertion Sort), written with the exact same 5-station chapter voice (`chapterGoals`, `gameHook`, `ideaCard[...]`, Given/Output trace tables, `chapterSummary`, `أسئلة تأسيسية`, and coding exercises with `\ifwithsols` solutions).

---

## 10. Git Workflow & Cleanup After a Merge

Once a PR/branch is merged, delete its branch on GitHub **and** locally, and delete its worktree if there is one:

1. **Check that it is really merged:** the PR state is `MERGED`, and after `git fetch --prune`, both `git log origin/main..<branch>` and `git log origin/main..origin/<branch>` are empty (nobody added commits after the merge, here or on GitHub; the second one is not needed if GitHub already deleted the branch).
2. **Switch the main folder to `main` and update it:** `git switch main`, then `git pull --ff-only`.
3. **Remove the worktree, if there is one** (`git worktree list` shows it): `git worktree remove <path>`. This must come before deleting the local branch.
4. **Delete the branch:** `git push --force-with-lease=<branch>:<last commit that was checked> origin --delete <branch>`, which refuses if somebody pushed in the meantime (skip it if GitHub already deleted the branch), then `git branch -d <branch>`.

- Never force the cleanup (`git branch -D`, `git worktree remove --force`). If Git refuses, there is work that was not merged or committed: stop and ask.
- Do not delete branches that were not merged, including those of closed PRs, unless the instructor asks for it.
