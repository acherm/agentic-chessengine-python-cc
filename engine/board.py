"""Board state: bitboards + mailbox, FEN parsing, make/unmake, Zobrist hashing."""

from engine.types import (
    WHITE, BLACK, NONE, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    piece_index,
    A1, B1, C1, D1, E1, F1, G1, H1,
    A8, B8, C8, D8, E8, F8, G8, H8,
    file_of, rank_of, square, square_from_name,
    FILE_MASKS, RANK_1, RANK_2, RANK_7, RANK_8,
    WK_CASTLE, WQ_CASTLE, BK_CASTLE, BQ_CASTLE, ALL_CASTLING,
    CASTLING_RIGHTS_UPDATE,
    FLAG_NONE, FLAG_DOUBLE_PUSH, FLAG_KINGSIDE_CASTLE, FLAG_QUEENSIDE_CASTLE,
    FLAG_CAPTURE, FLAG_EP_CAPTURE,
    FLAG_PROMO_KNIGHT, FLAG_PROMO_CAPTURE_KNIGHT,
    move_from, move_to, move_flags, is_promotion, promotion_piece, is_capture,
    PIECE_VALUES, MASK64, SQUARE_NAMES
)
from engine.bitboard import (
    KNIGHT_ATTACKS, KING_ATTACKS, PAWN_ATTACKS,
    rook_attacks, bishop_attacks, queen_attacks,
    iter_bits, popcount, lsb
)
from tables.zobrist import PIECE_KEYS, CASTLING_KEYS, EP_KEYS, SIDE_KEY

# Start position FEN
START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

# FEN piece char to (color, piece_type)
FEN_PIECE_MAP = {
    'P': (WHITE, PAWN), 'N': (WHITE, KNIGHT), 'B': (WHITE, BISHOP),
    'R': (WHITE, ROOK), 'Q': (WHITE, QUEEN), 'K': (WHITE, KING),
    'p': (BLACK, PAWN), 'n': (BLACK, KNIGHT), 'b': (BLACK, BISHOP),
    'r': (BLACK, ROOK), 'q': (BLACK, QUEEN), 'k': (BLACK, KING),
}

PIECE_TO_CHAR = {
    (WHITE, PAWN): 'P', (WHITE, KNIGHT): 'N', (WHITE, BISHOP): 'B',
    (WHITE, ROOK): 'R', (WHITE, QUEEN): 'Q', (WHITE, KING): 'K',
    (BLACK, PAWN): 'p', (BLACK, KNIGHT): 'n', (BLACK, BISHOP): 'b',
    (BLACK, ROOK): 'r', (BLACK, QUEEN): 'q', (BLACK, KING): 'k',
}


