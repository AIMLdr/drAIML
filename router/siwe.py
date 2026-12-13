# SPDX-License-Identifier: MIT
"""Sign-In with Ethereum for the drAIML.dmind router, standard library only.

keccak-256 (Ethereum's, not SHA3-256), secp256k1 public-key recovery, EIP-191 personal_sign, EIP-55 addresses and
an EIP-4361 message parser — enough to learn which wallet signed a login, offline, with no dependencies. Recovery
costs a few tens of milliseconds of CPU, once per sign-in.
"""
from __future__ import annotations

import re

# ── keccak-256 ───────────────────────────────────────────────────────────────────────────────────────────────────
_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000, 0x000000000000808B,
       0x0000000080000001, 0x8000000080008081, 0x8000000000008009, 0x000000000000008A, 0x0000000000000088,
       0x0000000080008009, 0x000000008000000A, 0x000000008000808B, 0x800000000000008B, 0x8000000000008089,
       0x8000000000008003, 0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
       0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61], [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]
_M = (1 << 64) - 1


def _rol(x, n):
    return ((x << n) | (x >> (64 - n))) & _M if n else x


def _f(a):
    for rc in _RC:
        c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol(c[(x + 1) % 5], 1) for x in range(5)]
        a = [[a[x][y] ^ d[x] for y in range(5)] for x in range(5)]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = _rol(a[x][y], _ROT[x][y])
        a = [[b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y]) for y in range(5)] for x in range(5)]
        a[0][0] ^= rc
    return a


def keccak256(data: bytes) -> bytes:
    rate = 136
    q = rate - len(data) % rate
    p = bytearray(data) + (b"\x81" if q == 1 else b"\x01" + b"\x00" * (q - 2) + b"\x80")
    a = [[0] * 5 for _ in range(5)]
    for off in range(0, len(p), rate):
        blk = p[off:off + rate]
        for i in range(rate // 8):
            x, y = i % 5, i // 5
            a[x][y] ^= int.from_bytes(blk[8 * i:8 * i + 8], "little")
        a = _f(a)
    out = b""
    for i in range(4):
        out += a[i % 5][i // 5].to_bytes(8, "little")
    return out


# ── secp256k1 recovery ───────────────────────────────────────────────────────────────────────────────────────────
_P = 2**256 - 2**32 - 977
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
      0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _add(p, q):
    if p is None:
        return q
    if q is None:
        return p
    if p[0] == q[0] and (p[1] + q[1]) % _P == 0:
        return None
    if p == q:
        lam = 3 * p[0] * p[0] * pow(2 * p[1], -1, _P) % _P
    else:
        lam = (q[1] - p[1]) * pow(q[0] - p[0], -1, _P) % _P
    x = (lam * lam - p[0] - q[0]) % _P
    return x, (lam * (p[0] - x) - p[1]) % _P


def _mul(k, p):
    r = None
    while k:
        if k & 1:
            r = _add(r, p)
        p = _add(p, p)
        k >>= 1
    return r


def recover(msg_hash: bytes, sig: bytes) -> bytes:
    """The 64-byte public key (x‖y) that signed msg_hash, from a 65-byte r‖s‖v signature."""
    if len(sig) != 65:
        raise ValueError("a signature is 65 bytes")
    r, s, v = int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:64], "big"), sig[64]
    if v >= 27:
        v -= 27
    if v not in (0, 1) or not (0 < r < _N and 0 < s < _N) or s > _N // 2:
        raise ValueError("not a valid signature")
    y2 = (pow(r, 3, _P) + 7) % _P
    y = pow(y2, (_P + 1) // 4, _P)
    if y * y % _P != y2:
        raise ValueError("r is not on the curve")
    if y % 2 != v:
        y = _P - y
    z = int.from_bytes(msg_hash, "big")
    rinv = pow(r, -1, _N)
    q = _add(_mul(s * rinv % _N, (r, y)), _mul((-z * rinv) % _N, _G))
    if q is None:
        raise ValueError("no key")
    return q[0].to_bytes(32, "big") + q[1].to_bytes(32, "big")


def checksum(addr: str) -> str:
    a = addr.lower().removeprefix("0x")
    h = keccak256(a.encode()).hex()
    return "0x" + "".join(c.upper() if int(h[i], 16) >= 8 else c for i, c in enumerate(a))


def personal_signer(message: str, signature: str) -> str:
    """The EIP-55 address that signed `message` with personal_sign (EIP-191)."""
    m = message.encode()
    digest = keccak256(b"\x19Ethereum Signed Message:\n" + str(len(m)).encode() + m)
    pub = recover(digest, bytes.fromhex(signature.removeprefix("0x")))
    return checksum("0x" + keccak256(pub)[-20:].hex())


# ── EIP-4361 ─────────────────────────────────────────────────────────────────────────────────────────────────────
_SIWE = re.compile(
    r"^(?P<domain>[^\s]+) wants you to sign in with your Ethereum account:\n(?P<address>0x[0-9a-fA-F]{40})\n\n"
    r"(?:(?P<statement>[^\n]*)\n\n)?URI: (?P<uri>[^\n]+)\nVersion: (?P<version>1)\nChain ID: (?P<chain>\d+)\n"
    r"Nonce: (?P<nonce>[A-Za-z0-9]{8,})\nIssued At: (?P<issued>[^\n]+)(?:\nExpiration Time: (?P<expires>[^\n]+))?"
    r"(?:\n[^\n]*)*$")


def parse_siwe(message: str) -> dict:
    m = _SIWE.match(message)
    if not m:
        raise ValueError("not a Sign-In with Ethereum message")
    return m.groupdict()
