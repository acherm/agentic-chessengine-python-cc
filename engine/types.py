# Constants, enums, move encoding for chess engine

# --- Colors ---
WHITE = 0
BLACK = 1

# --- Piece types (0-based, no piece = 0) ---
NONE = 0
PAWN = 1
KNIGHT = 2
BISHOP = 3
ROOK = 4
QUEEN = 5
KING = 6

PIECE_NAMES = [None, "pawn", "knight", "bishop", "rook", "queen", "king"]
PIECE_CHARS = ".PNBRQKpnbrqk"

# Piece indices for bitboards: WHITE_PAWN=0 .. WHITE_KING=5, BLACK_PAWN=6 .. BLACK_KING=11
def piece_index(color, piece_type):
    return color * 6 + (piece_type - 1)

# --- Squares (a1=0, h8=63, little-endian rank-file mapping) ---
A1, B1, C1, D1, E1, F1, G1, H1 = range(8)
A2, B2, C2, D2, E2, F2, G2, H2 = range(8, 16)
A3, B3, C3, D3, E3, F3, G3, H3 = range(16, 24)
A4, B4, C4, D4, E4, F4, G4, H4 = range(24, 32)
A5, B5, C5, D5, E5, F5, G5, H5 = range(32, 40)
A6, B6, C6, D6, E6, F6, G6, H6 = range(40, 48)
A7, B7, C7, D7, E7, F7, G7, H7 = range(48, 56)
A8, B8, C8, D8, E8, F8, G8, H8 = range(56, 64)

SQUARE_NAMES = [
    f"{f}{r}" for r in range(1, 9) for f in "abcdefgh"
]

def square(file, rank):
    return rank * 8 + file

def file_of(sq):
    return sq & 7

def rank_of(sq):
    return sq >> 3

def square_from_name(name):
    f = ord(name[0]) - ord('a')
    r = int(name[1]) - 1
    return square(f, r)

# --- File and rank masks ---
FILE_A = 0x0101010101010101
FILE_B = FILE_A << 1
FILE_C = FILE_A << 2
FILE_D = FILE_A << 3
FILE_E = FILE_A << 4
FILE_F = FILE_A << 5
FILE_G = FILE_A << 6
FILE_H = FILE_A << 7

FILE_MASKS = [FILE_A << i for i in range(8)]

RANK_1 = 0xFF
RANK_2 = RANK_1 << 8
RANK_3 = RANK_1 << 16
RANK_4 = RANK_1 << 24
RANK_5 = RANK_1 << 32
RANK_6 = RANK_1 << 40
RANK_7 = RANK_1 << 48
RANK_8 = RANK_1 << 56

RANK_MASKS = [RANK_1 << (8 * i) for i in range(8)]

FULL_BB = (1 << 64) - 1

# --- Castling rights (bitmask) ---
WK_CASTLE = 1   # White kingside
WQ_CASTLE = 2   # White queenside
BK_CASTLE = 4   # Black kingside
BQ_CASTLE = 8   # Black queenside
ALL_CASTLING = 15

# Castling rights update mask: indexed by square, AND with current rights
# When a piece moves from/to a square, AND rights with this mask
CASTLING_RIGHTS_UPDATE = [ALL_CASTLING] * 64
CASTLING_RIGHTS_UPDATE[E1] = ALL_CASTLING & ~(WK_CASTLE | WQ_CASTLE)
CASTLING_RIGHTS_UPDATE[H1] = ALL_CASTLING & ~WK_CASTLE
CASTLING_RIGHTS_UPDATE[A1] = ALL_CASTLING & ~WQ_CASTLE
CASTLING_RIGHTS_UPDATE[E8] = ALL_CASTLING & ~(BK_CASTLE | BQ_CASTLE)
CASTLING_RIGHTS_UPDATE[H8] = ALL_CASTLING & ~BK_CASTLE
CASTLING_RIGHTS_UPDATE[A8] = ALL_CASTLING & ~BQ_CASTLE

