"""Search: iterative deepening, alpha-beta, PVS, null-move pruning, LMR, quiescence."""

import time

from engine.types import (
    WHITE, BLACK, NONE, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    move_from, move_to, move_flags, move_to_uci,
    is_capture, is_promotion, is_castle,
    FLAG_NONE, PIECE_VALUES,
)
from engine.movegen import gen_pseudo_legal, gen_legal, gen_captures
from engine.evaluate import evaluate
from engine.tt import TranspositionTable, TT_EXACT, TT_ALPHA, TT_BETA, MATE_SCORE, MATE_THRESHOLD
from engine.movorder import MoveOrderer, MAX_PLY
from engine.bitboard import popcount

# LMR reduction table
LMR_TABLE = [[0] * 64 for _ in range(64)]
for _d in range(1, 64):
    for _m in range(1, 64):
        LMR_TABLE[_d][_m] = max(0, int(0.75 + 0.56 * (_d ** 0.5) * (_m ** 0.5) - 0.3))

# Futility margins
FUTILITY_MARGIN = [0, 150, 300, 450]

# Razoring margin
RAZOR_MARGIN = 300

# Aspiration window
ASP_WINDOW = 25

MAX_DEPTH = 100


class SearchInfo:
    """Holds search state and statistics."""
    __slots__ = (
        'nodes', 'start_time', 'time_limit', 'max_depth',
        'stopped', 'pv', 'score', 'seldepth',
    )

    def __init__(self):
        self.nodes = 0
        self.start_time = 0
        self.time_limit = 0
        self.max_depth = MAX_DEPTH
        self.stopped = False
        self.pv = []
        self.score = 0
        self.seldepth = 0


