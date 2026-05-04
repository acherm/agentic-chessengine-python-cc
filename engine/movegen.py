"""Pseudo-legal and legal move generation."""

from engine.types import (
    WHITE, BLACK, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    piece_index,
    A1, B1, C1, D1, E1, F1, G1, H1,
    A8, B8, C8, D8, E8, F8, G8, H8,
    file_of, rank_of,
    RANK_2, RANK_7,
    WK_CASTLE, WQ_CASTLE, BK_CASTLE, BQ_CASTLE,
    make_move, move_from, move_to,
    FLAG_NONE, FLAG_DOUBLE_PUSH, FLAG_KINGSIDE_CASTLE, FLAG_QUEENSIDE_CASTLE,
    FLAG_CAPTURE, FLAG_EP_CAPTURE,
    FLAG_PROMO_KNIGHT, FLAG_PROMO_BISHOP, FLAG_PROMO_ROOK, FLAG_PROMO_QUEEN,
    FLAG_PROMO_CAPTURE_KNIGHT, FLAG_PROMO_CAPTURE_BISHOP,
    FLAG_PROMO_CAPTURE_ROOK, FLAG_PROMO_CAPTURE_QUEEN,
)
from engine.bitboard import (
    KNIGHT_ATTACKS, KING_ATTACKS, PAWN_ATTACKS,
    rook_attacks, bishop_attacks, queen_attacks,
    iter_bits,
)


