from __future__ import annotations

from pathlib import Path

import chess
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

import app.desktop.tactics_tab as tactics_tab_module
from app.desktop.openings import apply_opening_preference, preferred_opening_moves
from app.desktop.tactics_data import GENERAL_PUZZLES, TACTIC_PUZZLES


def test_all_tactic_puzzles_have_valid_fen_and_legal_solutions() -> None:
    assert len(TACTIC_PUZZLES) >= 24
    assert len(GENERAL_PUZZLES) == 100
    assert len({p.id for p in GENERAL_PUZZLES}) == 100
    assert len({p.fen for p in GENERAL_PUZZLES}) == 100
    assert {p.id for p in GENERAL_PUZZLES}.isdisjoint({p.id for p in TACTIC_PUZZLES})
    for puzzle in (*TACTIC_PUZZLES, *GENERAL_PUZZLES):
        board = chess.Board(puzzle.fen)
        assert board.is_valid(), f"Invalid FEN in {puzzle.id}"
        assert len(puzzle.solution) >= 1
        for idx, uci in enumerate(puzzle.solution):
            move = chess.Move.from_uci(uci)
            assert move in board.legal_moves, f"Illegal move {uci} at step {idx} of {puzzle.id}"
            board.push(move)
        if "Chiếu hết" in puzzle.category:
            assert board.is_checkmate(), f"Expected checkmate at end of {puzzle.id}"


def test_white_opening_book_limits_to_one_or_two_moves_while_in_book() -> None:
    # Italian Game after 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 -> book suggests c2c3 and d2d3 (max 2)
    board = chess.Board()
    for uci in ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5"):
        board.push_uci(uci)

    book_moves = preferred_opening_moves(board.fen(), "italian")
    assert 1 <= len(book_moves) <= 2
    assert set(book_moves) <= {"c2c3", "d2d3"}

    stockfish_suggestions = [
        {"move": "e1g1", "category": "best"},
        {"move": "b1c3", "category": "good"},
        {"move": "d2d3", "category": "good"},
        {"move": "a2a3", "category": "good"},
    ]
    filtered = apply_opening_preference(board.fen(), stockfish_suggestions, "italian")
    assert 1 <= len(filtered) <= 2
    assert all(item["reason"] == "Trong sách khai cuộc" for item in filtered)


