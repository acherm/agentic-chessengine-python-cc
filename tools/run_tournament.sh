#!/bin/bash
# Run a cutechess-cli tournament against a reference engine
# Requires cutechess-cli to be installed

# Configuration
GAMES=100
TC="10+0.1"  # 10 seconds + 0.1 second increment
CONCURRENCY=1

# Engine paths - adjust as needed
ENGINE_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON=$(which python3)

echo "Running $GAMES game tournament..."
echo "Engine: $ENGINE_DIR/main.py"
echo "Time control: $TC"

cutechess-cli \
    -engine name=ChessPyCC cmd="$PYTHON" arg="$ENGINE_DIR/main.py" proto=uci \
    -engine name=Stockfish cmd=stockfish proto=uci option.UCI_LimitStrength=true option.UCI_Elo=1500 \
    -each tc=$TC \
    -games $GAMES \
    -concurrency $CONCURRENCY \
    -pgnout tournament.pgn \
    -recover \
    -rounds $GAMES \
    -repeat