# --- Move encoding ---
# Move = from_sq (bits 0-5) | to_sq (bits 6-11) | flags (bits 12-15)
# Flags:
FLAG_NONE = 0
FLAG_DOUBLE_PUSH = 1
FLAG_KINGSIDE_CASTLE = 2
FLAG_QUEENSIDE_CASTLE = 3
FLAG_CAPTURE = 4
FLAG_EP_CAPTURE = 5
# Promotions
FLAG_PROMO_KNIGHT = 8
FLAG_PROMO_BISHOP = 9
FLAG_PROMO_ROOK = 10
FLAG_PROMO_QUEEN = 11
FLAG_PROMO_CAPTURE_KNIGHT = 12
FLAG_PROMO_CAPTURE_BISHOP = 13
FLAG_PROMO_CAPTURE_ROOK = 14
FLAG_PROMO_CAPTURE_QUEEN = 15

def make_move(from_sq, to_sq, flags=FLAG_NONE):
    return from_sq | (to_sq << 6) | (flags << 12)

def move_from(move):
    return move & 0x3F

def move_to(move):
    return (move >> 6) & 0x3F

def move_flags(move):
    return (move >> 12) & 0xF

def is_capture(move):
    f = move_flags(move)
    return f == FLAG_CAPTURE or f == FLAG_EP_CAPTURE or f >= FLAG_PROMO_CAPTURE_KNIGHT

def is_promotion(move):
    return move_flags(move) >= FLAG_PROMO_KNIGHT

def promotion_piece(move):
    f = move_flags(move)
    if f >= FLAG_PROMO_CAPTURE_KNIGHT:
        return (f - FLAG_PROMO_CAPTURE_KNIGHT) + KNIGHT
    elif f >= FLAG_PROMO_KNIGHT:
        return (f - FLAG_PROMO_KNIGHT) + KNIGHT
    return NONE

def is_castle(move):
    f = move_flags(move)
    return f == FLAG_KINGSIDE_CASTLE or f == FLAG_QUEENSIDE_CASTLE

def move_to_uci(move):
    f = move_from(move)
    t = move_to(move)
    s = SQUARE_NAMES[f] + SQUARE_NAMES[t]
    pp = promotion_piece(move)
    if pp != NONE:
        s += "nbrq"[pp - KNIGHT]
    return s

def move_from_uci(uci_str, board):
    """Parse a UCI move string. Needs board for disambiguation of flags."""
    f = square_from_name(uci_str[0:2])
    t = square_from_name(uci_str[2:4])
    promo = NONE
    if len(uci_str) == 5:
        promo = {"n": KNIGHT, "b": BISHOP, "r": ROOK, "q": QUEEN}[uci_str[4]]

    piece = board.mailbox[f]
    captured = board.mailbox[t]
    pt = piece & 7 if piece else NONE

    # Determine flags
    if promo != NONE:
        if captured:
            flags = FLAG_PROMO_CAPTURE_KNIGHT + (promo - KNIGHT)
        else:
            flags = FLAG_PROMO_KNIGHT + (promo - KNIGHT)
    elif pt == KING and abs(file_of(f) - file_of(t)) == 2:
        if file_of(t) > file_of(f):
            flags = FLAG_KINGSIDE_CASTLE
        else:
            flags = FLAG_QUEENSIDE_CASTLE
    elif pt == PAWN and t == board.ep_square:
        flags = FLAG_EP_CAPTURE
    elif pt == PAWN and abs(rank_of(f) - rank_of(t)) == 2:
        flags = FLAG_DOUBLE_PUSH
    elif captured:
        flags = FLAG_CAPTURE
    else:
        flags = FLAG_NONE

    return make_move(f, t, flags)

# --- Piece values for MVV-LVA ---
PIECE_VALUES = [0, 100, 320, 330, 500, 900, 20000]

# Mask for 64 bits
MASK64 = (1 << 64) - 1
