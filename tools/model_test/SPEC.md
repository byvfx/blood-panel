# twins

Write `twins`, a command-line program in Blood that finds files with the same content.

```
twins [--min-size N] FOLDER...
```

## What it does

- It looks at every file in the given folders and their subfolders, hidden ones too. At least one folder is required.
- Files smaller than N bytes are left out. N is a whole number, 0 or more, and is 1 if not given, so empty files are left
  out unless N is 0. Both `--min-size 10` and `--min-size=10` work, before or after the folders.
- Two or more files with exactly the same bytes form a group. Names and dates don't matter.
- It doesn't go into links to folders (symbolic links and junctions), so a link that points back up can't trap it.
- A file reached twice counts once, under the first FOLDER that reaches it. That happens when folders overlap or repeat,
  also when they are spelled differently, such as `a` and `./a/../a`.
- It never changes, creates or deletes anything.

What to do with hard links and links to files is up to you.

## Output

One JSON object on one line on standard output, in UTF-8:

```json
{"schema":"twins/1","clean":false,"checked":7,"wasted":2048,"groups":[{"size":1024,"paths":["pics/a.png","pics/old/a.png","pics/z.png"]}]}
```

- `clean`: true if there are no groups.
- `checked`: how many files were looked at, without the ones left out for their size.
- `wasted`: the bytes you would free by keeping one file of each group. For one group that is size × (files − 1).
- `groups`: the group that wastes the most first. If two waste the same, the one whose first path sorts first.
- `paths`: sorted by their UTF-8 bytes. A path is the FOLDER as it was typed, without slashes at its end, then `/`, then
  the rest. It always uses `/`, never `\`: `twins C:\pics\` gives `C:/pics/a.png`, and `twins .` gives `./a.png`.

## Exit codes

- 0: no groups. 1: there are groups. Both print the JSON.
- 2: it could not check. That means wrong usage (no folder, an unknown option, a bad N), a FOLDER that doesn't exist or
  isn't a folder, or a file or folder that it needed to read and couldn't. It prints a message on standard error and
  nothing on standard output.
- `twins --help` prints help that mentions `--min-size` on standard output, and exits with 0.

## Limits

- It must work on Windows 11, with any file name Windows allows, such as `猫 & 🐱.txt`, and with paths longer than 260
  characters.
- Files can be large. It must stay under 150 MB of memory, whatever their size.
- 5,000 small files must take less than 20 seconds. That is for files Windows has seen before: its virus scanner makes the
  first read of new files slow for every program.
