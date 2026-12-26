# Software and inspiration

The decision gate is a small local implementation of the numeric precondition
used by [WAGF](https://github.com/WenyuChiou/WAGF), compared against its
RuleCondition implementation in broker/governance/rule_types.py, Git blob
`a7ff92e10306815139a73daed34d7f4b1fe445f9`. The simulation handles retry,
limits and record keeping here. The complete WAGF package is not installed.

## WAGF

MIT License

Copyright (c) 2024-2026 Wenyu Chiou, Lehigh University

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Runtime and optional checks

The playable HTML uses browser APIs and the project's JavaScript. The local
commands use the [Python standard library](https://docs.python.org/3/license.html),
including its [SQLite](https://sqlite.org/copyright.html) interface. The
project ships neither an interpreter nor a database engine.

The optional browser checks and the artwork tools use
[Playwright for Python](https://github.com/microsoft/playwright-python/blob/main/LICENSE)
(Apache-2.0) and installed browsers. The hosted workflows use GitHub's
[checkout](https://github.com/actions/checkout/blob/main/LICENSE),
[setup-python](https://github.com/actions/setup-python/blob/main/LICENSE)
and [upload-artifact](https://github.com/actions/upload-artifact/blob/main/LICENSE)
actions (MIT). These development tools are not included in the game.
See [data and artwork notices](DATA_LICENSES.md) for terrain, coastline and fonts.
