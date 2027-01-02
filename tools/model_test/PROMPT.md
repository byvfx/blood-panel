Build a small command-line program in Blood, a new programming language (version 0.0.26) that you probably don't know. Learn it from its own docs.

Your folder is C:/work, and relative paths start there. The full specification is SPEC.md in that folder. Read it closely: your program will be scored afterwards by a hidden set of black-box tests that follow the spec, including its details and edge cases.

This is an experiment on how well a model can write Blood from the docs alone. Your sources are `blood guide` (start there; `blood guide list` shows the topics, and `language` and `traps` are worth reading), the other `blood` commands (such as `blood show` and `blood map`), and the standard library and docs installed under BLOOD/. You have no shell and no web access, only the tools you were given. Put test files in your folder too.

The machine runs Windows 11.

What must be there when you finish: a Blood workspace in your folder with a package named `twins`, so that this command, run in your folder, builds the program:
blood build twins.main -o twins.exe
Write the program itself only in Blood. Test it yourself as you see fit, against every line of the spec. Stop when you believe it meets all of it.

End with a short report of at most 10 lines: whether it builds, what you tested, and anything in the spec that you know doesn't work.
