from __future__ import annotations

from typing import Any

import chess


WHITE_OPENINGS: tuple[tuple[str, str], ...] = (
    ("Không (Mặc định)", ""),
    ("Italian Game (1.e4 e5 2.Nf3 Nc6 3.Bc4)", "italian"),
    ("Ruy Lopez (1.e4 e5 2.Nf3 Nc6 3.Bb5)", "ruy_lopez"),
    ("Queen's Gambit (1.d4 d5 2.c4)", "queens_gambit"),
    ("London System (1.d4 ... 2.Bf4 3.e3)", "london"),
    ("English Opening (1.c4)", "english"),
    ("Vienna Game (1.e4 e5 2.Nc3)", "vienna"),
    ("Scotch Game (1.e4 e5 2.Nf3 Nc6 3.d4)", "scotch"),
)

BLACK_OPENINGS: tuple[tuple[str, str], ...] = (
    ("Không (Mặc định)", ""),
    ("Sicilian Defense (1.e4 c5)", "sicilian"),
    ("French Defense (1.e4 e6 2...d5)", "french"),
    ("Caro-Kann Defense (1.e4 c6 2...d5)", "caro_kann"),
    ("King's Indian Defense (1...Nf6 2...g6 3...Bg7)", "kings_indian"),
    ("Queen's Gambit Declined (1.d4 d5 2...e6)", "queens_gambit_declined"),
    ("Scandinavian Defense (1.e4 d5)", "scandinavian"),
    ("Pirc Defense (1...d6 2...Nf6 3...g6)", "pirc"),
)


def _pos_key(board: chess.Board) -> str:
    turn_char = "w" if board.turn == chess.WHITE else "b"
    return f"{board.board_fen()} {turn_char}"


def _build_book(lines: dict[str, tuple[tuple[str, ...], ...]]) -> dict[str, dict[str, list[str]]]:
    book: dict[str, dict[str, list[str]]] = {}
    for opening_key, move_lines in lines.items():
        positions: dict[str, list[str]] = {}
        for line in move_lines:
            board = chess.Board()
            for uci in line:
                key = _pos_key(board)
                move = chess.Move.from_uci(uci)
                if move not in board.legal_moves:
                    break
                bucket = positions.setdefault(key, [])
                if uci not in bucket and len(bucket) < 2:
                    bucket.append(uci)
                board.push(move)
        book[opening_key] = positions
    return book


_WHITE_BOOK_LINES: dict[str, tuple[tuple[str, ...], ...]] = {
    "italian": (
        # Giuoco Piano: c3 or d3
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "c2c3", "g8f6", "d2d4"),
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "d2d3", "g8f6", "e1g1"),
        # Two Knights Defense
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "d2d3", "f8c5", "c2c3"),
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "f3g5", "d7d5", "e4d5"),
        # Philidor / Hungarian
        ("e2e4", "e7e5", "g1f3", "d7d6", "f1c4", "f8e7", "d2d4"),
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8e7", "d2d4"),
    ),
    "ruy_lopez": (
        # Morphy Defense (3...a6)
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "b5a4", "g8f6", "e1g1", "f8e7", "f1e1"),
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "b5a4", "d7d6", "c2c3"),
        # Berlin Defense (3...Nf6)
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "g8f6", "e1g1", "f6e4", "d2d4"),
        # Steinitz / Classical
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "d7d6", "d2d4"),
        ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "f8c5", "c2c3"),
    ),
    "queens_gambit": (
        # QGD (2...e6)
        ("d2d4", "d7d5", "c2c4", "e7e6", "b1c3", "g8f6", "c1g5", "f8e7", "e2e3"),
        ("d2d4", "d7d5", "c2c4", "e7e6", "b1c3", "g8f6", "c4d5", "e6d5", "c1g5"),
        # Slav (2...c6)
        ("d2d4", "d7d5", "c2c4", "c7c6", "g1f3", "g8f6", "b1c3"),
        ("d2d4", "d7d5", "c2c4", "c7c6", "b1c3", "g8f6", "g1f3"),
        # QGA (2...dxc4)
        ("d2d4", "d7d5", "c2c4", "d5c4", "g1f3", "g8f6", "e2e3"),
        ("d2d4", "d7d5", "c2c4", "d5c4", "e2e3", "g8f6", "f1c4"),
        # Indian (1...Nf6)
        ("d2d4", "g8f6", "c2c4", "e7e6", "b1c3"),
        ("d2d4", "g8f6", "c2c4", "g7g6", "b1c3"),
    ),
    "london": (
        ("d2d4", "d7d5", "c1f4", "g8f6", "e2e3", "e7e6", "g1f3", "f8d6", "f4g3"),
        ("d2d4", "d7d5", "c1f4", "c7c5", "e2e3", "b8c6", "c2c3"),
        ("d2d4", "d7d5", "c1f4", "c7c5", "c2c3", "b8c6", "e2e3"),
        ("d2d4", "g8f6", "c1f4", "g7g6", "e2e3", "f8g7", "g1f3"),
        ("d2d4", "g8f6", "c1f4", "e7e6", "e2e3", "d7d5", "g1f3"),
        ("d2d4", "g8f6", "c1f4", "d7d5", "e2e3"),
    ),
    "english": (
        ("c2c4", "e7e5", "b1c3", "g8f6", "g2g3", "f8b4", "f1g2"),
        ("c2c4", "e7e5", "b1c3", "b8c6", "g2g3", "g7g6", "f1g2"),
        ("c2c4", "c7c5", "b1c3", "b8c6", "g2g3", "g7g6", "f1g2"),
        ("c2c4", "g8f6", "b1c3", "e7e6", "g1f3"),
        ("c2c4", "e7e6", "b1c3", "d7d5", "d2d4"),
    ),
    "vienna": (
        ("e2e4", "e7e5", "b1c3", "g8f6", "f1c4", "f6e4", "d1h5"),
        ("e2e4", "e7e5", "b1c3", "g8f6", "f2f4", "d7d5", "f4e5"),
        ("e2e4", "e7e5", "b1c3", "b8c6", "f1c4", "f8c5", "d1g4"),
        ("e2e4", "e7e5", "b1c3", "f8c5", "f1c4", "g8f6", "d2d3"),
    ),
    "scotch": (
        ("e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4", "f3d4", "f8c5", "c1e3"),
        ("e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4", "f3d4", "f8c5", "d4c6"),
        ("e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4", "f3d4", "g8f6", "d4c6"),
    ),
}

