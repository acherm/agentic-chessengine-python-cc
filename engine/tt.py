"""Transposition table with fixed-size array and index masking."""

# TT entry flags
TT_EXACT = 0
TT_ALPHA = 1  # Upper bound (fail-low)
TT_BETA = 2   # Lower bound (fail-high)

# Mate score constants
MATE_SCORE = 30000
MATE_THRESHOLD = MATE_SCORE - 1000


class TTEntry:
    __slots__ = ('key', 'depth', 'score', 'flag', 'best_move')

    def __init__(self):
        self.key = 0
        self.depth = 0
        self.score = 0
        self.flag = 0
        self.best_move = 0


class TranspositionTable:
    __slots__ = ('size', 'mask', 'table')

    def __init__(self, size_mb=64):
        # Each entry is ~48 bytes in Python, but we size by count
        entry_size = 48
        num_entries = (size_mb * 1024 * 1024) // entry_size
        # Round down to power of 2
        self.size = 1
        while self.size * 2 <= num_entries:
            self.size *= 2
        self.mask = self.size - 1
        self.table = [TTEntry() for _ in range(self.size)]

    def clear(self):
        for e in self.table:
            e.key = 0

    def probe(self, key):
        """Look up a position. Returns (hit, entry)."""
        idx = key & self.mask
        entry = self.table[idx]
        if entry.key == key:
            return True, entry
        return False, entry

    def store(self, key, depth, score, flag, best_move, ply):
        """Store a position in the TT. Adjusts mate scores for storage."""
        idx = key & self.mask
        entry = self.table[idx]

        # Always-replace scheme (with depth preference for same position)
        if entry.key == key and entry.depth > depth + 2:
            return  # Don't replace deeper entries for same position

        # Adjust mate scores for storage (ply-independent)
        if score > MATE_THRESHOLD:
            score += ply
        elif score < -MATE_THRESHOLD:
            score -= ply

        entry.key = key
        entry.depth = depth
        entry.score = score
        entry.flag = flag
        entry.best_move = best_move

    def retrieve_score(self, entry, alpha, beta, depth, ply):
        """Get usable score from TT entry. Returns (usable, score)."""
        if entry.depth < depth:
            return False, 0

        score = entry.score
        # Adjust mate scores for current ply
        if score > MATE_THRESHOLD:
            score -= ply
        elif score < -MATE_THRESHOLD:
            score += ply

        if entry.flag == TT_EXACT:
            return True, score
        elif entry.flag == TT_ALPHA and score <= alpha:
            return True, alpha
        elif entry.flag == TT_BETA and score >= beta:
            return True, beta

        return False, score