class Searcher:
    __slots__ = ('board', 'tt', 'orderer', 'info', 'pv_table', 'pv_length',
                 'prev_move_stack')

    def __init__(self, board, tt=None):
        self.board = board
        self.tt = tt or TranspositionTable(64)
        self.orderer = MoveOrderer()
        self.info = SearchInfo()
        # PV table: pv_table[ply] = list of moves
        self.pv_table = [[] for _ in range(MAX_PLY + 1)]
        self.pv_length = [0] * (MAX_PLY + 1)
        self.prev_move_stack = [0] * (MAX_PLY + 1)

    def _check_time(self):
        if self.info.nodes & 2047 == 0:
            if self.info.time_limit > 0:
                elapsed = time.time() - self.info.start_time
                if elapsed >= self.info.time_limit:
                    self.info.stopped = True

    def search(self, max_depth=MAX_DEPTH, time_limit=0, info_callback=None):
        """Iterative deepening search. Returns best move."""
        self.info = SearchInfo()
        self.info.max_depth = min(max_depth, MAX_DEPTH)
        self.info.time_limit = time_limit
        self.info.start_time = time.time()
        self.orderer.clear()

        best_move = 0
        alpha = -MATE_SCORE
        beta = MATE_SCORE

        # Get legal moves first to handle no-move cases
        legal_moves = gen_legal(self.board)
        if not legal_moves:
            return 0
        if len(legal_moves) == 1:
            return legal_moves[0]

        best_move = legal_moves[0]

        for depth in range(1, self.info.max_depth + 1):
            self.info.seldepth = 0

            # Aspiration windows (starting from depth 4)
            if depth >= 4:
                alpha = self.info.score - ASP_WINDOW
                beta = self.info.score + ASP_WINDOW
                score = self._alpha_beta(alpha, beta, depth, 0, True)

                if self.info.stopped:
                    break

                # Widen window if needed
                if score <= alpha or score >= beta:
                    alpha = -MATE_SCORE
                    beta = MATE_SCORE
                    score = self._alpha_beta(alpha, beta, depth, 0, True)

                    if self.info.stopped:
                        break
            else:
                score = self._alpha_beta(-MATE_SCORE, MATE_SCORE, depth, 0, True)

                if self.info.stopped:
                    break

            self.info.score = score

            # Extract PV from TT
            pv = self._extract_pv(depth)
            if pv:
                best_move = pv[0]
                self.info.pv = pv

            if info_callback:
                elapsed = time.time() - self.info.start_time
                nps = int(self.info.nodes / elapsed) if elapsed > 0 else 0
                info_callback(depth, score, self.info.nodes, elapsed, nps,
                              self.info.seldepth, pv)

            # Stop if we found a forced mate
            if abs(score) > MATE_THRESHOLD:
                break

            # Time management: if we've used more than half our time, stop
            if time_limit > 0:
                elapsed = time.time() - self.info.start_time
                if elapsed > time_limit * 0.5:
                    break

        return best_move

    def _extract_pv(self, max_length):
        """Extract principal variation from TT."""
        pv = []
        board = self.board
        seen = set()
        for _ in range(max_length):
            h = board.hash
            if h in seen:
                break
            seen.add(h)
            hit, entry = self.tt.probe(h)
            if not hit or entry.best_move == 0:
                break
            pv.append(entry.best_move)
            board.make_move(entry.best_move)
        # Unmake all
        for _ in range(len(pv)):
            board.unmake_move()
        return pv

    def _alpha_beta(self, alpha, beta, depth, ply, is_pv):
        """Alpha-beta search with PVS, null-move pruning, LMR."""
        board = self.board
        info = self.info

        info.nodes += 1
        self._check_time()
        if info.stopped:
            return 0

        if ply > info.seldepth:
            info.seldepth = ply

        # Draw detection
        if ply > 0 and board.is_draw():
            return 0

        # Mate distance pruning
        if ply > 0:
            mate_alpha = max(alpha, -MATE_SCORE + ply)
            mate_beta = min(beta, MATE_SCORE - ply - 1)
            if mate_alpha >= mate_beta:
                return mate_alpha

        # Enter quiescence at depth 0
        if depth <= 0:
            return self._quiescence(alpha, beta, ply)

        in_check = board.is_in_check()
        if in_check:
            depth += 1  # Check extension

        # TT probe
        tt_move = 0
        hit, entry = self.tt.probe(board.hash)
        if hit:
            tt_move = entry.best_move
            if ply > 0 and not is_pv:
                usable, tt_score = self.tt.retrieve_score(entry, alpha, beta, depth, ply)
                if usable:
                    return tt_score

        # Static eval for pruning
        static_eval = evaluate(board) if not in_check else -MATE_SCORE

        # Razoring
        if (not is_pv and not in_check and depth <= 2
                and static_eval + RAZOR_MARGIN < alpha):
            score = self._quiescence(alpha, beta, ply)
            if score <= alpha:
                return score

        # Null-move pruning
        if (not is_pv and not in_check and depth >= 3
                and board.has_non_pawn_material(board.side)
                and static_eval >= beta):
            R = 3 + depth // 6
            board.make_null_move()
            self.prev_move_stack[ply] = 0
            score = -self._alpha_beta(-beta, -beta + 1, depth - R - 1, ply + 1, False)
            board.unmake_null_move()
            if info.stopped:
                return 0
            if score >= beta:
                if score > MATE_THRESHOLD:
                    score = beta
                return score

        # Futility pruning condition
        futility_prunable = (not is_pv and not in_check and depth <= 3
                             and static_eval + FUTILITY_MARGIN[depth] <= alpha)

        # Generate and order moves
        moves = gen_pseudo_legal(board)
        prev_move = self.prev_move_stack[ply - 1] if ply > 0 else 0
        scored_moves = self.orderer.score_moves(board, moves, tt_move, ply, prev_move)

        best_score = -MATE_SCORE
        best_move = 0
        legal_count = 0
        quiets_searched = []

        for _, move in scored_moves:
            board.make_move(move)

            # Legality check
            if board.is_attacked(board.king_sq[board.side ^ 1], board.side):
                board.unmake_move()
                continue

            legal_count += 1
            self.prev_move_stack[ply] = move

            # Futility pruning: skip quiet moves that can't raise alpha
            if (futility_prunable and legal_count > 1
                    and not is_capture(move) and not is_promotion(move)):
                if not board.is_in_check():
                    board.unmake_move()
                    continue

            # Late move reductions
            reduction = 0
            if (depth >= 3 and legal_count > 1 and not in_check
                    and not is_capture(move) and not is_promotion(move)):
                reduction = LMR_TABLE[min(depth, 63)][min(legal_count, 63)]
                if is_pv:
                    reduction = max(0, reduction - 1)
                # Reduce less for killer moves
                if (move == self.orderer.killers[ply][0] or
                        move == self.orderer.killers[ply][1]):
                    reduction = max(0, reduction - 1)
                # Don't reduce into qsearch
                reduction = min(reduction, depth - 2)

            # PVS
            if legal_count == 1:
                score = -self._alpha_beta(-beta, -alpha, depth - 1, ply + 1, is_pv)
            else:
                # Search with reductions
                score = -self._alpha_beta(-(alpha + 1), -alpha,
                                          depth - 1 - reduction, ply + 1, False)
                # Re-search without reductions if it might be better
                if score > alpha and reduction > 0:
                    score = -self._alpha_beta(-(alpha + 1), -alpha,
                                              depth - 1, ply + 1, False)
                # Full window re-search in PV nodes
                if score > alpha and score < beta and is_pv:
                    score = -self._alpha_beta(-beta, -alpha,
                                              depth - 1, ply + 1, True)

            board.unmake_move()

            if info.stopped:
                return 0

            if score > best_score:
                best_score = score
                best_move = move

                if score > alpha:
                    alpha = score
                    if score >= beta:
                        # Beta cutoff
                        if not is_capture(move):
                            self.orderer.update_killers(move, ply)
                            self.orderer.update_history(board.side, move, depth)
                            self.orderer.update_counter_move(prev_move, move)
                            # Penalize quiets that didn't cause cutoff
                            for q in quiets_searched:
                                f, t = move_from(q), move_to(q)
                                self.orderer.history[board.side][f][t] -= depth * depth // 2
                        break

            if not is_capture(move):
                quiets_searched.append(move)

        # Checkmate or stalemate
        if legal_count == 0:
            if in_check:
                return -MATE_SCORE + ply
            return 0  # Stalemate

        # Store in TT
        if not info.stopped:
            if best_score >= beta:
                flag = TT_BETA
            elif best_score > alpha - 1:  # PV node improvement
                flag = TT_EXACT
            else:
                flag = TT_ALPHA
            self.tt.store(board.hash, depth, best_score, flag, best_move, ply)

        return best_score

    def _quiescence(self, alpha, beta, ply):
        """Quiescence search: only captures and promotions."""
        board = self.board
        info = self.info

        info.nodes += 1
        self._check_time()
        if info.stopped:
            return 0

        if ply > info.seldepth:
            info.seldepth = ply

        stand_pat = evaluate(board)

        if stand_pat >= beta:
            return beta

        # Delta pruning
        BIG_DELTA = PIECE_VALUES[QUEEN] + 200
        if stand_pat + BIG_DELTA < alpha:
            return alpha

        if stand_pat > alpha:
            alpha = stand_pat

        moves = gen_captures(board)
        # Simple ordering: MVV-LVA
        scored = []
        for move in moves:
            to_sq = move_to(move)
            from_sq = move_from(move)
            victim_mb = board.mailbox[to_sq]
            attacker_mb = board.mailbox[from_sq]
            victim_pt = victim_mb & 7 if victim_mb else PAWN
            attacker_pt = attacker_mb & 7 if attacker_mb else PAWN
            score = PIECE_VALUES[victim_pt] * 10 - PIECE_VALUES[attacker_pt]
            if is_promotion(move):
                score += 5000
            scored.append((score, move))
        scored.sort(reverse=True)

        for _, move in scored:
            # SEE-like delta pruning
            to_sq = move_to(move)
            victim_mb = board.mailbox[to_sq]
            if victim_mb:
                capture_value = PIECE_VALUES[victim_mb & 7]
            elif move_flags(move) == 5:  # EP
                capture_value = PIECE_VALUES[PAWN]
            else:
                capture_value = 0

            if stand_pat + capture_value + 200 < alpha and not is_promotion(move):
                continue

            board.make_move(move)
            if board.is_attacked(board.king_sq[board.side ^ 1], board.side):
                board.unmake_move()
                continue

            score = -self._quiescence(-beta, -alpha, ply + 1)
            board.unmake_move()

            if info.stopped:
                return 0

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha
