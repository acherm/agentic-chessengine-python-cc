"""Move generation unit tests."""

import pytest
from engine.board import Board
from engine.movegen import gen_legal, gen_captures
from engine.types import (
    WHITE, BLACK, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    move_to_uci, move_from, move_to, move_flags, is_capture, is_promotion,
    FLAG_KINGSIDE_CASTLE, FLAG_QUEENSIDE_CASTLE, FLAG_EP_CAPTURE,
    FLAG_DOUBLE_PUSH, FLAG_PROMO_QUEEN,
)


class TestMoveCount:
    def test_start_position_has_20_moves(self):
        board = Board()
        moves = gen_legal(board)
        assert len(moves) == 20

    def test_kiwipete_has_48_moves(self):
        board = Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
        moves = gen_legal(board)
        assert len(moves) == 48


class TestCastling:
    def test_white_kingside_castle(self):
        board = Board("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1")
        moves = gen_legal(board)
        uci_moves = [move_to_uci(m) for m in moves]
        assert "e1g1" in uci_moves

    def test_white_queenside_castle(self):
        board = Board("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1")
        moves = gen_legal(board)
        uci_moves = [move_to_uci(m) for m in moves]
        assert "e1c1" in uci_moves

    def test_no_castle_through_check(self):
        # Rook on f8 attacks f1, blocking kingside castling
        board = Board("5r2/8/8/8/8/8/8/R3K2R w KQ - 0 1")
        moves = gen_legal(board)
        uci_moves = [move_to_uci(m) for m in moves]
        assert "e1g1" not in uci_moves

    def test_no_castle_in_check(self):
        # King in check
        board = Board("4r3/8/8/8/8/8/8/R3K2R w KQ - 0 1")
        moves = gen_legal(board)
        uci_moves = [move_to_uci(m) for m in moves]
        assert "e1g1" not in uci_moves
        assert "e1c1" not in uci_moves


class TestEnPassant:
    def test_en_passant_white(self):
        board = Board("rnbqkbnr/ppp1pppp/8/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3")
        moves = gen_legal(board)
        uci_moves = [move_to_uci(m) for m in moves]
        assert "e5d6" in uci_moves

    def test_en_passant_black(self):
        board = Board("rnbqkbnr/pppp1ppp/8/8/4pP2/8/PPPPP1PP/RNBQKBNR b KQkq f3 0 3")
        moves = gen_legal(board)
        uci_moves = [move_to_uci(m) for m in moves]
        assert "e4f3" in uci_moves


class TestPromotion:
    def test_promotion_generates_4_moves(self):
        board = Board("8/P7/8/8/8/8/8/4K2k w - - 0 1")
        moves = gen_legal(board)
        promo_moves = [m for m in moves if is_promotion(m)]
        assert len(promo_moves) == 4  # Q, R, B, N

    def test_promotion_capture(self):
        board = Board("1n6/P7/8/8/8/8/8/4K2k w - - 0 1")
        moves = gen_legal(board)
        promo_captures = [m for m in moves if is_promotion(m) and is_capture(m)]
        assert len(promo_captures) == 4


class TestCheckmate:
    def test_scholars_mate(self):
        board = Board("r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4")
        moves = gen_legal(board)
        assert len(moves) == 0
        assert board.is_in_check()

    def test_stalemate(self):
        # True stalemate: king trapped by pawn and opposing king
        board = Board("k7/P7/1K6/8/8/8/8/8 b - - 0 1")
        moves = gen_legal(board)
        assert len(moves) == 0
        assert not board.is_in_check()


class TestCaptures:
    def test_captures_only(self):
        board = Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
        captures = gen_captures(board)
        for move in captures:
            assert is_capture(move) or is_promotion(move), f"{move_to_uci(move)} is not a capture or promotion"
