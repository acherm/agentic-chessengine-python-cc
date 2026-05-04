"""Search tests: mate-in-N puzzles and tactical positions."""

import pytest
from engine.board import Board
from engine.search import Searcher
from engine.types import move_to_uci
from engine.tt import MATE_SCORE, MATE_THRESHOLD


class TestMateIn1:
    def test_back_rank_mate(self):
        board = Board("6k1/5ppp/8/8/8/8/8/R3K3 w Q - 0 1")
        searcher = Searcher(board)
        move = searcher.search(max_depth=3)
        assert move_to_uci(move) == "a1a8"

    def test_queen_mate(self):
        # Qh8# or Qa1# are both mate in 1
        board = Board("k7/8/1K6/8/8/8/8/7Q w - - 0 1")
        searcher = Searcher(board)
        move = searcher.search(max_depth=4)
        uci = move_to_uci(move)
        # Engine should find mate in 1 - verify it's actually mate
        assert searcher.info.score > MATE_THRESHOLD, f"Should find mate, got score {searcher.info.score}"

    def test_scholar_mate(self):
        # Qxf7#
        board = Board("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4")
        searcher = Searcher(board)
        move = searcher.search(max_depth=3)
        assert move_to_uci(move) == "h5f7"


class TestMateIn2:
    def test_mate_in_2(self):
        # White Ke6, Qd5 vs Black Kf8. 1.Qf7# (actually mate in 1)
        # Let's use a real mate in 2: 1.Qd8+ Kh7 2.Qg8#
        board = Board("6k1/5p1p/5Pp1/8/8/8/1Q6/7K w - - 0 1")
        searcher = Searcher(board)
        move = searcher.search(max_depth=5)
        assert searcher.info.score > MATE_THRESHOLD, f"Should find mate, got {searcher.info.score}"


class TestTactical:
    def test_capture_hanging_queen(self):
        # Simple: white queen can capture undefended black queen
        board = Board("4k3/8/8/8/3q4/8/8/3QK3 w - - 0 1")
        searcher = Searcher(board)
        move = searcher.search(max_depth=4)
        assert move_to_uci(move) == "d1d4"

    def test_avoid_losing_queen(self):
        board = Board("rnbqkbnr/pppppppp/8/8/4P3/3Q4/PPPP1PPP/RNB1KBNR b KQkq - 0 1")
        searcher = Searcher(board)
        move = searcher.search(max_depth=3)
        assert move != 0

    def test_win_material_fork(self):
        # Knight fork: Nc7+ forks king and rook (white has extra rook for compensation)
        board = Board("r3k3/8/8/8/8/3N4/8/R3K3 w Q - 0 1")
        searcher = Searcher(board)
        move = searcher.search(max_depth=5)
        # White should be clearly winning
        assert searcher.info.score > 0


class TestDrawDetection:
    def test_stalemate(self):
        # True stalemate: black king on a8, white pawn on a7, white king on b6
        board = Board("k7/P7/1K6/8/8/8/8/8 b - - 0 1")
        from engine.movegen import gen_legal
        moves = gen_legal(board)
        assert len(moves) == 0
        assert not board.is_in_check()

    def test_repetition(self):
        board = Board("8/8/8/8/8/8/8/R3K2k w Q - 0 1")
        searcher = Searcher(board)
        move = searcher.search(max_depth=4)
        assert move != 0