def test_tactics_tab_solve_wrong_move_hint_and_filter(tmp_path: Path, monkeypatch) -> None:
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        tactics_tab_module,
        "QSettings",
        lambda *_args: QSettings(str(tmp_path / "tactics.ini"), QSettings.Format.IniFormat),
    )

    tab = tactics_tab_module.TacticsTab()
    try:
        # Starts on Hub view (index 0) with Đòn chiến thuật button collapsed
        assert tab._stack.currentIndex() == 0
        assert tab.tactics_section_button.text().startswith("⚔ Đòn chiến thuật")
        tab.tactics_section_button.setChecked(True)
        app.processEvents()
        assert "▾" in tab.tactics_section_button.text()
        assert tab.motif_list.count() >= 8

        # Clicking Mate motif enters Trainer view (index 1) filtered to Mate
        mate_item = next(
            tab.motif_list.item(i)
            for i in range(tab.motif_list.count())
            if tab.motif_list.item(i).data(256) == "Chiếu hết kinh điển (Mate)"
        )
        tab._motif_chosen(mate_item)
        app.processEvents()
        assert tab._stack.currentIndex() == 1
        assert len(tab._filtered_puzzles) >= 4

        # Pick first Mate puzzle and test wrong move, hint, and "Vì sao đi nước đó" on solution
        puzzle = tab._filtered_puzzles[0]
        tab.puzzle_list.setCurrentRow(0)
        app.processEvents()
        assert tab._current_puzzle.id == puzzle.id

        first_uci = puzzle.solution[0]
        wrong_move = next(
            m for m in tab._board.legal_moves if m.uci() != first_uci
        )
        tab._on_move_dropped(
            chess.square_name(wrong_move.from_square),
            chess.square_name(wrong_move.to_square),
        )
        assert tab._solved_current is False
        assert tab._wrong_attempt is True
        assert tab.next_puzzle_button.text() == "↺ Thử lại"
        assert tab.next_puzzle_button.property("wrong") is True
        assert len(tab.board._wrong_squares) == 2

        # Clicking "↺ Thử lại" undoes the wrong move and restores "Bài tiếp ⏭"
        tab.next_puzzle_button.click()
        app.processEvents()
        assert tab._wrong_attempt is False
        assert tab.next_puzzle_button.text() == "Bài tiếp ⏭"
        assert tab.board._wrong_squares == set()

        # Next button is disabled before solving, and locked puzzles cannot be selected
        assert tab.next_puzzle_button.isEnabled() is False
        assert tab.puzzle_list.item(1).text().startswith("🔒 ")
        tab._puzzle_row_selected(1)
        assert tab._current_puzzle.id == puzzle.id

        # Hint stage 1 highlights source square, stage 2 draws arrow and turns into "👁 Đáp án"
        assert not hasattr(tab, "solution_button")
        tab.hint_button.click()
        assert tab._selected_square == chess.parse_square(first_uci[:2])
        assert tab.hint_button.text() == "💡 Gợi ý"
        tab.hint_button.click()
        assert tab.board._candidate_moves == [first_uci]
        assert tab.hint_button.text() == "👁 Đáp án"

        # Clicking "👁 Đáp án" (hint_button at stage 2) explains WHY the move is played
        tab.hint_button.click()
        assert tab.explanation_label.isHidden() is False
        assert tab.explanation_label.text().startswith("Vì sao đi ")

        while not tab._solved_current:
            tab._step_solution()
        assert tab._solved_current is True
        assert tab.next_puzzle_button.isEnabled() is True

        # Clicking "Bài tiếp ⏭" after solving plays the title overlay animation for the next puzzle
        next_puzzle = tab._filtered_puzzles[1]
        tab.next_puzzle_button.click()
        app.processEvents()
        assert tab._current_puzzle.id == next_puzzle.id
        assert tab._title_overlay.isHidden() is False
        assert tab._title_overlay._title == next_puzzle.title.split(" · ")[0].strip()
        assert tab._title_overlay._color.name().lower() == (
            tab._title_overlay._DIFFICULTY_COLORS[next_puzzle.difficulty].lower()
        )
        assert tab._title_overlay._anim is not None

        # Next button is disabled again on the unsolved next puzzle
        assert tab.next_puzzle_button.isEnabled() is False

        # On the last puzzle of a specific category, solving unlocks "Đòn chiến thuật khác ⏭"
        for p in tab._filtered_puzzles[:-1]:
            tab._solved_ids.add(p.id)
        tab._populate_list()
        last_idx = len(tab._filtered_puzzles) - 1
        tab.puzzle_list.setCurrentRow(last_idx)
        app.processEvents()
        assert tab.next_puzzle_button.text() == "Đòn chiến thuật khác ⏭"
        assert tab.next_puzzle_button.isEnabled() is False
        while not tab._solved_current:
            tab._step_solution()
        assert tab.next_puzzle_button.isEnabled() is True
        prev_category = tab.category_combo.currentData()
        tab.next_puzzle_button.click()
        app.processEvents()
        assert tab.category_combo.currentData() != prev_category

        # Back button returns to Learning Hub
        tab.back_button.click()
        app.processEvents()
        assert tab._stack.currentIndex() == 0

        # Puzzle section button opens 100-puzzle mode
        assert tab.puzzle_section_button.text().startswith("🧩 Puzzle")
        tab.puzzle_section_button.click()
        app.processEvents()
        assert tab._stack.currentIndex() == 1
        assert tab._mode == "puzzle"
        assert len(tab._filtered_puzzles) == 100
        assert tab.category_combo.isHidden() is True
    finally:
        tab.close()
        tab.deleteLater()
        app.processEvents()