def gen_pseudo_legal(board):
    """Generate all pseudo-legal moves."""
    moves = []
    us = board.side
    them = us ^ 1
    our_bb = board.colors[us]
    their_bb = board.colors[them]
    occ = our_bb | their_bb
    empty = ~occ

    # --- Pawns ---
    pawns = board.piece_bb(us, PAWN)
    if us == WHITE:
        # Single push
        push1 = (pawns << 8) & ~occ
        push2 = ((push1 & RANK_2 << 8) << 8) & ~occ  # double push from rank 2
        # Actually: rank 3 mask for double push intermediary
        push2 = (((pawns << 8) & ~occ & (0xFF << 16)) << 8) & ~occ  # wrong
        # Let me redo: white pawns on rank 2 can double push
        push1 = (pawns << 8) & ~occ
        push2 = ((push1 & (0xFF << 16)) << 8) & ~occ  # pawns that pushed to rank 3, push again

        for to_sq in iter_bits(push1 & ~(0xFF << 56)):  # non-promotion
            moves.append(make_move(to_sq - 8, to_sq, FLAG_NONE))
        for to_sq in iter_bits(push2):
            moves.append(make_move(to_sq - 16, to_sq, FLAG_DOUBLE_PUSH))

        # Promotion pushes
        promo_push = push1 & (0xFF << 56)
        for to_sq in iter_bits(promo_push):
            fr = to_sq - 8
            moves.append(make_move(fr, to_sq, FLAG_PROMO_QUEEN))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_ROOK))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_BISHOP))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_KNIGHT))

        # Captures
        lcap = ((pawns & ~(0x0101010101010101)) << 7) & their_bb  # left capture (a-file excluded)
        rcap = ((pawns & ~(0x8080808080808080)) << 9) & their_bb  # right capture

        for to_sq in iter_bits(lcap & ~(0xFF << 56)):
            moves.append(make_move(to_sq - 7, to_sq, FLAG_CAPTURE))
        for to_sq in iter_bits(rcap & ~(0xFF << 56)):
            moves.append(make_move(to_sq - 9, to_sq, FLAG_CAPTURE))

        # Promotion captures
        for to_sq in iter_bits(lcap & (0xFF << 56)):
            fr = to_sq - 7
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_QUEEN))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_ROOK))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_BISHOP))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_KNIGHT))
        for to_sq in iter_bits(rcap & (0xFF << 56)):
            fr = to_sq - 9
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_QUEEN))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_ROOK))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_BISHOP))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_KNIGHT))

        # En passant
        if board.ep_square >= 0:
            ep_bb = 1 << board.ep_square
            ep_attackers = PAWN_ATTACKS[BLACK][board.ep_square] & pawns
            for fr in iter_bits(ep_attackers):
                moves.append(make_move(fr, board.ep_square, FLAG_EP_CAPTURE))

    else:  # BLACK
        push1 = (pawns >> 8) & ~occ
        push2 = ((push1 & (0xFF << 40)) >> 8) & ~occ  # pawns pushed to rank 6, push again

        for to_sq in iter_bits(push1 & ~0xFF):  # non-promotion
            moves.append(make_move(to_sq + 8, to_sq, FLAG_NONE))
        for to_sq in iter_bits(push2):
            moves.append(make_move(to_sq + 16, to_sq, FLAG_DOUBLE_PUSH))

        # Promotion pushes
        promo_push = push1 & 0xFF
        for to_sq in iter_bits(promo_push):
            fr = to_sq + 8
            moves.append(make_move(fr, to_sq, FLAG_PROMO_QUEEN))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_ROOK))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_BISHOP))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_KNIGHT))

        # Captures
        lcap = ((pawns & ~(0x0101010101010101)) >> 9) & their_bb
        rcap = ((pawns & ~(0x8080808080808080)) >> 7) & their_bb

        for to_sq in iter_bits(lcap & ~0xFF):
            moves.append(make_move(to_sq + 9, to_sq, FLAG_CAPTURE))
        for to_sq in iter_bits(rcap & ~0xFF):
            moves.append(make_move(to_sq + 7, to_sq, FLAG_CAPTURE))

        # Promotion captures
        for to_sq in iter_bits(lcap & 0xFF):
            fr = to_sq + 9
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_QUEEN))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_ROOK))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_BISHOP))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_KNIGHT))
        for to_sq in iter_bits(rcap & 0xFF):
            fr = to_sq + 7
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_QUEEN))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_ROOK))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_BISHOP))
            moves.append(make_move(fr, to_sq, FLAG_PROMO_CAPTURE_KNIGHT))

        # En passant
        if board.ep_square >= 0:
            ep_attackers = PAWN_ATTACKS[WHITE][board.ep_square] & pawns
            for fr in iter_bits(ep_attackers):
                moves.append(make_move(fr, board.ep_square, FLAG_EP_CAPTURE))

    # --- Knights ---
    for fr in iter_bits(board.piece_bb(us, KNIGHT)):
        targets = KNIGHT_ATTACKS[fr] & ~our_bb
        for to_sq in iter_bits(targets & their_bb):
            moves.append(make_move(fr, to_sq, FLAG_CAPTURE))
        for to_sq in iter_bits(targets & ~their_bb):
            moves.append(make_move(fr, to_sq, FLAG_NONE))

    # --- Bishops ---
    for fr in iter_bits(board.piece_bb(us, BISHOP)):
        targets = bishop_attacks(fr, occ) & ~our_bb
        for to_sq in iter_bits(targets & their_bb):
            moves.append(make_move(fr, to_sq, FLAG_CAPTURE))
        for to_sq in iter_bits(targets & ~their_bb):
            moves.append(make_move(fr, to_sq, FLAG_NONE))

    # --- Rooks ---
    for fr in iter_bits(board.piece_bb(us, ROOK)):
        targets = rook_attacks(fr, occ) & ~our_bb
        for to_sq in iter_bits(targets & their_bb):
            moves.append(make_move(fr, to_sq, FLAG_CAPTURE))
        for to_sq in iter_bits(targets & ~their_bb):
            moves.append(make_move(fr, to_sq, FLAG_NONE))

    # --- Queens ---
    for fr in iter_bits(board.piece_bb(us, QUEEN)):
        targets = queen_attacks(fr, occ) & ~our_bb
        for to_sq in iter_bits(targets & their_bb):
            moves.append(make_move(fr, to_sq, FLAG_CAPTURE))
        for to_sq in iter_bits(targets & ~their_bb):
            moves.append(make_move(fr, to_sq, FLAG_NONE))

    # --- King ---
    ksq = board.king_sq[us]
    targets = KING_ATTACKS[ksq] & ~our_bb
    for to_sq in iter_bits(targets & their_bb):
        moves.append(make_move(ksq, to_sq, FLAG_CAPTURE))
    for to_sq in iter_bits(targets & ~their_bb):
        moves.append(make_move(ksq, to_sq, FLAG_NONE))

    # --- Castling ---
    if us == WHITE:
        if board.castling & WK_CASTLE:
            if not (occ & ((1 << F1) | (1 << G1))):
                if (not board.is_attacked(E1, BLACK) and
                    not board.is_attacked(F1, BLACK) and
                    not board.is_attacked(G1, BLACK)):
                    moves.append(make_move(E1, G1, FLAG_KINGSIDE_CASTLE))
        if board.castling & WQ_CASTLE:
            if not (occ & ((1 << D1) | (1 << C1) | (1 << B1))):
                if (not board.is_attacked(E1, BLACK) and
                    not board.is_attacked(D1, BLACK) and
                    not board.is_attacked(C1, BLACK)):
                    moves.append(make_move(E1, C1, FLAG_QUEENSIDE_CASTLE))
    else:
        if board.castling & BK_CASTLE:
            if not (occ & ((1 << F8) | (1 << G8))):
                if (not board.is_attacked(E8, WHITE) and
                    not board.is_attacked(F8, WHITE) and
                    not board.is_attacked(G8, WHITE)):
                    moves.append(make_move(E8, G8, FLAG_KINGSIDE_CASTLE))
        if board.castling & BQ_CASTLE:
            if not (occ & ((1 << D8) | (1 << C8) | (1 << B8))):
                if (not board.is_attacked(E8, WHITE) and
                    not board.is_attacked(D8, WHITE) and
                    not board.is_attacked(C8, WHITE)):
                    moves.append(make_move(E8, C8, FLAG_QUEENSIDE_CASTLE))

    return moves


