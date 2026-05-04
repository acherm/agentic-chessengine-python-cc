"""Board state tests: FEN parsing, make/unmake, Zobrist hashing."""

import pytest
from engine.board import Board, START_FEN
from engine.types import (
    WHITE, BLACK, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    E1, E8, A1, H1, A8, H8, D1, F1, D8, F8,
    WK_CASTLE, WQ_CASTLE, BK_CASTLE, BQ_CASTLE,
    make_move, move_to_uci, move_from_uci,
    FLAG_NONE, FLAG_KINGSIDE_CASTLE, FLAG_QUEENSIDE_CASTLE,
    FLAG_DOUBLE_PUSH, FLAG_CAPTURE, FLAG_EP_CAPTURE,
    FLAG_PROMO_QUEEN,
)
from engine.movegen import gen_legal


class TestFEN:
    def test_start_position(self):
        board = Board()
        assert board.fen() == START_FEN

    def test_custom_fen(self):
        fen = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
        board = Board(fen)
        assert board.fen() == fen

    def test_fen_roundtrip(self):
        fens = [
            START_FEN,
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        ]
        for fen in fens:
            board = Board(fen)
            assert board.fen() == fen


class TestMakeUnmake:
    def test_make_unmake_preserves_fen(self):
        board = Board()
        original_fen = board.fen()
        moves = gen_legal(board)
        for move in moves:
            board.make_move(move)
            board.unmake_move()
            assert board.fen() == original_fen, f"FEN mismatch after unmake of {move_to_uci(move)}"

    def test_make_unmake_kiwipete(self):
        fen = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
        board = Board(fen)
        original_fen = board.fen()
        moves = gen_legal(board)
        for move in moves:
            board.make_move(move)
            board.unmake_move()
            assert board.fen() == original_fen

    def test_castling(self):
        # Position where white can castle both sides
        board = Board("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1")
        fen_before = board.fen()
        # Kingside castle
        move_ks = make_move(E1, 6, FLAG_KINGSIDE_CASTLE)  # G1=6
        board.make_move(move_ks)
        assert board.king_sq[WHITE] == 6  # G1
        assert board.piece_on(5) == (WHITE, ROOK)  # F1
        board.unmake_move()
        assert board.fen() == fen_before


class TestZobrist:
    def test_hash_changes_after_move(self):
        board = Board()
        h0 = board.hash
        moves = gen_legal(board)
        board.make_move(moves[0])
        h1 = board.hash
        assert h0 != h1

    def test_hash_restored_after_unmake(self):
        board = Board()
        h0 = board.hash
        moves = gen_legal(board)
        for move in moves:
            board.make_move(move)
            board.unmake_move()
            assert board.hash == h0

    def test_hash_consistency(self):
        """Hash computed incrementally should match full computation."""
        board = Board()
        moves = gen_legal(board)
        board.make_move(moves[0])
        incremental = board.hash
        board._compute_hash()
        full = board.hash
        assert incremental == full

    def test_null_move_hash(self):
        board = Board()
        h0 = board.hash
        board.make_null_move()
        h1 = board.hash
        assert h0 != h1
        board.unmake_null_move()
        assert board.hash == h0


class TestBoardState:
    def test_is_in_check(self):
        # Black king in check from white queen
        board = Board("rnb1kbnr/pppp1ppp/4p3/8/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
        assert board.is_in_check()

    def test_not_in_check(self):
        board = Board()
        assert not board.is_in_check()

    def test_is_attacked(self):
        board = Board()
        # e3 is attacked by white pawn on e2
        from engine.types import E3
        assert board.is_attacked(E3, WHITE)

    def test_piece_on(self):
        board = Board()
        assert board.piece_on(E1) == (WHITE, KING)
        assert board.piece_on(E8) == (BLACK, KING)
        assert board.piece_on(24) == (None, 0)  # empty square
