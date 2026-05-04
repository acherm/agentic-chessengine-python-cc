#!/usr/bin/env python3
"""Perft benchmark: measure move generation speed."""

import time
from engine.board import Board
from engine.movegen import perft

POSITIONS = [
    ("Start", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", 5),
    ("Kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 4),
    ("Position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5),
    ("Position 4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4),
    ("Position 5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 4),
    ("Position 6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4),
]

EXPECTED = {
    ("Start", 5): 4865609,
    ("Kiwipete", 4): 4085603,
    ("Position 3", 5): 674624,
    ("Position 4", 4): 422333,
    ("Position 5", 4): 2103487,
    ("Position 6", 4): 3894594,
}


def main():
    total_nodes = 0
    total_time = 0

    print(f"{'Position':<15} {'Depth':<6} {'Nodes':<12} {'Time (s)':<10} {'NPS':<12} {'Status'}")
    print("-" * 75)

    for name, fen, depth in POSITIONS:
        board = Board(fen)
        start = time.time()
        nodes = perft(board, depth)
        elapsed = time.time() - start

        nps = int(nodes / elapsed) if elapsed > 0 else 0
        expected = EXPECTED.get((name, depth))
        status = "OK" if expected and nodes == expected else f"FAIL (expected {expected})"

        print(f"{name:<15} {depth:<6} {nodes:<12} {elapsed:<10.3f} {nps:<12} {status}")

        total_nodes += nodes
        total_time += elapsed

    print("-" * 75)
    total_nps = int(total_nodes / total_time) if total_time > 0 else 0
    print(f"{'Total':<15} {'':6} {total_nodes:<12} {total_time:<10.3f} {total_nps:<12}")


if __name__ == "__main__":
    main()
