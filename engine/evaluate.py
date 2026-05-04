"""Static evaluation: tapered PST + positional terms."""

from engine.types import (
    WHITE, BLACK, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    piece_index, file_of, rank_of,
    FILE_MASKS, RANK_MASKS,
    FILE_A, FILE_H,
)
from engine.bitboard import (
    iter_bits, popcount,
    PAWN_ATTACKS, KNIGHT_ATTACKS, KING_ATTACKS,
    rook_attacks, bishop_attacks, queen_attacks,
)
from tables.pst import COMBINED_MG, COMBINED_EG, PHASE_INC, TOTAL_PHASE

# Evaluation constants
BISHOP_PAIR_MG = 30
BISHOP_PAIR_EG = 50
ROOK_OPEN_FILE_MG = 20
ROOK_OPEN_FILE_EG = 10
ROOK_SEMI_OPEN_MG = 10
ROOK_SEMI_OPEN_EG = 5
PASSED_PAWN_BONUS_MG = [0, 5, 10, 20, 35, 60, 100, 0]
PASSED_PAWN_BONUS_EG = [0, 10, 20, 40, 70, 120, 200, 0]
DOUBLED_PAWN_MG = -10
DOUBLED_PAWN_EG = -20
ISOLATED_PAWN_MG = -10
ISOLATED_PAWN_EG = -20
TEMPO_BONUS = 15

# King safety: penalty for open files near king
KING_PAWN_SHIELD_MG = 10

# Mobility bonus per square
MOBILITY_MG = [0, 0, 4, 3, 2, 1, 0]  # per piece type
MOBILITY_EG = [0, 0, 4, 3, 2, 1, 0]

# Adjacent file masks for pawn structure evaluation
ADJACENT_FILES = [0] * 8
for _f in range(8):
    mask = 0
    if _f > 0:
        mask |= FILE_MASKS[_f - 1]
    if _f < 7:
        mask |= FILE_MASKS[_f + 1]
    ADJACENT_FILES[_f] = mask

# Forward masks: all squares in front of a square for each color
FORWARD_MASK = [[0] * 64, [0] * 64]
for _sq in range(64):
    _f, _r = file_of(_sq), rank_of(_sq)
    w_mask = 0
    b_mask = 0
    for _rr in range(_r + 1, 8):
        w_mask |= 1 << (_rr * 8 + _f)
    for _rr in range(0, _r):
        b_mask |= 1 << (_rr * 8 + _f)
    FORWARD_MASK[WHITE][_sq] = w_mask
    FORWARD_MASK[BLACK][_sq] = b_mask

# Passed pawn mask: forward + adjacent forward
PASSED_PAWN_MASK = [[0] * 64, [0] * 64]
for _sq in range(64):
    _f = file_of(_sq)
    PASSED_PAWN_MASK[WHITE][_sq] = FORWARD_MASK[WHITE][_sq] | (FORWARD_MASK[WHITE][_sq] & ADJACENT_FILES[_f])
    PASSED_PAWN_MASK[BLACK][_sq] = FORWARD_MASK[BLACK][_sq] | (FORWARD_MASK[BLACK][_sq] & ADJACENT_FILES[_f])
    # Fix: need to include adjacent files' forward squares
    w_mask = 0
    b_mask = 0
    _r = rank_of(_sq)
    for _rr in range(_r + 1, 8):
        w_mask |= 1 << (_rr * 8 + _f)
        if _f > 0:
            w_mask |= 1 << (_rr * 8 + _f - 1)
        if _f < 7:
            w_mask |= 1 << (_rr * 8 + _f + 1)
    for _rr in range(0, _r):
        b_mask |= 1 << (_rr * 8 + _f)
        if _f > 0:
            b_mask |= 1 << (_rr * 8 + _f - 1)
        if _f < 7:
            b_mask |= 1 << (_rr * 8 + _f + 1)
    PASSED_PAWN_MASK[WHITE][_sq] = w_mask
    PASSED_PAWN_MASK[BLACK][_sq] = b_mask


