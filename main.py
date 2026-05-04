#!/usr/bin/env python3
"""ChessPyCC — A UCI chess engine written in Python."""

from engine.uci import UCI

if __name__ == "__main__":
    uci = UCI()
    uci.run()
