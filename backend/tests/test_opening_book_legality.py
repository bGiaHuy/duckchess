from __future__ import annotations

import chess

from app.desktop.openings import (
    BLACK_OPENINGS,
    WHITE_OPENINGS,
    _BLACK_BOOK_LINES,
    _WHITE_BOOK_LINES,
)

def test_every_opening_line_is_legal_and_every_opening_has_book_entries() -> None:
    for opening_key, lines in (*_WHITE_BOOK_LINES.items(), *_BLACK_BOOK_LINES.items()):
        assert lines, opening_key
        for line in lines:
            board = chess.Board()
            for uci in line:
                move = chess.Move.from_uci(uci)
                assert move in board.legal_moves, (opening_key, uci)
                board.push(move)

    assert len(WHITE_OPENINGS) >= 20
    assert len(BLACK_OPENINGS) >= 20
    assert all(key and any(key in book for book in (_WHITE_BOOK_LINES, _BLACK_BOOK_LINES))
               for _, key in (*WHITE_OPENINGS[1:], *BLACK_OPENINGS[1:]))