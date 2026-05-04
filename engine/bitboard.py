"""Precomputed attack tables, bit utilities, and ray-based sliding piece attacks."""

from engine.types import (
    file_of, rank_of, square,
    FILE_A, FILE_H, FILE_MASKS, RANK_MASKS, FULL_BB, MASK64
)

# --- Bit manipulation utilities ---

def popcount(bb):
    """Count set bits."""
    return bin(bb).count('1')

def lsb(bb):
    """Index of least significant bit."""
    return (bb & -bb).bit_length() - 1

def msb(bb):
    """Index of most significant bit."""
    return bb.bit_length() - 1

def iter_bits(bb):
    """Iterate over set bit indices."""
    while bb:
        sq = (bb & -bb).bit_length() - 1
        yield sq
        bb &= bb - 1

# --- Precomputed tables ---

# Knight attacks
KNIGHT_ATTACKS = [0] * 64
# King attacks
KING_ATTACKS = [0] * 64
# Pawn attacks: [color][square]
PAWN_ATTACKS = [[0] * 64, [0] * 64]

# Ray tables for sliding pieces: RAY[direction][square]
# Directions: 0=N, 1=NE, 2=E, 3=SE, 4=S, 5=SW, 6=W, 7=NW
NUM_DIRS = 8
RAYS = [[0] * 64 for _ in range(NUM_DIRS)]

# Direction offsets (file_delta, rank_delta)
DIR_OFFSETS = [
    (0, 1),   # N
    (1, 1),   # NE
    (1, 0),   # E
    (1, -1),  # SE
    (0, -1),  # S
    (-1, -1), # SW
    (-1, 0),  # W
    (-1, 1),  # NW
]

# BETWEEN[sq1][sq2] = bitboard of squares strictly between sq1 and sq2 (if aligned)
BETWEEN = [[0] * 64 for _ in range(64)]

# LINE[sq1][sq2] = full line through sq1 and sq2 (if aligned)
LINE = [[0] * 64 for _ in range(64)]

def _init_knight_attacks():
    deltas = [(-2, -1), (-2, 1), (-1, -2), (-1, 2),
              (1, -2), (1, 2), (2, -1), (2, 1)]
    for sq in range(64):
        f, r = file_of(sq), rank_of(sq)
        bb = 0
        for df, dr in deltas:
            nf, nr = f + df, r + dr
            if 0 <= nf < 8 and 0 <= nr < 8:
                bb |= 1 << square(nf, nr)
        KNIGHT_ATTACKS[sq] = bb

def _init_king_attacks():
    deltas = [(-1, -1), (-1, 0), (-1, 1), (0, -1),
              (0, 1), (1, -1), (1, 0), (1, 1)]
    for sq in range(64):
        f, r = file_of(sq), rank_of(sq)
        bb = 0
        for df, dr in deltas:
            nf, nr = f + df, r + dr
            if 0 <= nf < 8 and 0 <= nr < 8:
                bb |= 1 << square(nf, nr)
        KING_ATTACKS[sq] = bb

def _init_pawn_attacks():
    for sq in range(64):
        f, r = file_of(sq), rank_of(sq)
        # White pawn attacks (upward)
        w = 0
        if r < 7:
            if f > 0:
                w |= 1 << square(f - 1, r + 1)
            if f < 7:
                w |= 1 << square(f + 1, r + 1)
        PAWN_ATTACKS[0][sq] = w
        # Black pawn attacks (downward)
        b = 0
        if r > 0:
            if f > 0:
                b |= 1 << square(f - 1, r - 1)
            if f < 7:
                b |= 1 << square(f + 1, r - 1)
        PAWN_ATTACKS[1][sq] = b

def _init_rays():
    for sq in range(64):
        f, r = file_of(sq), rank_of(sq)
        for d, (df, dr) in enumerate(DIR_OFFSETS):
            bb = 0
            cf, cr = f + df, r + dr
            while 0 <= cf < 8 and 0 <= cr < 8:
                bb |= 1 << square(cf, cr)
                cf += df
                cr += dr
            RAYS[d][sq] = bb

def _init_between_and_line():
    for sq1 in range(64):
        for d in range(NUM_DIRS):
            ray = RAYS[d][sq1]
            if not ray:
                continue
            between_bb = 0
            for sq2_bit in _ray_squares(sq1, d):
                sq2 = (sq2_bit).bit_length() - 1
                BETWEEN[sq1][sq2] = between_bb
                BETWEEN[sq2][sq1] = between_bb
                # Line through both squares
                opposite_d = (d + 4) % 8
                LINE[sq1][sq2] = RAYS[d][sq1] | RAYS[opposite_d][sq1] | (1 << sq1)
                LINE[sq2][sq1] = LINE[sq1][sq2]
                between_bb |= sq2_bit

def _ray_squares(sq, direction):
    """Yield 1<<sq for each square along a ray from sq in direction."""
    f, r = file_of(sq), rank_of(sq)
    df, dr = DIR_OFFSETS[direction]
    cf, cr = f + df, r + dr
    while 0 <= cf < 8 and 0 <= cr < 8:
        yield 1 << square(cf, cr)
        cf += df
        cr += dr

# --- Sliding piece attacks using classical ray approach ---

def rook_attacks(sq, occupied):
    """Rook attacks from sq given occupied bitboard."""
    attacks = 0
    # North (direction 0)
    ray = RAYS[0][sq]
    blocker = ray & occupied
    if blocker:
        first = lsb(blocker)
        attacks |= ray ^ RAYS[0][first]
    else:
        attacks |= ray
    # East (direction 2)
    ray = RAYS[2][sq]
    blocker = ray & occupied
    if blocker:
        first = lsb(blocker)
        attacks |= ray ^ RAYS[2][first]
    else:
        attacks |= ray
    # South (direction 4)
    ray = RAYS[4][sq]
    blocker = ray & occupied
    if blocker:
        first = msb(blocker)
        attacks |= ray ^ RAYS[4][first]
    else:
        attacks |= ray
    # West (direction 6)
    ray = RAYS[6][sq]
    blocker = ray & occupied
    if blocker:
        first = msb(blocker)
        attacks |= ray ^ RAYS[6][first]
    else:
        attacks |= ray
    return attacks

def bishop_attacks(sq, occupied):
    """Bishop attacks from sq given occupied bitboard."""
    attacks = 0
    # NE (direction 1)
    ray = RAYS[1][sq]
    blocker = ray & occupied
    if blocker:
        first = lsb(blocker)
        attacks |= ray ^ RAYS[1][first]
    else:
        attacks |= ray
    # SE (direction 3)
    ray = RAYS[3][sq]
    blocker = ray & occupied
    if blocker:
        first = msb(blocker)
        attacks |= ray ^ RAYS[3][first]
    else:
        attacks |= ray
    # SW (direction 5)
    ray = RAYS[5][sq]
    blocker = ray & occupied
    if blocker:
        first = msb(blocker)
        attacks |= ray ^ RAYS[5][first]
    else:
        attacks |= ray
    # NW (direction 7)
    ray = RAYS[7][sq]
    blocker = ray & occupied
    if blocker:
        first = lsb(blocker)
        attacks |= ray ^ RAYS[7][first]
    else:
        attacks |= ray
    return attacks

def queen_attacks(sq, occupied):
    """Queen attacks = rook attacks | bishop attacks."""
    return rook_attacks(sq, occupied) | bishop_attacks(sq, occupied)

# --- Initialize all tables at import time ---
_init_knight_attacks()
_init_king_attacks()
_init_pawn_attacks()
_init_rays()
_init_between_and_line()