def evaluate(board):
    """Evaluate the position from the side to move's perspective."""
    score_mg = 0
    score_eg = 0
    phase = 0

    w_pawns = board.piece_bb(WHITE, PAWN)
    b_pawns = board.piece_bb(BLACK, PAWN)
    occ = board.occupied()

    # --- Material + PST (computed from scratch) ---
    for pt in range(1, 7):
        # White pieces
        for sq in iter_bits(board.piece_bb(WHITE, pt)):
            score_mg += COMBINED_MG[pt][sq]
            score_eg += COMBINED_EG[pt][sq]
            phase += PHASE_INC[pt]
        # Black pieces (mirror square)
        for sq in iter_bits(board.piece_bb(BLACK, pt)):
            score_mg -= COMBINED_MG[pt][sq ^ 56]
            score_eg -= COMBINED_EG[pt][sq ^ 56]
            phase += PHASE_INC[pt]

    # --- Bishop pair ---
    if popcount(board.piece_bb(WHITE, BISHOP)) >= 2:
        score_mg += BISHOP_PAIR_MG
        score_eg += BISHOP_PAIR_EG
    if popcount(board.piece_bb(BLACK, BISHOP)) >= 2:
        score_mg -= BISHOP_PAIR_MG
        score_eg -= BISHOP_PAIR_EG

    # --- Rook on open/semi-open files ---
    for sq in iter_bits(board.piece_bb(WHITE, ROOK)):
        f = file_of(sq)
        fmask = FILE_MASKS[f]
        if not (w_pawns & fmask):
            if not (b_pawns & fmask):
                score_mg += ROOK_OPEN_FILE_MG
                score_eg += ROOK_OPEN_FILE_EG
            else:
                score_mg += ROOK_SEMI_OPEN_MG
                score_eg += ROOK_SEMI_OPEN_EG

    for sq in iter_bits(board.piece_bb(BLACK, ROOK)):
        f = file_of(sq)
        fmask = FILE_MASKS[f]
        if not (b_pawns & fmask):
            if not (w_pawns & fmask):
                score_mg -= ROOK_OPEN_FILE_MG
                score_eg -= ROOK_OPEN_FILE_EG
            else:
                score_mg -= ROOK_SEMI_OPEN_MG
                score_eg -= ROOK_SEMI_OPEN_EG

    # --- Pawn structure ---
    for sq in iter_bits(w_pawns):
        f = file_of(sq)
        r = rank_of(sq)
        fmask = FILE_MASKS[f]
        # Doubled pawns
        if popcount(w_pawns & fmask) > 1:
            score_mg += DOUBLED_PAWN_MG // 2  # half penalty per pawn
            score_eg += DOUBLED_PAWN_EG // 2
        # Isolated pawns
        if not (w_pawns & ADJACENT_FILES[f]):
            score_mg += ISOLATED_PAWN_MG
            score_eg += ISOLATED_PAWN_EG
        # Passed pawns
        if not (b_pawns & PASSED_PAWN_MASK[WHITE][sq]):
            score_mg += PASSED_PAWN_BONUS_MG[r]
            score_eg += PASSED_PAWN_BONUS_EG[r]

    for sq in iter_bits(b_pawns):
        f = file_of(sq)
        r = rank_of(sq)
        fmask = FILE_MASKS[f]
        if popcount(b_pawns & fmask) > 1:
            score_mg -= DOUBLED_PAWN_MG // 2
            score_eg -= DOUBLED_PAWN_EG // 2
        if not (b_pawns & ADJACENT_FILES[f]):
            score_mg -= ISOLATED_PAWN_MG
            score_eg -= ISOLATED_PAWN_EG
        if not (w_pawns & PASSED_PAWN_MASK[BLACK][sq]):
            brank = 7 - r  # from black's perspective
            score_mg -= PASSED_PAWN_BONUS_MG[brank]
            score_eg -= PASSED_PAWN_BONUS_EG[brank]

    # --- Mobility (simplified) ---
    for sq in iter_bits(board.piece_bb(WHITE, KNIGHT)):
        mob = popcount(KNIGHT_ATTACKS[sq] & ~board.colors[WHITE])
        score_mg += mob * MOBILITY_MG[KNIGHT]
        score_eg += mob * MOBILITY_EG[KNIGHT]
    for sq in iter_bits(board.piece_bb(BLACK, KNIGHT)):
        mob = popcount(KNIGHT_ATTACKS[sq] & ~board.colors[BLACK])
        score_mg -= mob * MOBILITY_MG[KNIGHT]
        score_eg -= mob * MOBILITY_EG[KNIGHT]

    for sq in iter_bits(board.piece_bb(WHITE, BISHOP)):
        mob = popcount(bishop_attacks(sq, occ) & ~board.colors[WHITE])
        score_mg += mob * MOBILITY_MG[BISHOP]
        score_eg += mob * MOBILITY_EG[BISHOP]
    for sq in iter_bits(board.piece_bb(BLACK, BISHOP)):
        mob = popcount(bishop_attacks(sq, occ) & ~board.colors[BLACK])
        score_mg -= mob * MOBILITY_MG[BISHOP]
        score_eg -= mob * MOBILITY_EG[BISHOP]

    for sq in iter_bits(board.piece_bb(WHITE, ROOK)):
        mob = popcount(rook_attacks(sq, occ) & ~board.colors[WHITE])
        score_mg += mob * MOBILITY_MG[ROOK]
        score_eg += mob * MOBILITY_EG[ROOK]
    for sq in iter_bits(board.piece_bb(BLACK, ROOK)):
        mob = popcount(rook_attacks(sq, occ) & ~board.colors[BLACK])
        score_mg -= mob * MOBILITY_MG[ROOK]
        score_eg -= mob * MOBILITY_EG[ROOK]

    # --- Tapered evaluation ---
    if phase > TOTAL_PHASE:
        phase = TOTAL_PHASE
    mg_weight = phase
    eg_weight = TOTAL_PHASE - phase
    score = (score_mg * mg_weight + score_eg * eg_weight) // TOTAL_PHASE

    # Tempo bonus
    score += TEMPO_BONUS

    # Return from side-to-move perspective
    if board.side == BLACK:
        score = -score
    return score
