"""UCI protocol handler."""

import sys
import threading

from engine.board import Board, START_FEN
from engine.search import Searcher
from engine.tt import TranspositionTable, MATE_SCORE, MATE_THRESHOLD
from engine.timeman import allocate_time
from engine.types import (
    WHITE, BLACK, move_to_uci, move_from_uci, SQUARE_NAMES
)

ENGINE_NAME = "ChessPyCC"
ENGINE_AUTHOR = "ChessPyCC"


class UCI:
    def __init__(self, input_stream=None, output_stream=None):
        self.board = Board()
        self.tt = TranspositionTable(64)
        self.searcher = Searcher(self.board, self.tt)
        self.search_thread = None
        self.input_stream = input_stream or sys.stdin
        self.output_stream = output_stream or sys.stdout

    def send(self, msg):
        self.output_stream.write(msg + "\n")
        self.output_stream.flush()

    def run(self):
        """Main UCI loop."""
        while True:
            try:
                line = self.input_stream.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                self._handle_command(line)
            except EOFError:
                break
            except KeyboardInterrupt:
                break

    def _handle_command(self, line):
        tokens = line.split()
        cmd = tokens[0]

        if cmd == "uci":
            self.send(f"id name {ENGINE_NAME}")
            self.send(f"id author {ENGINE_AUTHOR}")
            self.send("option name Hash type spin default 64 min 1 max 1024")
            self.send("uciok")

        elif cmd == "isready":
            self.send("readyok")

        elif cmd == "ucinewgame":
            self.board = Board()
            self.tt.clear()
            self.searcher = Searcher(self.board, self.tt)

        elif cmd == "position":
            self._parse_position(tokens)

        elif cmd == "go":
            self._parse_go(tokens)

        elif cmd == "stop":
            if self.searcher:
                self.searcher.info.stopped = True
            if self.search_thread and self.search_thread.is_alive():
                self.search_thread.join(timeout=5)

        elif cmd == "quit":
            if self.searcher:
                self.searcher.info.stopped = True
            if self.search_thread and self.search_thread.is_alive():
                self.search_thread.join(timeout=2)
            raise SystemExit(0)

        elif cmd == "setoption":
            self._parse_option(tokens)

        elif cmd == "d":
            # Debug: print board
            print(self.board)

    def _parse_position(self, tokens):
        idx = 1
        if tokens[idx] == "startpos":
            self.board = Board()
            idx += 1
        elif tokens[idx] == "fen":
            idx += 1
            fen_parts = []
            while idx < len(tokens) and tokens[idx] != "moves":
                fen_parts.append(tokens[idx])
                idx += 1
            self.board = Board(' '.join(fen_parts))

        self.searcher = Searcher(self.board, self.tt)

        if idx < len(tokens) and tokens[idx] == "moves":
            idx += 1
            while idx < len(tokens):
                move = move_from_uci(tokens[idx], self.board)
                self.board.make_move(move)
                idx += 1

    def _parse_go(self, tokens):
        wtime = 0
        btime = 0
        winc = 0
        binc = 0
        movestogo = 0
        depth = 0
        movetime = 0
        infinite = False
        perft_depth = 0

        i = 1
        while i < len(tokens):
            if tokens[i] == "wtime":
                wtime = int(tokens[i + 1])
                i += 2
            elif tokens[i] == "btime":
                btime = int(tokens[i + 1])
                i += 2
            elif tokens[i] == "winc":
                winc = int(tokens[i + 1])
                i += 2
            elif tokens[i] == "binc":
                binc = int(tokens[i + 1])
                i += 2
            elif tokens[i] == "movestogo":
                movestogo = int(tokens[i + 1])
                i += 2
            elif tokens[i] == "depth":
                depth = int(tokens[i + 1])
                i += 2
            elif tokens[i] == "movetime":
                movetime = int(tokens[i + 1])
                i += 2
            elif tokens[i] == "infinite":
                infinite = True
                i += 1
            elif tokens[i] == "perft":
                perft_depth = int(tokens[i + 1])
                i += 2
            else:
                i += 1

        if perft_depth > 0:
            self._do_perft(perft_depth)
            return

        # Calculate time limit
        if movetime > 0:
            time_limit = movetime / 1000.0 - 0.05  # small buffer
        elif infinite or depth > 0:
            time_limit = 0
        elif wtime > 0 or btime > 0:
            time_limit = allocate_time(wtime, btime, winc, binc,
                                       movestogo, self.board.side)
        else:
            time_limit = 0
            depth = 6  # fallback

        max_depth = depth if depth > 0 else 100

        def search_thread_fn():
            def info_callback(d, score, nodes, elapsed, nps, seldepth, pv):
                pv_str = ' '.join(move_to_uci(m) for m in pv)
                # Format score
                if abs(score) > MATE_THRESHOLD:
                    if score > 0:
                        mate_in = (MATE_SCORE - score + 1) // 2
                    else:
                        mate_in = -(MATE_SCORE + score + 1) // 2
                    score_str = f"mate {mate_in}"
                else:
                    score_str = f"cp {score}"
                elapsed_ms = int(elapsed * 1000)
                self.send(f"info depth {d} seldepth {seldepth} score {score_str} "
                         f"nodes {nodes} nps {nps} time {elapsed_ms} pv {pv_str}")

            best = self.searcher.search(
                max_depth=max_depth,
                time_limit=time_limit,
                info_callback=info_callback
            )
            if best:
                self.send(f"bestmove {move_to_uci(best)}")
            else:
                self.send("bestmove 0000")

        self.search_thread = threading.Thread(target=search_thread_fn, daemon=True)
        self.search_thread.start()

    def _do_perft(self, depth):
        from engine.movegen import gen_pseudo_legal, perft
        from engine.types import move_to_uci as m2u

        board = self.board
        total = 0
        for move in gen_pseudo_legal(board):
            board.make_move(move)
            if not board.is_attacked(board.king_sq[board.side ^ 1], board.side):
                count = perft(board, depth - 1)
                total += count
                self.send(f"{m2u(move)}: {count}")
            board.unmake_move()
        self.send(f"\nNodes searched: {total}")

    def _parse_option(self, tokens):
        # setoption name Hash value 128
        if len(tokens) >= 5 and tokens[1] == "name":
            name = tokens[2]
            if name == "Hash" and tokens[3] == "value":
                size_mb = int(tokens[4])
                self.tt = TranspositionTable(size_mb)
                self.searcher = Searcher(self.board, self.tt)
