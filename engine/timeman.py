"""Time management: allocate time per move from UCI time controls."""


def allocate_time(wtime, btime, winc, binc, movestogo, side):
    """
    Calculate time to spend on this move (in seconds).

    Args:
        wtime: White time remaining in ms
        btime: Black time remaining in ms
        winc: White increment in ms
        binc: Black increment in ms
        movestogo: Moves to next time control (0 = sudden death)
        side: 0 = WHITE, 1 = BLACK

    Returns:
        Time limit in seconds.
    """
    if side == 0:
        time_left = wtime
        inc = winc
    else:
        time_left = btime
        inc = binc

    if time_left <= 0:
        return 0.1  # emergency time

    time_left_sec = time_left / 1000.0
    inc_sec = inc / 1000.0

    if movestogo > 0:
        # Allocate time for movestogo moves
        base_time = time_left_sec / (movestogo + 1)
        allocated = base_time + inc_sec * 0.8
    else:
        # Sudden death: assume ~30 moves remaining
        moves_estimate = max(20, 50 - len_game_phase_estimate(time_left_sec))
        base_time = time_left_sec / moves_estimate
        allocated = base_time + inc_sec * 0.8

    # Don't use more than 25% of remaining time
    max_time = time_left_sec * 0.25

    # Minimum time
    min_time = min(0.05, time_left_sec * 0.01)

    return max(min_time, min(allocated, max_time))


def len_game_phase_estimate(time_left_sec):
    """Rough estimate of game phase from time remaining."""
    # More time = earlier in game = more moves expected
    if time_left_sec > 300:
        return 10  # opening
    elif time_left_sec > 120:
        return 25  # middlegame
    else:
        return 40  # endgame