def gen_legal(board):
    """Generate all legal moves."""
    legal = []
    for move in gen_pseudo_legal(board):
        board.make_move(move)
        if not board.is_attacked(board.king_sq[board.side ^ 1], board.side):
            legal.append(move)
        board.unmake_move()
    return legal


def gen_captures(board):
    """Generate pseudo-legal capture moves (for quiescence search)."""
    moves = []
    us = board.side
    them = us ^ 1
    our_bb = board.colors[us]
    their_bb = board.colors[them]
    occ = our_bb | their_bb

    # Pawn captures + promotions
    pawns = board.piece_bb(us, PAWN)
    if us == WHITE:
        lcap = ((pawns & ~0x0101010101010101) << 7) & their_bb
        rcap = ((pawns & ~0x8080808080808080) << 9) & their_bb

        for to_sq in iter_bits(lcap & ~(0xFF << 56)):
            moves.append(make_move(to_sq - 7, to_sq, FLAG_CAPTURE))
        for to_sq in iter_bits(rcap & ~(0xFF << 56)):
            moves.append(make_move(to_sq - 9, to_sq, FLAG_CAPTURE))

        for to_sq in iter_bits(lcap & (0xFF << 56)):
            moves.append(make_move(to_sq - 7, to_sq, FLAG_PROMO_CAPTURE_QUEEN))
        for to_sq in iter_bits(rcap & (0xFF << 56)):
            moves.append(make_move(to_sq - 9, to_sq, FLAG_PROMO_CAPTURE_QUEEN))

        # Promotion pushes (non-capture promotions are important in qsearch)
        push1 = (pawns << 8) & ~occ & (0xFF << 56)
        for to_sq in iter_bits(push1):
            moves.append(make_move(to_sq - 8, to_sq, FLAG_PROMO_QUEEN))

        if board.ep_square >= 0:
            ep_attackers = PAWN_ATTACKS[BLACK][board.ep_square] & pawns
            for fr in iter_bits(ep_attackers):
                moves.append(make_move(fr, board.ep_square, FLAG_EP_CAPTURE))
    else:
        lcap = ((pawns & ~0x0101010101010101) >> 9) & their_bb
        rcap = ((pawns & ~0x8080808080808080) >> 7) & their_bb

        for to_sq in iter_bits(lcap & ~0xFF):
            moves.append(make_move(to_sq + 9, to_sq, FLAG_CAPTURE))
        for to_sq in iter_bits(rcap & ~0xFF):
            moves.append(make_move(to_sq + 7, to_sq, FLAG_CAPTURE))

        for to_sq in iter_bits(lcap & 0xFF):
            moves.append(make_move(to_sq + 9, to_sq, FLAG_PROMO_CAPTURE_QUEEN))
        for to_sq in iter_bits(rcap & 0xFF):
            moves.append(make_move(to_sq + 7, to_sq, FLAG_PROMO_CAPTURE_QUEEN))

        push1 = (pawns >> 8) & ~occ & 0xFF
        for to_sq in iter_bits(push1):
            moves.append(make_move(to_sq + 8, to_sq, FLAG_PROMO_QUEEN))

        if board.ep_square >= 0:
            ep_attackers = PAWN_ATTACKS[WHITE][board.ep_square] & pawns
            for fr in iter_bits(ep_attackers):
                moves.append(make_move(fr, board.ep_square, FLAG_EP_CAPTURE))

    # Knights
    for fr in iter_bits(board.piece_bb(us, KNIGHT)):
        for to_sq in iter_bits(KNIGHT_ATTACKS[fr] & their_bb):
            moves.append(make_move(fr, to_sq, FLAG_CAPTURE))

    # Bishops
    for fr in iter_bits(board.piece_bb(us, BISHOP)):
        for to_sq in iter_bits(bishop_attacks(fr, occ) & their_bb):
            moves.append(make_move(fr, to_sq, FLAG_CAPTURE))

    # Rooks
    for fr in iter_bits(board.piece_bb(us, ROOK)):
        for to_sq in iter_bits(rook_attacks(fr, occ) & their_bb):
            moves.append(make_move(fr, to_sq, FLAG_CAPTURE))

    # Queens
    for fr in iter_bits(board.piece_bb(us, QUEEN)):
        for to_sq in iter_bits(queen_attacks(fr, occ) & their_bb):
            moves.append(make_move(fr, to_sq, FLAG_CAPTURE))

    # King captures
    ksq = board.king_sq[us]
    for to_sq in iter_bits(KING_ATTACKS[ksq] & their_bb):
        moves.append(make_move(ksq, to_sq, FLAG_CAPTURE))

    return moves


def perft(board, depth):
    """Count leaf nodes at given depth (for testing move generation)."""
    if depth == 0:
        return 1
    nodes = 0
    for move in gen_pseudo_legal(board):
        board.make_move(move)
        if not board.is_attacked(board.king_sq[board.side ^ 1], board.side):
            nodes += perft(board, depth - 1)
        board.unmake_move()
    return nodes