class Board:
    __slots__ = (
        'pieces', 'colors', 'mailbox',
        'side', 'castling', 'ep_square', 'halfmove', 'fullmove',
        'hash', 'king_sq',
        'pst_mg', 'pst_eg',
        'history',
    )

    def __init__(self, fen=None):
        # 12 bitboards: index = color*6 + (piece_type-1)
        self.pieces = [0] * 12
        # 2 color bitboards
        self.colors = [0, 0]
        # Mailbox: 64 entries, each is (color, piece_type) encoded as color*8+piece_type, or 0
        self.mailbox = [0] * 64
        self.side = WHITE
        self.castling = 0
        self.ep_square = -1
        self.halfmove = 0
        self.fullmove = 1
        self.hash = 0
        self.king_sq = [E1, E8]  # [WHITE, BLACK]
        # Incremental PST scores
        self.pst_mg = 0
        self.pst_eg = 0
        # History stack for unmake
        self.history = []

        if fen is None:
            fen = START_FEN
        self._parse_fen(fen)

    def _parse_fen(self, fen):
        parts = fen.split()
        # Board
        sq = 56  # a8
        for ch in parts[0]:
            if ch == '/':
                sq -= 16  # next rank down
            elif ch.isdigit():
                sq += int(ch)
            else:
                color, pt = FEN_PIECE_MAP[ch]
                self._put_piece(sq, color, pt)
                sq += 1

        # Side to move
        self.side = WHITE if parts[1] == 'w' else BLACK

        # Castling
        self.castling = 0
        if '-' not in parts[2]:
            if 'K' in parts[2]: self.castling |= WK_CASTLE
            if 'Q' in parts[2]: self.castling |= WQ_CASTLE
            if 'k' in parts[2]: self.castling |= BK_CASTLE
            if 'q' in parts[2]: self.castling |= BQ_CASTLE

        # En passant
        if parts[3] == '-':
            self.ep_square = -1
        else:
            self.ep_square = square_from_name(parts[3])

        # Halfmove and fullmove
        self.halfmove = int(parts[4]) if len(parts) > 4 else 0
        self.fullmove = int(parts[5]) if len(parts) > 5 else 1

        # Compute Zobrist hash
        self._compute_hash()

    def _put_piece(self, sq, color, pt):
        """Place a piece on the board (no hash update)."""
        bb = 1 << sq
        idx = piece_index(color, pt)
        self.pieces[idx] |= bb
        self.colors[color] |= bb
        self.mailbox[sq] = (color << 3) | pt
        if pt == KING:
            self.king_sq[color] = sq

    def _remove_piece(self, sq, color, pt):
        """Remove a piece from the board (no hash update)."""
        bb = 1 << sq
        idx = piece_index(color, pt)
        self.pieces[idx] &= ~bb
        self.colors[color] &= ~bb
        self.mailbox[sq] = 0

    def _move_piece(self, from_sq, to_sq, color, pt):
        """Move a piece (no hash update)."""
        bb_from = 1 << from_sq
        bb_to = 1 << to_sq
        bb_both = bb_from | bb_to
        idx = piece_index(color, pt)
        self.pieces[idx] ^= bb_both
        self.colors[color] ^= bb_both
        self.mailbox[from_sq] = 0
        self.mailbox[to_sq] = (color << 3) | pt
        if pt == KING:
            self.king_sq[color] = to_sq

    def _compute_hash(self):
        """Full Zobrist hash computation."""
        h = 0
        for sq in range(64):
            mb = self.mailbox[sq]
            if mb:
                color = mb >> 3
                pt = mb & 7
                h ^= PIECE_KEYS[piece_index(color, pt)][sq]
        h ^= CASTLING_KEYS[self.castling]
        if self.ep_square >= 0:
            h ^= EP_KEYS[file_of(self.ep_square)]
        if self.side == BLACK:
            h ^= SIDE_KEY
        self.hash = h

    def occupied(self):
        return self.colors[WHITE] | self.colors[BLACK]

    def piece_bb(self, color, pt):
        return self.pieces[piece_index(color, pt)]

    def piece_on(self, sq):
        """Return (color, piece_type) or (None, NONE) for empty square."""
        mb = self.mailbox[sq]
        if mb == 0:
            return None, NONE
        return mb >> 3, mb & 7

    def is_attacked(self, sq, by_color):
        """Check if sq is attacked by by_color."""
        occ = self.occupied()
        # Pawn attacks (reverse lookup)
        us = by_color ^ 1
        if PAWN_ATTACKS[us][sq] & self.piece_bb(by_color, PAWN):
            return True
        if KNIGHT_ATTACKS[sq] & self.piece_bb(by_color, KNIGHT):
            return True
        if KING_ATTACKS[sq] & self.piece_bb(by_color, KING):
            return True
        # Sliding
        bq = self.piece_bb(by_color, BISHOP) | self.piece_bb(by_color, QUEEN)
        if bq and bishop_attacks(sq, occ) & bq:
            return True
        rq = self.piece_bb(by_color, ROOK) | self.piece_bb(by_color, QUEEN)
        if rq and rook_attacks(sq, occ) & rq:
            return True
        return False

    def is_in_check(self):
        """Is the side to move in check?"""
        return self.is_attacked(self.king_sq[self.side], self.side ^ 1)

    def gives_check(self, move):
        """Does making this move give check to the opponent? (Approximate, used for extensions.)"""
        # Quick implementation: make, check, unmake
        self.make_move(move)
        in_check = self.is_in_check()
        self.unmake_move()
        return in_check

    def make_move(self, move):
        """Make a move, updating all state. Push undo info to history."""
        from_sq = move_from(move)
        to_sq = move_to(move)
        flags = move_flags(move)

        mb = self.mailbox[from_sq]
        us = mb >> 3
        pt = mb & 7
        them = us ^ 1

        # Captured piece info
        captured_pt = NONE
        captured_sq = to_sq
        cap_mb = self.mailbox[to_sq]
        if cap_mb:
            captured_pt = cap_mb & 7

        if flags == FLAG_EP_CAPTURE:
            captured_pt = PAWN
            captured_sq = to_sq + (-8 if us == WHITE else 8)

        # Save undo info
        self.history.append((
            move, captured_pt, captured_sq,
            self.castling, self.ep_square, self.halfmove,
            self.hash, self.pst_mg, self.pst_eg
        ))

        h = self.hash

        # Remove captured piece
        if captured_pt != NONE:
            cidx = piece_index(them, captured_pt)
            h ^= PIECE_KEYS[cidx][captured_sq]
            self._remove_piece(captured_sq, them, captured_pt)

        # Move the piece
        pidx = piece_index(us, pt)
        h ^= PIECE_KEYS[pidx][from_sq]
        h ^= PIECE_KEYS[pidx][to_sq]
        self._move_piece(from_sq, to_sq, us, pt)

        # Promotion
        if flags >= FLAG_PROMO_KNIGHT:
            promo_pt = promotion_piece(move)
            # Remove pawn, add promoted piece
            h ^= PIECE_KEYS[pidx][to_sq]  # undo pawn placement
            self._remove_piece(to_sq, us, PAWN)
            promo_idx = piece_index(us, promo_pt)
            h ^= PIECE_KEYS[promo_idx][to_sq]
            self._put_piece(to_sq, us, promo_pt)

        # Castling rook move
        if flags == FLAG_KINGSIDE_CASTLE:
            if us == WHITE:
                r_from, r_to = H1, F1
            else:
                r_from, r_to = H8, F8
            ridx = piece_index(us, ROOK)
            h ^= PIECE_KEYS[ridx][r_from]
            h ^= PIECE_KEYS[ridx][r_to]
            self._move_piece(r_from, r_to, us, ROOK)
        elif flags == FLAG_QUEENSIDE_CASTLE:
            if us == WHITE:
                r_from, r_to = A1, D1
            else:
                r_from, r_to = A8, D8
            ridx = piece_index(us, ROOK)
            h ^= PIECE_KEYS[ridx][r_from]
            h ^= PIECE_KEYS[ridx][r_to]
            self._move_piece(r_from, r_to, us, ROOK)

        # Update castling rights
        h ^= CASTLING_KEYS[self.castling]
        self.castling &= CASTLING_RIGHTS_UPDATE[from_sq] & CASTLING_RIGHTS_UPDATE[to_sq]
        h ^= CASTLING_KEYS[self.castling]

        # Update en passant
        if self.ep_square >= 0:
            h ^= EP_KEYS[file_of(self.ep_square)]
        if flags == FLAG_DOUBLE_PUSH:
            self.ep_square = (from_sq + to_sq) >> 1
            h ^= EP_KEYS[file_of(self.ep_square)]
        else:
            self.ep_square = -1

        # Update halfmove
        if pt == PAWN or captured_pt != NONE:
            self.halfmove = 0
        else:
            self.halfmove += 1

        if us == BLACK:
            self.fullmove += 1

        # Flip side
        self.side = them
        h ^= SIDE_KEY

        self.hash = h

    def unmake_move(self):
        """Unmake the last move."""
        (move, captured_pt, captured_sq,
         castling, ep_square, halfmove,
         old_hash, old_pst_mg, old_pst_eg) = self.history.pop()

        from_sq = move_from(move)
        to_sq = move_to(move)
        flags = move_flags(move)

        self.side ^= 1
        us = self.side
        them = us ^ 1

        # Undo promotion first
        if flags >= FLAG_PROMO_KNIGHT:
            promo_pt = promotion_piece(move)
            self._remove_piece(to_sq, us, promo_pt)
            self._put_piece(to_sq, us, PAWN)

        # Unmove the piece
        mb = self.mailbox[to_sq]
        pt = mb & 7
        self._move_piece(to_sq, from_sq, us, pt)

        # Restore captured piece
        if captured_pt != NONE:
            self._put_piece(captured_sq, them, captured_pt)

        # Undo castling rook
        if flags == FLAG_KINGSIDE_CASTLE:
            if us == WHITE:
                r_from, r_to = H1, F1
            else:
                r_from, r_to = H8, F8
            self._move_piece(r_to, r_from, us, ROOK)
        elif flags == FLAG_QUEENSIDE_CASTLE:
            if us == WHITE:
                r_from, r_to = A1, D1
            else:
                r_from, r_to = A8, D8
            self._move_piece(r_to, r_from, us, ROOK)

        self.castling = castling
        self.ep_square = ep_square
        self.halfmove = halfmove
        if us == BLACK:
            self.fullmove -= 1

        self.hash = old_hash
        self.pst_mg = old_pst_mg
        self.pst_eg = old_pst_eg

    def make_null_move(self):
        """Make a null move (pass). Used in null-move pruning."""
        h = self.hash
        self.history.append((
            0, NONE, 0,
            self.castling, self.ep_square, self.halfmove,
            h, self.pst_mg, self.pst_eg
        ))
        if self.ep_square >= 0:
            h ^= EP_KEYS[file_of(self.ep_square)]
        self.ep_square = -1
        self.side ^= 1
        h ^= SIDE_KEY
        self.hash = h
        self.halfmove += 1

    def unmake_null_move(self):
        """Unmake a null move."""
        (_, _, _, castling, ep_square, halfmove,
         old_hash, old_pst_mg, old_pst_eg) = self.history.pop()
        self.side ^= 1
        self.castling = castling
        self.ep_square = ep_square
        self.halfmove = halfmove
        self.hash = old_hash
        self.pst_mg = old_pst_mg
        self.pst_eg = old_pst_eg

    def is_repetition(self):
        """Check for twofold repetition."""
        h = self.hash
        count = 0
        for entry in reversed(self.history):
            if entry[6] == h:  # entry[6] is old_hash
                count += 1
                if count >= 1:
                    return True
            # Stop looking past irreversible moves
            if entry[1] != NONE or entry[0] == 0:  # capture or null
                break
            mv = entry[0]
            if mv != 0:
                mb_pt = (self.mailbox[move_from(mv)] & 7) if self.mailbox[move_from(mv)] else 0
                # This is already unmade; check halfmove
                if entry[5] == 0:  # halfmove was reset
                    break
        return False

    def has_non_pawn_material(self, color):
        """Does color have any non-pawn, non-king material?"""
        return (self.piece_bb(color, KNIGHT) | self.piece_bb(color, BISHOP) |
                self.piece_bb(color, ROOK) | self.piece_bb(color, QUEEN)) != 0

    def is_draw(self):
        """Check for draws: 50-move rule, repetition, insufficient material."""
        if self.halfmove >= 100:
            return True
        if self.is_repetition():
            return True
        # Insufficient material: K vs K, KN vs K, KB vs K
        all_pieces = self.colors[WHITE] | self.colors[BLACK]
        if popcount(all_pieces) <= 3:
            if popcount(all_pieces) == 2:
                return True  # K vs K
            # KN vs K or KB vs K
            if (self.pieces[piece_index(WHITE, KNIGHT)] or
                self.pieces[piece_index(BLACK, KNIGHT)] or
                self.pieces[piece_index(WHITE, BISHOP)] or
                self.pieces[piece_index(BLACK, BISHOP)]):
                return True
        return False

    def fen(self):
        """Return FEN string for current position."""
        parts = []
        # Board
        rows = []
        for rank in range(7, -1, -1):
            empty = 0
            row = ""
            for file in range(8):
                sq = square(file, rank)
                mb = self.mailbox[sq]
                if mb == 0:
                    empty += 1
                else:
                    if empty > 0:
                        row += str(empty)
                        empty = 0
                    color = mb >> 3
                    pt = mb & 7
                    row += PIECE_TO_CHAR[(color, pt)]
            if empty > 0:
                row += str(empty)
            rows.append(row)
        parts.append('/'.join(rows))
        # Side
        parts.append('w' if self.side == WHITE else 'b')
        # Castling
        c = ""
        if self.castling & WK_CASTLE: c += 'K'
        if self.castling & WQ_CASTLE: c += 'Q'
        if self.castling & BK_CASTLE: c += 'k'
        if self.castling & BQ_CASTLE: c += 'q'
        parts.append(c if c else '-')
        # EP
        parts.append(SQUARE_NAMES[self.ep_square] if self.ep_square >= 0 else '-')
        # Halfmove, fullmove
        parts.append(str(self.halfmove))
        parts.append(str(self.fullmove))
        return ' '.join(parts)

    def __repr__(self):
        lines = []
        for rank in range(7, -1, -1):
            row = []
            for file in range(8):
                sq = square(file, rank)
                mb = self.mailbox[sq]
                if mb == 0:
                    row.append('.')
                else:
                    color = mb >> 3
                    pt = mb & 7
                    row.append(PIECE_TO_CHAR[(color, pt)])
            lines.append(f"{rank+1} {' '.join(row)}")
        lines.append("  a b c d e f g h")
        lines.append(f"FEN: {self.fen()}")
        return '\n'.join(lines)
