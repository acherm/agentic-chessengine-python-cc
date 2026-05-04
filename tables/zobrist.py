"""Precomputed Zobrist hash keys for position hashing."""

import random

# Use a fixed seed for reproducibility
_rng = random.Random(0xDEADBEEF)

def _rand64():
    return _rng.getrandbits(64)

# Piece keys: [piece_index][square] where piece_index = color*6 + (piece_type-1)
# 12 piece types x 64 squares
PIECE_KEYS = [[_rand64() for _ in range(64)] for _ in range(12)]

# Castling keys: 16 possible states (4 bits)
CASTLING_KEYS = [_rand64() for _ in range(16)]

# En passant file keys: 8 files (only used when EP is possible)
EP_KEYS = [_rand64() for _ in range(8)]

# Side to move key (XOR when black to move)
SIDE_KEY = _rand64()
