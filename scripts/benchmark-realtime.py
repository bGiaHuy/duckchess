from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from pathlib import Path

import chess


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.game import GameState  # noqa: E402


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def summary(values: list[float]) -> dict[str, float | int]:
    return {
        "n": len(values),
        "median": round(statistics.median(values), 3),
        "p95": round(percentile(values, 0.95), 3),
        "max": round(max(values), 3),
    }


def random_position(rng: random.Random) -> chess.Board:
    while True:
        board = chess.Board()
        for _ in range(rng.randint(0, 70)):
            if board.is_game_over():
                break
            board.push(rng.choice(tuple(board.legal_moves)))
        if not board.is_game_over():
            return board


def target_after(
    board: chess.Board,
    plies: int,
    rng: random.Random,
) -> tuple[chess.Board, tuple[chess.Move, ...]]:
    for _attempt in range(100):
        candidate = board.copy(stack=False)
        moves: list[chess.Move] = []
        for _ in range(plies):
            legal = tuple(candidate.legal_moves)
            if not legal:
                break
            move = rng.choice(legal)
            candidate.push(move)
            moves.append(move)
        if len(moves) == plies and int(candidate.occupied) != int(board.occupied):
            return candidate, tuple(moves)
    raise RuntimeError("Không tạo được vị trí benchmark phù hợp")


def run(samples: int, seed: int) -> dict[str, object]:
    rng = random.Random(seed)
    exact_times: dict[int, list[float]] = {1: [], 2: []}
    occupancy_times: dict[int, list[float]] = {1: [], 2: []}
    exact_failures = 0
    occupancy_failures = 0

    for index in range(samples):
        plies = 1 if index % 2 == 0 else 2
        before = random_position(rng)
        target, moves = target_after(before, plies, rng)
        highlighted = (moves[-1].from_square, moves[-1].to_square)

        exact = GameState(before.fen())
        started = time.perf_counter()
        exact_result = exact.reconcile_piece_placement(
            target.board_fen(),
            highlighted_squares=highlighted,
            max_plies=plies,
        )
        exact_times[plies].append((time.perf_counter() - started) * 1000)
        if exact_result.snapshot.fen != target.fen():
            exact_failures += 1

        occupancy = GameState(before.fen())
        started = time.perf_counter()
        occupancy_result = occupancy.reconcile_occupancy(
            int(target.occupied),
            highlighted_squares=highlighted,
            observed_board_fen=target.board_fen(),
            max_piece_mismatches=0,
            max_plies=plies,
        )
        occupancy_times[plies].append((time.perf_counter() - started) * 1000)
        if occupancy_result.snapshot.fen != target.fen():
            occupancy_failures += 1

    return {
        "seed": seed,
        "counts": {
            "positions": samples,
            "exact_failures": exact_failures,
            "occupancy_failures": occupancy_failures,
        },
        "exact_one_ply_ms": summary(exact_times[1]),
        "exact_two_ply_ms": summary(exact_times[2]),
        "occupancy_one_ply_ms": summary(occupancy_times[1]),
        "occupancy_two_ply_ms": summary(occupancy_times[2]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=996)
    parser.add_argument("--seed", type=int, default=20261020)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "build" / "realtime-performance-report.json",
    )
    args = parser.parse_args()
    report = run(max(2, args.samples), args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if any(report["counts"][key] for key in ("exact_failures", "occupancy_failures")) else 0


if __name__ == "__main__":
    raise SystemExit(main())
