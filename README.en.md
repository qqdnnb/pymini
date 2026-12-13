# pymini

A Python interpreter written from scratch **in Python**: hand-written lexer, parser,
bytecode compiler and a stack VM. It does not use the host's `ast` / `compile` / `exec`
to implement the language.

The goal is not to replace CPython, but to make the everyday Python you actually write
run: variables, control flow, functions, classes, exceptions, generators, comprehensions,
f-strings, imports, a usable stdlib subset, file I/O and a REPL.

## Quick start

```bash
./pm -c "print(1 + 2 * 3)"        # run a snippet
./pm examples/primes_sieve.py     # run a file
./pm                              # interactive REPL (Ctrl-D to exit)
./pm -m itertools                 # run a module as a script
./pm --highlight FILE --color     # print colourised source
./pm --dis FILE                   # disassemble to bytecode
./pm lsp                          # minimal LSP server (diagnostics/completion/hover)
./pm test                         # unit tests + differential tests vs python3
```

Install as a package too:

```bash
pip install .    # provides the `pymini` command
```

## What works

- Values: int / float / complex / str / bytes / bytearray / True / False / None
- Containers: list, tuple, dict, set; indexing, slicing (negative steps too), unpacking, `*` spread
- Control flow: if/elif/else, while/else, for/else, break/continue, `match/case` (guards, `as`, or-patterns, class/mapping/sequence patterns)
- Functions: defaults, `*args`, `**kwargs`, keyword calls, recursion, lambda, closures, `global`/`nonlocal`
- Classes: single & multiple inheritance (C3 MRO), `super()`, `__slots__`, a simplified metaclass,
  `@property` / `@staticmethod` / `@classmethod`, decorators, operator overloading
- Exceptions: try/except/else/finally, `raise` (class/instance/bare), `raise ... from`,
  `__cause__` / `__context__`, `assert`, builtin exception hierarchy, tracebacks
- Generators: `yield`, `yield from`, `next()` / `send()` / `throw()` / `close()`, generator expressions
- Comprehensions: list / set / dict / generator, multiple `for` and `if`
- f-strings: expressions, `!r` / `!s`, format specs, dynamic widths (`f"{x:>{width}}"`), `{x=}`
- Modules: `import`, `from ... import`, `import *`, relative imports, packages, `sys.path`, caching, `./pm -m`
- Stdlib subset: `sys math os time random json re collections string datetime pathlib csv argparse
  statistics fractions io`; `itertools` and `functools`
  are written in pymini itself; host modules loaded by Pyodide (e.g. `numpy`) can be imported too
- Files: text and binary `open()`, `with`, line iteration
- REPL: result repr, `_`, multi-line input, history

## Android app

Download: <https://github.com/qqdnnb/pymini/releases/latest>

A fully offline mobile IDE built on top of the interpreter:

- file tree, multiple tabs, auto-save/resume
- CodeMirror editing: Highlighting, bracket matching, folding, Tab completion (names, attributes,
  snippets), signature hints, Ctrl-click go-to-definition, search/replace, formatting, multi-cursor
- live diagnostics in the gutter plus a problems panel; an outline panel
- step-based run with live console output, stop support (opt-in Worker mode can interrupt long loops)
- interactive REPL, library manager (`pyodide.loadPackage`), project zip import/export, output export
- device file browser (needs "All files access"), diagnostics export, UI scaling, ARIA labels
- two mobile layouts: page-per-screen (default) or editor + left/right drawers (CodeForge style)
- spring animations everywhere: characters pop as you type, deletions swipe away, row flashes,
  ripples, dialogs, toasts and drawers; respects `prefers-reduced-motion`

Build it yourself: `cd android && ./fetch_assets.sh && ./build.sh` (needs JDK 17+, Android SDK 33
platform, and an `r8` jar; no Gradle).

## Known differences

- No `async`/`await`, no C extensions, no real threads, no `.pyc`
- Metaclass support is simplified (it does not require inheriting `type`)
- `yield from` still returns `None`; no `memoryview`
- Stdlib is a subset; parts are host adapters
- Tracebacks omit CPython's `^^^^` markers
- Chain comparisons evaluate all comparands (no short-circuit)
- Android app: `open()` writes to Pyodide's in-memory FS, no pip, no subprocesses

See [docs/SPEC.md](docs/SPEC.md) for the full feature matrix.

## Tests

```bash
./pm test
python3 -m unittest discover -s tests
```

Differential tests run the same code through pymini and `python3` and compare stdout, stderr and
exit codes. `tests/corpus/` holds small but realistic programs; `tests/js/` checks the frontend
workspace model. The Android build is not covered by automated tests (no emulator here).

## Architecture

source → lexer → parser → bytecode compiler → stack VM. Functions and generators share `Frame`
objects; closures are frame chains; exceptions unwind a per-frame block stack; `with` and
`try/finally` are lowered into jumps at compile time.
