from pathlib import Path

import chess
import cv2
import numpy as np
import pytest

from app.vision import BoardRecognition, CalibrationError, TemplateRecognizer


PIECE_COLORS = {
    "P": (230, 230, 230),
    "N": (210, 210, 210),
    "B": (190, 190, 190),
    "R": (170, 170, 170),
    "Q": (150, 150, 150),
    "K": (130, 130, 130),
    "p": (100, 100, 100),
    "n": (85, 85, 85),
    "b": (70, 70, 70),
    "r": (55, 55, 55),
    "q": (40, 40, 40),
    "k": (25, 25, 25),
}

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def render_board(
    board: chess.Board,
    size: int = 512,
    orientation: str = "white",
) -> np.ndarray:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    step = size // 8
    for row in range(8):
        for col in range(8):
            color = (180, 205, 225) if (row + col) % 2 == 0 else (80, 115, 145)
            image[row * step : (row + 1) * step, col * step : (col + 1) * step] = color
            square = (
                chess.square(col, 7 - row)
                if orientation == "white"
                else chess.square(7 - col, row)
            )
            piece = board.piece_at(square)
            if piece:
                center = (col * step + step // 2, row * step + step // 2)
                radius = 8 + "PNBRQKpnbrqk".index(piece.symbol())
                cv2.circle(image, center, radius, PIECE_COLORS[piece.symbol()], -1)
                cv2.putText(
                    image,
                    piece.symbol(),
                    (center[0] - 9, center[1] + 7),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (0, 0, 255),
                    2,
                    cv2.LINE_AA,
                )
    return image


def test_calibration_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "calibration.npz"
    image = render_board(chess.Board())
    recognizer = TemplateRecognizer(path)

    metadata = recognizer.calibrate(image, chess.STARTING_FEN, "white")
    result = recognizer.recognize(image)

    assert metadata["orientation"] == "white"
    assert result.board_fen == chess.Board().board_fen()
    assert path.exists()

    loaded = TemplateRecognizer(path)
    assert loaded.recognize(image).board_fen == chess.Board().board_fen()


def test_recognizes_a_legal_move_after_calibration(tmp_path: Path) -> None:
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(render_board(chess.Board()), chess.STARTING_FEN, "white")
    moved = chess.Board()
    moved.push_uci("e2e4")

    result = recognizer.recognize(render_board(moved))

    assert result.board_fen == moved.board_fen()


def test_orientation_change_preserves_piece_templates_and_reads_black_view(
    tmp_path: Path,
) -> None:
    path = tmp_path / "calibration.npz"
    start = chess.Board()
    recognizer = TemplateRecognizer(path)

    recognizer.calibrate(render_board(start), chess.STARTING_FEN, "white")
    prototypes = {
        label: samples.copy()
        for label, samples in recognizer._prototypes.items()
    }
    recognizer.set_orientation("black")

    moved = chess.Board()
    moved.push_uci("d2d4")
    result = recognizer.recognize(render_board(moved, orientation="black"))

    assert recognizer.orientation == "black"
    assert result.board_fen == moved.board_fen()
    assert prototypes.keys() == recognizer._prototypes.keys()
    for label, samples in prototypes.items():
        np.testing.assert_array_equal(samples, recognizer._prototypes[label])


def test_legacy_start_calibration_can_be_reoriented_without_visual_samples(
    tmp_path: Path,
) -> None:
    path = tmp_path / "calibration.npz"
    start = chess.Board()
    recognizer = TemplateRecognizer(path)
    recognizer.calibrate(render_board(start), chess.STARTING_FEN, "white")

    with np.load(path, allow_pickle=False) as saved:
        legacy = {key: saved[key] for key in saved.files if key != "visual_samples"}
    np.savez_compressed(path, **legacy)

    loaded = TemplateRecognizer(path)
    loaded.set_orientation("black")
    moved = chess.Board()
    moved.push_uci("d2d4")

    assert loaded.recognize(
        render_board(moved, orientation="black")
    ).board_fen == moved.board_fen()


def test_real_black_view_survives_orientation_switch_and_tracks_occupancy(
    tmp_path: Path,
) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    current = cv2.imread(
        str(FIXTURE_DIR / "black_view_after_nc3_d5_nf3.png")
    )
    assert start is not None and current is not None
    expected = "rnbqkbnr/ppp1pppp/8/3p4/8/2N2N2/PPPPPPPP/R1BQKB1R"
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(start, chess.STARTING_FEN, "white")

    recognizer.set_orientation("black")
    result = recognizer.recognize(current)
    occupancy = recognizer.recognize_occupancy(current)
    colors = recognizer.recognize_piece_colors(current)

    assert result.board_fen == expected
    assert result.confidence > 0.9
    assert occupancy.occupied == chess.Board(f"{expected} w - - 0 1").occupied
    assert occupancy.confidence > 0.9
    highlighted = recognizer.infer_highlighted_squares(current)
    assert highlighted is not None
    assert {chess.square_name(square) for square in highlighted} == {"b1", "c3"}


def test_screenshot_regression_reads_c3_as_a_white_knight(
    tmp_path: Path,
) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    current = cv2.imread(
        str(FIXTURE_DIR / "regressions" / "c3-knight-misread-board.png")
    )
    assert start is not None and current is not None
    expected = (
        "rnbqkb1r/pp3ppp/2p2n2/3p2B1/3QP3/2N3P1/"
        "PPP2P1P/R3KBNR"
    )
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(start, chess.STARTING_FEN, "white")
    recognizer.set_orientation("black")

    result = recognizer.recognize(current)
    occupancy = recognizer.recognize_occupancy(current)
    colors = recognizer.recognize_piece_colors(current)

    assert result.board_fen == expected
    assert result.confidence > 0.9
    assert occupancy.occupied == chess.Board(f"{expected} b - - 0 1").occupied
    assert occupancy.confidence > 0.9
    expected_board = chess.Board(f"{expected} b - - 0 1")
    assert colors.white == expected_board.occupied_co[chess.WHITE]
    assert colors.black == expected_board.occupied_co[chess.BLACK]
    assert colors.occupied == occupancy.occupied
    assert colors.confidence > 0.9
    assert recognizer.infer_highlighted_move(
        current,
        result.board_fen,
    ) == ("c1g5", chess.WHITE)


def test_piece_color_reader_matches_real_unreachable_board(tmp_path: Path) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    current = cv2.imread(
        str(
            FIXTURE_DIR
            / "regressions"
            / "unreachable-correct-board-live-region.png"
        )
    )
    assert start is not None and current is not None
    expected = "8/5p1p/6pk/4R3/pP1r1P1P/2K1R1P1/3r4/8"
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(start, chess.STARTING_FEN, "white")
    recognizer.set_orientation("black")

    pieces = recognizer.recognize(current)
    occupancy = recognizer.recognize_occupancy(current)
    colors = recognizer.recognize_piece_colors(current)
    board = chess.Board(f"{expected} b - - 0 1")

    assert pieces.board_fen == expected
    assert colors.white == board.occupied_co[chess.WHITE]
    assert colors.black == board.occupied_co[chess.BLACK]
    assert colors.occupied == occupancy.occupied == board.occupied
    assert min(pieces.confidence, occupancy.confidence, colors.confidence) > 0.9
    assert recognizer.infer_highlighted_move(current, expected) == (
        "a3b4",
        chess.WHITE,
    )


def test_calibration_corrects_a_reversed_requested_orientation(
    tmp_path: Path,
) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    assert start is not None
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")

    metadata = recognizer.calibrate(start, chess.STARTING_FEN, "black")

    assert metadata["requested_orientation"] == "black"
    assert metadata["orientation"] == "white"
    assert metadata["orientation_corrected"] is True
    assert recognizer.recognize(start).board_fen == chess.Board().board_fen()


def test_raw_piece_colors_survive_a_poisoned_legacy_color_mapping(
    tmp_path: Path,
) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    current = cv2.imread(
        str(FIXTURE_DIR / "regressions" / "white-view-color-orientation-drift.png")
    )
    assert start is not None and current is not None
    expected = "rnbqkbnr/ppp2ppp/3p4/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R"
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(start, chess.STARTING_FEN, "white")

    # Simulate a legacy file whose white and black labels were swapped by an
    # old direction-change implementation. The independent raw colour reader
    # must not inherit that corruption.
    original = {label: samples.copy() for label, samples in recognizer._prototypes.items()}
    for label in tuple("PNBRQKpnbrqk"):
        opposite = label.swapcase()
        recognizer._prototypes[label] = original[opposite]

    occupancy = recognizer.recognize_occupancy(current)
    colors = recognizer.recognize_piece_colors(current)
    board = chess.Board(f"{expected} w - - 0 1")

    assert colors.white == board.occupied_co[chess.WHITE]
    assert colors.black == board.occupied_co[chess.BLACK]
    assert colors.occupied == occupancy.occupied == board.occupied


def test_calibration_trims_small_dark_selection_border(tmp_path: Path) -> None:
    board = chess.Board()
    image = render_board(board)
    bordered = cv2.copyMakeBorder(
        image,
        8,
        8,
        20,
        4,
        cv2.BORDER_CONSTANT,
        value=(10, 10, 10),
    )
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")

    metadata = recognizer.calibrate(bordered, chess.STARTING_FEN, "white")

    assert metadata["board_fen"] == board.board_fen()
    assert recognizer.recognize(bordered).board_fen == board.board_fen()


def test_failed_recalibration_preserves_previous_working_templates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "calibration.npz"
    image = render_board(chess.Board())
    recognizer = TemplateRecognizer(path)
    recognizer.calibrate(image, chess.STARTING_FEN, "white")
    saved = path.read_bytes()

    failed_check = BoardRecognition("8/8/8/8/8/8/8/8", 0, "white", (), ())
    with monkeypatch.context() as patcher:
        patcher.setattr(recognizer, "recognize", lambda _image: failed_check)
        with pytest.raises(CalibrationError):
            recognizer.calibrate(image, chess.STARTING_FEN, "white")

    assert path.read_bytes() == saved
    assert recognizer.metadata["fen"] == chess.STARTING_FEN
    assert recognizer.recognize(image).board_fen == chess.Board().board_fen()


def test_calibration_rejects_fen_that_has_wrong_occupied_squares(
    tmp_path: Path,
) -> None:
    image = render_board(chess.Board())
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    moved = chess.Board()
    moved.push_uci("e2e4")

    with pytest.raises(CalibrationError, match="FEN không khớp hình bàn cờ"):
        recognizer.calibrate(image, moved.fen(), "white")


def test_calibration_rejects_start_fen_for_real_e4_e6_image(
    tmp_path: Path,
) -> None:
    image = cv2.imread(str(FIXTURE_DIR / "new_theme_after_e4_d5.png"))
    assert image is not None
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")

    with pytest.raises(CalibrationError, match="FEN không khớp hình bàn cờ"):
        recognizer.calibrate(image, chess.STARTING_FEN, "white")


def test_calibrates_from_midgame_with_missing_piece_classes(tmp_path: Path) -> None:
    path = tmp_path / "calibration.npz"
    fen = "r7/r6p/6p1/Pp1k4/1p1pR3/3P4/2P3PP/4R1K1 w - - 0 1"
    board = chess.Board(fen)
    recognizer = TemplateRecognizer(path)

    metadata = recognizer.calibrate(render_board(board), fen, "white")

    assert metadata["missing_classes"] == ["N", "B", "Q", "n", "b", "q"]
    assert recognizer.recognize(render_board(board)).board_fen == board.board_fen()

    board.push_uci("e4e6")
    assert recognizer.recognize(render_board(board)).board_fen == board.board_fen()

    loaded = TemplateRecognizer(path)
    assert loaded.metadata["missing_classes"] == metadata["missing_classes"]
    board.push_uci("b4b3")
    assert loaded.recognize(render_board(board)).board_fen == board.board_fen()


def test_lichess_highlights_do_not_change_piece_identity(tmp_path: Path) -> None:
    before_fen = "3r2k1/p4p1p/2p1p1p1/2n5/4q3/1PQ5/PB3P1P/R6K w - - 0 1"
    after_board_fen = "3r2k1/p6p/2p1ppp1/2n5/4q3/1PQ2P2/PB5P/R6K"
    before = cv2.imread(str(FIXTURE_DIR / "lichess_before.png"))
    after = cv2.imread(str(FIXTURE_DIR / "lichess_after_f3_f6.png"))
    assert before is not None and after is not None
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")

    recognizer.calibrate(before, before_fen, "white")
    result = recognizer.recognize(after)

    assert result.board_fen == after_board_fen
    assert result.confidence > 0.9


def test_new_theme_survives_small_dark_page_margins_and_move_highlights(
    tmp_path: Path,
) -> None:
    before = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    after = cv2.imread(str(FIXTURE_DIR / "new_theme_after_e4_d5.png"))
    assert before is not None and after is not None
    before = cv2.copyMakeBorder(
        before, 5, 4, 5, 4, cv2.BORDER_CONSTANT, value=(45, 45, 45)
    )
    after = cv2.copyMakeBorder(
        after, 3, 6, 4, 5, cv2.BORDER_CONSTANT, value=(45, 45, 45)
    )
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")

    recognizer.calibrate(before, chess.STARTING_FEN, "white")
    result = recognizer.recognize(after)

    assert result.board_fen == "rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR"
    assert result.confidence > 0.9


def test_detects_standard_start_by_occupancy_across_a_new_theme() -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    after_opening_moves = cv2.imread(
        str(FIXTURE_DIR / "new_theme_after_e4_d5.png")
    )
    midgame = cv2.imread(str(FIXTURE_DIR / "lichess_before.png"))
    assert start is not None and after_opening_moves is not None and midgame is not None

    assert TemplateRecognizer.looks_like_standard_start(start)
    assert not TemplateRecognizer.looks_like_standard_start(after_opening_moves)
    assert not TemplateRecognizer.looks_like_standard_start(midgame)


def test_infers_last_move_from_board_highlights(tmp_path: Path) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    after_opening_moves = cv2.imread(
        str(FIXTURE_DIR / "new_theme_after_e4_d5.png")
    )
    long_game = cv2.imread(str(FIXTURE_DIR / "long_game_after_d7_b6.png"))
    later_game = cv2.imread(str(FIXTURE_DIR / "long_game_after_b4_c5.png"))
    assert (
        start is not None
        and after_opening_moves is not None
        and long_game is not None
        and later_game is not None
    )
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(start, chess.STARTING_FEN, "white")

    opening = recognizer.recognize(after_opening_moves)
    assert recognizer.infer_highlighted_move(
        after_opening_moves, opening.board_fen
    ) == ("d7d5", chess.BLACK)

    long_position = recognizer.recognize(long_game)
    assert recognizer.infer_highlighted_move(
        long_game, long_position.board_fen
    ) == ("d7b6", chess.BLACK)

    later_position = recognizer.recognize(later_game)
    assert later_position.board_fen == (
        "3k1b2/p4p1p/p3p3/2P2p2/5n2/2P3N1/P4PrP/4K2R"
    )
    assert recognizer.infer_highlighted_move(
        later_game, later_position.board_fen
    ) == ("f6f5", chess.BLACK)
    assert recognizer.infer_highlighted_move(start, chess.Board().board_fen()) is None


def test_highlight_turn_uses_independent_occupancy_and_piece_color(
    tmp_path: Path,
) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    current = cv2.imread(str(FIXTURE_DIR / "new_theme_after_e4_d5.png"))
    assert start is not None and current is not None
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(start, chess.STARTING_FEN, "white")

    occupancy = recognizer.recognize_occupancy(current)
    colors = recognizer.recognize_piece_colors(current)

    assert recognizer.infer_highlighted_transition(
        current,
        occupancy.occupied,
        colors.white,
        colors.black,
    ) == ("d7d5", chess.BLACK)


def test_highlight_reader_ignores_large_piece_like_center_outlier(
    tmp_path: Path,
) -> None:
    current = cv2.imread(str(FIXTURE_DIR / "new_theme_after_e4_d5.png"))
    assert current is not None
    current = cv2.resize(current, (576, 576), interpolation=cv2.INTER_AREA)
    # Reproduce a large king/piece graphic covering most of an unrelated tile.
    step = 72
    row, column = 7, 1
    current[
        row * step + 10 : (row + 1) * step - 10,
        column * step + 10 : (column + 1) * step - 10,
    ] = (20, 20, 20)
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")

    highlighted = recognizer.infer_highlighted_squares(current)

    assert highlighted is not None
    assert {chess.square_name(square) for square in highlighted} == {"d7", "d5"}


def test_locates_board_inside_a_loose_animated_region() -> None:
    board = cv2.imread(str(FIXTURE_DIR / "new_theme_after_e4_d5.png"))
    assert board is not None
    board = cv2.resize(board, (560, 560), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((1013, 1013, 3), dtype=np.uint8)
    # Deliberately noisy surroundings model subtitles/video around the board.
    gradient = np.linspace(0, 90, canvas.shape[1], dtype=np.uint8)
    canvas[:, :, 1] = gradient[None, :]
    canvas[116:676, 304:864] = board

    region = TemplateRecognizer.locate_board(canvas)

    assert region is not None
    assert abs(region.left - 304) <= 18
    assert abs(region.top - 116) <= 18
    assert abs(region.size - 560) <= 24
    assert TemplateRecognizer.board_pattern_score(region.crop(canvas)) > 2.0


def test_shift_tolerant_recognition_survives_crop_misalignment(tmp_path: Path) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    moved = cv2.imread(str(FIXTURE_DIR / "new_theme_after_e4_d5.png"))
    assert start is not None and moved is not None
    expected = "rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR"
    expected_occupied = chess.Board(f"{expected} w - - 0 1").occupied

    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(start, chess.STARTING_FEN, "white")

    for shift in (4, 6, 8, 10):
        cropped = moved[shift:, shift:]
        result = recognizer.recognize(cropped)
        occupancy = recognizer.recognize_occupancy(cropped)
        assert result.board_fen == expected
        assert result.confidence > 0.80
        assert occupancy.occupied == expected_occupied
        assert occupancy.confidence > 0.80


def test_locate_board_finds_exact_boards_in_fullscreen_and_drifted_regressions(
    tmp_path: Path,
) -> None:
    start = cv2.imread(str(FIXTURE_DIR / "new_theme_start.png"))
    assert start is not None
    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    recognizer.calibrate(start, chess.STARTING_FEN, "white")

    cases = [
        (
            FIXTURE_DIR / "regressions" / "c3-knight-misread-fullscreen.png",
            "black",
            "rnbqkb1r/pp3ppp/2p2n2/3p2B1/3QP3/2N3P1/PPP2P1P/R3KBNR",
        ),
        (
            FIXTURE_DIR / "regressions" / "white-view-color-orientation-drift.png",
            "white",
            "rnbqkbnr/ppp2ppp/3p4/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R",
        ),
    ]
    for path, orientation, expected_board_fen in cases:
        image = cv2.imread(str(path))
        assert image is not None
        region = TemplateRecognizer.locate_board(image)
        assert region is not None
        recognizer.set_orientation(orientation)
        result = recognizer.recognize(region.crop(image))
        assert result.board_fen == expected_board_fen
        assert result.confidence > 0.88


def test_infer_highlighted_squares_tolerates_distinct_check_glow(
    tmp_path: Path,
) -> None:
    current = cv2.imread(str(FIXTURE_DIR / "new_theme_after_e4_d5.png"))
    assert current is not None
    board = cv2.resize(current, (576, 576), interpolation=cv2.INTER_AREA)
    step = 72
    # Add a distinct red check glow on visual square e1 (row 7, col 4).
    e1 = board[7 * step + 4 : 8 * step - 4, 4 * step + 4 : 5 * step - 4]
    e1[:, :, 0] = np.clip(e1[:, :, 0] * 0.45, 0, 255).astype(np.uint8)
    e1[:, :, 1] = np.clip(e1[:, :, 1] * 0.45, 0, 255).astype(np.uint8)
    e1[:, :, 2] = np.clip(e1[:, :, 2] * 0.55 + 110, 0, 255).astype(np.uint8)

    recognizer = TemplateRecognizer(tmp_path / "calibration.npz")
    highlighted = recognizer.infer_highlighted_squares(board)
    assert highlighted is not None
    assert {chess.square_name(square) for square in highlighted} == {"d7", "d5"}

    # A 4th distinct tinted square makes highlights genuinely ambiguous.
    a1 = board[7 * step + 4 : 8 * step - 4, 0 * step + 4 : 1 * step - 4]
    a1[:, :, 0] = np.clip(a1[:, :, 0] * 0.45 + 120, 0, 255).astype(np.uint8)
    a1[:, :, 1] = np.clip(a1[:, :, 1] * 0.45, 0, 255).astype(np.uint8)
    a1[:, :, 2] = np.clip(a1[:, :, 2] * 0.45, 0, 255).astype(np.uint8)
    assert recognizer.infer_highlighted_squares(board) is None

