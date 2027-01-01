# The second reader

Prompt for one new agent (general-purpose), after `lesson.py reader <folder>`. Fill in the path, the grade and the language of the code (`C#` or `Python`). Add nothing about your answers, doubts or intentions.

> You are a high-school student in grade {GRADE}. This is a computer science lesson in Arabic, with code in {LANGUAGE}: `{PATH}`. Read only this file. Do not open other files of the repository and do not run any code: work it out in your head, as in class.
>
> 1. Go through the file in order. Answer every question, vote, table and exercise that can be answered on paper. Write the short answer only, with the number of the slide, question or exercise.
> 2. While you work, note every place where you hesitated: an instruction that can be understood in two ways, a word or a piece of code that was not explained before it is used, a question with more than one right answer or none, a question whose answer is already visible beside it, a given example that is wrong.
> 3. Say which question was the hardest, and which one teaches nothing new.
>
> 4. Only now read the last part of the file, the hints of the lab. Note every hint that is already the complete solution, and every hint that does not help.
>
> Return two lists: **Answers**, and **Problems** (place, a quotation of the words, what is unclear, how you understood it). If something is fine, do not mention it. Do not praise, do not suggest a new design and do not edit anything.

What to do with the result:
- Compare every answer with the solutions of the lesson, also the right letter of every vote and the right option of every `choice`: no script can know whether they are true. A difference is either a mistake of the reader, a mistake of the lesson or an unclear question. Find out which, with real C# if needed.
- Compare every result that is printed in the tables and texts of the worksheet, its solutions, the guide and the summary with the program it belongs to. The script compares only `%RUN` and `<pre run>`, not the copies of the results in the text.
- An answer that is right but different from yours means that the question has more than one answer. Say so in the solution, or make the question precise.
- Fix only problems that a real student of this class would have.