_BLACK_BOOK_LINES: dict[str, tuple[tuple[str, ...], ...]] = {
    "sicilian": (
        ("e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4", "f3d4", "g8f6", "b1c3", "a7a6"),
        ("e2e4", "c7c5", "g1f3", "b8c6", "d2d4", "c5d4", "f3d4", "g8f6"),
        ("e2e4", "c7c5", "b1c3", "b8c6", "g2g3", "g7g6"),
    ),
    "french": (
        ("e2e4", "e7e6", "d2d4", "d7d5", "b1c3", "g8f6"),
        ("e2e4", "e7e6", "d2d4", "d7d5", "e4e5", "c7c5"),
        ("e2e4", "e7e6", "d2d4", "d7d5", "e4d5", "e6d5"),
    ),
    "caro_kann": (
        ("e2e4", "c7c6", "d2d4", "d7d5", "b1c3", "d5e4", "c3e4", "c8f5"),
        ("e2e4", "c7c6", "d2d4", "d7d5", "e4e5", "c8f5"),
        ("e2e4", "c7c6", "d2d4", "d7d5", "e4d5", "c6d5"),
    ),
    "kings_indian": (
        ("d2d4", "g8f6", "c2c4", "g7g6", "b1c3", "f8g7", "e2e4", "d7d6", "g1f3", "e8g8"),
        ("c2c4", "g8f6", "b1c3", "g7g6", "d2d4", "f8g7"),
    ),
    "queens_gambit_declined": (
        ("d2d4", "d7d5", "c2c4", "e7e6", "b1c3", "g8f6", "c1g5", "f8e7", "e2e3", "e8g8"),
        ("d2d4", "d7d5", "g1f3", "g8f6", "c2c4", "e7e6"),
    ),
    "scandinavian": (
        ("e2e4", "d7d5", "e4d5", "d8d5", "b1c3", "d5a5"),
        ("e2e4", "d7d5", "e4d5", "g8f6"),
    ),
    "pirc": (
        ("e2e4", "d7d6", "d2d4", "g8f6", "b1c3", "g7g6", "g1f3", "f8g7"),
    ),
}

_WHITE_BOOK = _build_book(_WHITE_BOOK_LINES)
_BLACK_BOOK = _build_book(_BLACK_BOOK_LINES)


def preferred_opening_moves(fen: str, opening_key: str) -> list[str]:
    if not opening_key:
        return []
    try:
        board = chess.Board(fen)
    except ValueError:
        return []
    if board.fullmove_number > 8:
        return []

    key = _pos_key(board)
    book = _WHITE_BOOK if board.turn == chess.WHITE else _BLACK_BOOK
    candidates = book.get(opening_key, {}).get(key, [])
    result: list[str] = []
    for uci in candidates:
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            continue
        if move in board.legal_moves and uci not in result:
            result.append(uci)
        if len(result) == 2:
            break
    return result


def preferred_opening_move(fen: str, opening_key: str) -> str | None:
    moves = preferred_opening_moves(fen, opening_key)
    return moves[0] if moves else None


def apply_opening_preference(
    fen: str,
    suggestions: list[dict[str, Any]],
    opening_key: str,
) -> list[dict[str, Any]]:
    book_moves = preferred_opening_moves(fen, opening_key)
    if not book_moves:
        return suggestions

    by_move = {str(item.get("move") or ""): item for item in suggestions}
    book_suggestions: list[dict[str, Any]] = []
    for index, uci in enumerate(book_moves[:2]):
        existing = by_move.get(uci)
        entry = dict(existing) if existing is not None else {"move": uci}
        entry["move"] = uci
        entry["category"] = "best" if index == 0 else "good"
        entry["reason"] = "Trong sách khai cuộc"
        book_suggestions.append(entry)
    return book_suggestions
