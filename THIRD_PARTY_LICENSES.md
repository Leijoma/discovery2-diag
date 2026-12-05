# Third-party licenses and sources

## This project before 2026-12-05 (MIT), and MIT contributions

Up to and including commit `701a08e` (2026-12-05) this project was released under the MIT
license below. Copies obtained under those terms keep them. From the next commit on, the code
is AGPL-3.0-or-later ([LICENSE](LICENSE)) and the data and documentation are CC BY-SA 4.0
([LICENSE-DATA](LICENSE-DATA)); see "License" in the README for which is which.

Code contributed under MIT before the switch stays under MIT and keeps this notice. That
includes Jake Hopkins' Windows support (PR #4, 2026-11-23) and James Wright's
tolerant-reply fix (`d292e0b`, from openostler/ostler-pack-lr-d2 `d1d227e`, 2026-10-04):

> MIT License
>
> Copyright (c) 2026 Leijoma and the discovery2-diag contributors
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

## td5keygen — SecurityAccess seed→key

`src/d2diag/td5/keygen.py` is a Python port of the algorithm in
[pajacobson/td5keygen](https://github.com/pajacobson/td5keygen).

> BSD 2-Clause License
>
> Copyright (c) 2017, paul@discotd5.com
> Python-variant (keytool.py): Copyright (c) 2017, xabiergarmendia@gmail.com
> All rights reserved.
>
> Redistribution and use in source and binary forms, with or without
> modification, are permitted provided that the following conditions are met:
>
> 1. Redistributions of source code must retain the above copyright notice, this
>    list of conditions and the following disclaimer.
> 2. Redistributions in binary form must reproduce the above copyright notice,
>    this list of conditions and the following disclaimer in the documentation
>    and/or other materials provided with the distribution.
>
> THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
> ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
> WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
> DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR
> ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
> (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
> LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
> ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
> (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
> SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

## Ekaitza_Itzali — protocol reference (no code used)

[EA2EGA/Ekaitza_Itzali](https://github.com/EA2EGA/Ekaitza_Itzali) has been used as a
**reference for protocol facts** (frame format, ECU addresses, init sequence,
identifiers + scaling, plus the fault-code map for `21 3B` — offset/bitmask →
fault text, which are facts about the ECU's diagnostics). No source code from there is
copied — the repo has no license, so only non-protectable facts about the protocol have been used.
The init/session/security/fault-code sequences are moreover verified against the repo's
sniff logs (`Sniffing/*.log`). Credits in that project go to OffTrack
(ECU disassembly) and Luca72 (Arduino reference).

The Td5 fault-code map (`21 3B`) is additionally **cross-validated against a public,
community-spread list of Td5 fault codes** — same names on the same offset/bit,
which also yielded the more precise status distinction Logged Low / Logged High /
Current. Only factual data (offset/bit → fault text) has been used.

## BinOwl_Td5Gauge — protocol reference (GPL-3.0, no code used)

[k0sci3j/BinOwl_Td5Gauge](https://github.com/k0sci3j/BinOwl_Td5Gauge) — an ESP32 Td5
gauge, **GPL-3.0**. Reviewed 2026-08-25 as a **reference for protocol facts only**
(LID -> field offsets and scalings, frame lengths, init/keepalive sequence); see
`references/td5_externa_fynd.md`. Under the earlier MIT license no code from there could be used. Since the switch to
AGPL-3.0-or-later, GPL-3.0 code can be combined (GPL-3.0 §13 / AGPL-3.0 §13) with its notice
kept. So far only non-protectable facts about the ECU protocol are used, each verified against
our own captures.

## muki01/OBD2_K-line_Reader — K-line reference (MIT snapshot; upstream now GPL-3.0)

[muki01/OBD2_K-line_Reader](https://github.com/muki01/OBD2_K-line_Reader) is OBD2 K-line
scan-tool firmware (ISO 9141 / ISO 14230) for Arduino/ESP32 by Muksin Muksin. It was **MIT up to
upstream `91ae045` (2026-09-30)** and has been **GPL-3.0 since `aef63b4` (2026-10-02)**,
checked against the upstream history 2026-12-05. The copy in
`references/muki01_OBD2_K-line_Reader/` (Basic_Code + Schematics) is byte-identical to upstream
`a1946a7` (2025-09-24, MIT), apart from a trailing newline, and keeps that notice:

> MIT License
>
> Copyright (c) 2023 Muksin Muksin

(full MIT text: `references/muki01_OBD2_K-line_Reader/LICENSE`). Since this project is
AGPL-3.0-or-later, newer GPL-3.0 upstream code may also be combined with it (GPL-3.0 §13 and
AGPL-3.0 §13), under GPL-3.0's terms for those parts. The PlatformIO library "muki01/OBD2 K-Line"
is a different project.

## Astryx — UI theme tokens (dashboard visual design)

The web dashboard's neutral colour/spacing tokens are adapted from
[facebook/astryx](https://astryx.atmeta.com/) (`packages/themes/neutral`), Meta's
open-source design system, **MIT-licensed**. Only the theme token *values* (colours,
radii, spacing) are used, inlined as CSS custom properties in `dashboard_v2.html` and
kept in `ui/astryx-theme.css`.

> MIT License
>
> Copyright (c) Meta Platforms, Inc. and affiliates.
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of
> this software and associated documentation files (the "Software"), to deal in the
> Software without restriction, including without limitation the rights to use, copy,
> modify, merge, publish, distribute, sublicense, and/or sell copies of the Software,
> and to permit persons to whom the Software is furnished to do so, subject to the
> following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
> INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
> PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT
> HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
> CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE
> OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

The Figtree font is loaded from Google Fonts (SIL Open Font License).
