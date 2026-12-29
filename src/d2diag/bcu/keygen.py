"""Valeo BCU seed→key for SecurityAccess (`27 01` / `27 02`) — **candidate; rejected by our BCU in every byte order (T-32, 2026-12-29)**.

The algorithm is VittC's closed-form model from D2Lens (GPL-3.0-only),
https://github.com/VittC/d2lens — `src/bcu_keygen.h` and `docs/BCU_SEED_KEY.md`. This is a
Python port of that description and code, used with thanks; GPL-3.0 code may be combined with
this project's AGPL-3.0. The author reports it working on his BCU (issue on this repo,
2026-12). On ours it was rejected with `7F 27 83` (T-32).

Numeric only: no I/O, no session handling. Byte order on the wire is the caller's choice
(`seed_from_wire` / `key_to_wire`); D2Lens defaults to high byte first for both.
"""
from __future__ import annotations

_EVEN_SMALL = (0xAA77, 0xE8F7, 0xDE8E, 0x62A2, 0x66EE, 0x9017, 0xC6BA)
_EVEN_LINEAR = (0xFEFD, 0xA850, 0xFAF5, 0xA040, 0xEAD5)


def _rotl16(x: int, n: int) -> int:
    n &= 15
    return x if n == 0 else ((x << n) | (x >> (16 - n))) & 0xFFFF


def _accumulate(start: int, rounds: int) -> int:
    """XOR of start, ROL2(start), … (bit 8 masked out of each term), stopping after the first
    term with bit 15 set, at most `rounds` terms."""
    acc, t = 0, start
    for _ in range(rounds):
        acc ^= t & 0xFEFF
        if t & 0x8000:
            break
        t = _rotl16(t, 2)
    return acc


def bcu_key(seed: int) -> int:
    """16-bit key for a 16-bit seed (numeric values, byte order not involved)."""
    seed &= 0xFFFF
    if seed in (0x6BBE, 0x6BBF):
        return 0xFFFF
    if seed in (0xFFBF, 0xFFFF):
        return 0xCCF5
    u = seed & 0x3F
    n = u >> 1
    v = (seed >> 7) & 0xFF
    if n < 7:
        key = _EVEN_SMALL[n]
    else:
        key = 0x145F
        for i, mask in enumerate(_EVEN_LINEAR):
            if n & (1 << i):
                key ^= mask
    if u & 1:
        key ^= _accumulate(0x0204, n)
    for i in range(8):
        if v & (1 << i):
            key ^= _accumulate(_rotl16(0x0201, i), n)
    if (seed & 0x40) and u >= 2 and 54 <= (seed >> 7) <= 387:
        key ^= 0x8000
    return key


def seed_from_wire(two: bytes, swap: bool = False) -> int:
    """The two seed bytes after `67 01` as a number: high byte first unless `swap`."""
    hi, lo = (two[1], two[0]) if swap else (two[0], two[1])
    return hi << 8 | lo


def key_to_wire(key: int, swap: bool = False) -> bytes:
    """The two key bytes to send after `27 02`: high byte first unless `swap`."""
    hi, lo = key >> 8 & 0xFF, key & 0xFF
    return bytes([lo, hi]) if swap else bytes([hi, lo])
