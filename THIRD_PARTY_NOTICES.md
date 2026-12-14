# Third-party notices

CONSENSUS itself is under the PolyForm Noncommercial License 1.0.0 (see
[LICENSE.md](LICENSE.md)). Parts of the MAGI look on the LIVE DELIBERATION board
are adapted from two projects under the MIT License, and the MAGI themes use
three fonts under the SIL Open Font License. Their notices follow, as those
licenses ask.

## EVA-UI (Evangelion UI)

- Author: Soham Waychal, <https://www.ff.bio/ui/evangelion>
- Used in CONSENSUS 10.27.0, in `ui/components/activity_clock.py` and
  `ui/components/deliberation_board.py`, and in 10.28.0 in
  `ui/components/magi_look.py` and `ui/components/magi_tones.py`:
  - the bevelled seven-segment digits from `seven-seg.tsx`
  - the countdown and Original-theme colours (countdown red `#ff2218` on
    `#4c1412`, amber `#f08724`, mint `#5ee39b`, alert `#e31c18`, blue
    `#4c96ff`)
  - the 500 ms beat and the alarm and sync blinks, with at most three flashes a second
  - the glow (amber `0 0 12px` at 42%, red `0 0 14px` at 55%) (10.28.0; the
    vignette and grain used from 10.28.0 were removed in 10.28.4 and 10.28.6)
  - the shape of the short sound cues: quiet, under 200 ms, rising to confirm
    and falling to warn (10.28.0; the sounds are made locally)
- Used in CONSENSUS 10.31.0 on the EVA and NERV themes, redrawn with Flet's
  canvas from EVA-UI's components and styles:
  - the whole Active Time Remaining countdown (tempo lamps, internal and external
    power, main energy supply plate, stripes) in `ui/components/magi_countdown.py`
  - the synchronization block, phase plot, status plate and waveform tubes in
    `ui/components/magi_sync.py`
  - the synapse connectors (`connectors.tsx`: geometry, columns, codes and
    colours) in `ui/components/magi_connectors.py`
  - the alert flash (`alert-flash.tsx`, `evangelion-alert-flash.css`: three
    looks, proportions and timings) in `ui/components/magi_alert_flash.py`
  - the switch, progress bar (`progress.tsx`, `evangelion-meter.css`) and the
    Original line chart (`line-chart.tsx` and the chart styles) in
    `ui/components/magi_parts.py`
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
  three flashes a second; and, in 10.28.0 in `ui/components/magi_tones.py`, the
  selector's pitch (1706.35 Hz) and quiet level for the lock-on beep; and, in
  10.30.0 in `ui/components/deliberation_board.py`, the repair state: red blocks
  spreading over a core and the 修復作業中 (REPAIR) plate, after its "virus".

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

## Fonts (SIL Open Font License 1.1)

The MAGI themes ("eva", "nerv") use three fonts from Google Fonts
(<https://github.com/google/fonts>), kept in `static/fonts/` with their license
files, since CONSENSUS 10.28.0:

- **Shippori Mincho B1 ExtraBold**: Copyright 2021 The Shippori Mincho Project
  Authors (<https://github.com/fontdasu/ShipporiMincho>). Changed for
  CONSENSUS: cut down to the characters the interface uses and squeezed to 76%
  of its width by `tools/build_magi_fonts.py`, and therefore renamed
  "CONSENSUS MAGI Mincho" (`static/fonts/ConsensusMagiMincho.ttf`).
- **Barlow Condensed** SemiBold and Bold: Copyright 2017 The Barlow Project
  Authors (<https://github.com/jpt/barlow>). Unchanged.
- **League Gothic**: Copyright 2010 The League Gothic Project Authors
  (<https://github.com/theleagueof/league-gothic>). Unchanged.

The license, the same for all three:

```text
This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
https://scripts.sil.org/OFL


-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded, 
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.
```

Neon Genesis Evangelion, NERV and MAGI belong to their owners. CONSENSUS is an
independent hobby project with no connection to them.
