"""Move ordering: TT move, MVV-LVA, killer moves, history heuristic."""

from engine.types import (
    NONE, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    move_from, move_to, move_flags, is_capture, is_promotion,
    FLAG_CAPTURE, FLAG_EP_CAPTURE, FLAG_PROMO_CAPTURE_KNIGHT,
    PIECE_VALUES,
)

# MVV-LVA table: victim_value * 10 - attacker_value
# Higher = better capture to search first
MVV_LVA = [[0] * 7 for _ in range(7)]
for _victim in range(1, 7):
    for _attacker in range(1, 7):
        MVV_LVA[_victim][_attacker] = PIECE_VALUES[_victim] * 10 - PIECE_VALUES[_attacker]

# Score thresholds for ordering
TT_MOVE_SCORE = 10_000_000
GOOD_CAPTURE_BASE = 5_000_000
KILLER_SCORE_1 = 900_000
KILLER_SCORE_2 = 800_000
COUNTER_MOVE_SCORE = 700_000

MAX_PLY = 128


class MoveOrderer:
    __slots__ = ('killers', 'history', 'counter_moves')

    def __init__(self):
        # Killer moves: 2 per ply
        self.killers = [[0, 0] for _ in range(MAX_PLY)]
        # History heuristic: [color][from][to]
        self.history = [[[0] * 64 for _ in range(64)] for _ in range(2)]
        # Counter moves: [from_sq][to_sq] -> move
        self.counter_moves = [[0] * 64 for _ in range(64)]

    def clear(self):
        for i in range(MAX_PLY):
            self.killers[i][0] = 0
            self.killers[i][1] = 0
        for c in range(2):
            for f in range(64):
                for t in range(64):
                    self.history[c][f][t] = 0
        for f in range(64):
            for t in range(64):
                self.counter_moves[f][t] = 0

    def age_history(self):
        """Halve history scores to prevent overflow."""
        for c in range(2):
            for f in range(64):
                for t in range(64):
                    self.history[c][f][t] >>= 1

    def update_killers(self, move, ply):
        if move != self.killers[ply][0]:
            self.killers[ply][1] = self.killers[ply][0]
            self.killers[ply][0] = move

    def update_history(self, color, move, depth):
        f = move_from(move)
        t = move_to(move)
        bonus = depth * depth
        self.history[color][f][t] += bonus
        # Prevent overflow
        if self.history[color][f][t] > 1_000_000:
            self.age_history()

    def update_counter_move(self, prev_move, move):
        if prev_move:
            f = move_from(prev_move)
            t = move_to(prev_move)
            self.counter_moves[f][t] = move

    def score_moves(self, board, moves, tt_move, ply, prev_move=0):
        """Return list of (score, move) sorted by score descending."""
        scored = []
        us = board.side
        for move in moves:
            if move == tt_move:
                score = TT_MOVE_SCORE
            elif is_capture(move):
                # MVV-LVA
                to_sq = move_to(move)
                from_sq = move_from(move)
                victim_mb = board.mailbox[to_sq]
                attacker_mb = board.mailbox[from_sq]
                if move_flags(move) == FLAG_EP_CAPTURE:
                    victim_pt = PAWN
                else:
                    victim_pt = victim_mb & 7 if victim_mb else PAWN
                attacker_pt = attacker_mb & 7 if attacker_mb else PAWN
                score = GOOD_CAPTURE_BASE + MVV_LVA[victim_pt][attacker_pt]
                if is_promotion(move):
                    score += 5000
            elif is_promotion(move):
                score = GOOD_CAPTURE_BASE - 1000
            elif move == self.killers[ply][0]:
                score = KILLER_SCORE_1
            elif move == self.killers[ply][1]:
                score = KILLER_SCORE_2
            elif prev_move and move == self.counter_moves[move_from(prev_move)][move_to(prev_move)]:
                score = COUNTER_MOVE_SCORE
            else:
                # History heuristic
                score = self.history[us][move_from(move)][move_to(move)]
            scored.append((score, move))
        scored.sort(reverse=True)
        return scored
