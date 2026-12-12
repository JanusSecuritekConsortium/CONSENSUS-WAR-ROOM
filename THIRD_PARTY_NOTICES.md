# Third-party notices

CONSENSUS itself is under the PolyForm Noncommercial License 1.0.0 (see
[LICENSE.md](LICENSE.md)). Parts of the MAGI look on the LIVE DELIBERATION board
are adapted from two projects under the MIT License. Their notices follow, as
that license asks.

## EVA-UI (Evangelion UI)

- Author: Soham Waychal, <https://www.ff.bio/ui/evangelion>
- Used in CONSENSUS 10.27.0, in `ui/components/activity_clock.py` and
  `ui/components/deliberation_board.py`:
  - the bevelled seven-segment digits from `seven-seg.tsx`
  - the countdown and Original-theme colours (countdown red `#ff2218` on
    `#4c1412`, amber `#f08724`, mint `#5ee39b`, alert `#e31c18`, blue
    `#4c96ff`)
  - the 500 ms beat and the alarm and sync blinks, with at most three flashes a second
- EVA-UI's site states: "Evangelion UI is released under the MIT License." It
  names no copyright holder, so the notice below credits the project and its author.

```text
MIT License

Copyright (c) EVA-UI (Evangelion UI), Soham Waychal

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
```

## magi

- Author: gonzalo, <https://github.com/gonzalo-/magi>
- Used in CONSENSUS 10.27.0, in `ui/components/deliberation_board.py`: the
  timing of the cores' flicker while they compute (lit 70 to 260 ms, dark 50 to
  230 ms, measured from the original video), lengthened where needed to keep to
  three flashes a second.

```text
MIT License

Copyright (c) 2026 gonzalo@x61.sh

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
```

Neon Genesis Evangelion, NERV and MAGI belong to their owners. CONSENSUS is an
independent hobby project with no connection to them.
