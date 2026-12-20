"""SLABS fault code decoding.

The fault memory is read as a **16-byte bit-per-fault block** (same technique as the Td5's
`21 3B`), via two identifiers:
  - ``21 11`` = **logged** faults
  - ``21 47`` = **current** faults

A set bit at (byte offset, bit) = one fault. The mapping (byte,bit) → reference tool
fault number/text is partly known: confirmed **anchor points** come from the sniffed
session 2026-08-07 where `21 11` had exactly two bits set that corresponded to
the baseline's two faults (`020` + `027`), and were cleared to zero after clear. The other bits
are decoded generically until more anchor points are obtained (e.g. via "provoke a known fault").
The full number→text list is in ``references/slabs_fault_codes.md``.
"""
from __future__ import annotations

FAULT_BLOCK_LEN = 16
# A Defender Td5 Wabco unit at 0x29 returns 12-byte 21 47 / 21 11 blocks (GitHub issue #6,
# 2026-12-19), so anything shorter than that is a broken read, not a short block.
MIN_FAULT_BLOCK_LEN = 12

# Confirmed (byte offset, bit) → (reference tool number, text). Sniff 2026-08-07:
# 21 11 = `00 00 00 10 00 00 00 00 00 00 10 00 00 00 00 00` = faults 020 + 027.
SLABS_FAULT_BITS: "dict[tuple[int, int], tuple[str, str]]" = {
    (3, 4): ("020", "right front wheel speed sensor — output too low"),
    (10, 4): ("027", "shuttle valve switch — electrical failure"),
    # Sensor electrical failures, one bit per wheel in the module's sensor index order (FR, RL,
    # FL, RR, the same as 21 50). Found by unplugging one sensor at a time and diffing the block
    # (1999/2000 D2 V8, GitHub issue #3, 2026-11-25). The numbers are RSW Solutions'. The
    # reference tool's own numbers for these have not been seen, and its 020 is RSW's 044, so the
    # two schemes differ (references/slabs_fault_codes.md).
    (5, 4): ("064", "front right wheel speed sensor — electrical failure"),
    (5, 5): ("065", "rear left wheel speed sensor — electrical failure"),
    (5, 6): ("066", "front left wheel speed sensor — electrical failure"),
    (5, 7): ("067", "rear right wheel speed sensor — electrical failure"),
}


def decode_fault_block(block: bytes) -> "list[str]":
    """Decode a 16-byte SLABS fault block into a list of fault texts.

    Known bits yield ``"<nr>: <text>"``; unknown ones yield ``"unknown (byte i, bit b)"``.
    """
    faults: "list[str]" = []
    for i, byte in enumerate(block[:FAULT_BLOCK_LEN]):
        for b in range(8):
            if byte & (1 << b):
                known = SLABS_FAULT_BITS.get((i, b))
                if known:
                    faults.append(f"{known[0]}: {known[1]}")
                else:
                    faults.append(f"unknown (byte {i}, bit {b})")
    return faults
