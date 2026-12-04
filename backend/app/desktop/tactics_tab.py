from __future__ import annotations

import chess
from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QParallelAnimationGroup,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSequentialAnimationGroup,
    QSettings,
    Qt,
    QTimer,
)
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QPaintEvent, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.desktop.sounds import classify_move_sound, play_sound
from app.desktop.tactics_data import (
    GENERAL_PUZZLES,
    TACTIC_CATEGORIES,
    TACTIC_PUZZLES,
    TacticPuzzle,
    explain_tactic_move,
)
from app.desktop.widgets import ChessBoardWidget


class _SolvedBadgeOverlay(QWidget):
    """Animated green-circle white-checkmark overlay shown when a puzzle is solved."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._scale = 0.4
        self._opacity = 0.0
        self._anim: QSequentialAnimationGroup | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.hide()

    def _get_scale(self) -> float:
        return self._scale

    def _set_scale(self, value: float) -> None:
        self._scale = float(value)
        self.update()

    badge_scale = Property(float, _get_scale, _set_scale)

    def _get_opacity(self) -> float:
        return self._opacity

    def _set_opacity(self, value: float) -> None:
        self._opacity = float(value)
        self.update()

    badge_opacity = Property(float, _get_opacity, _set_opacity)

    def play(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        if self._anim is not None:
            self._anim.stop()
        self.show()
        self.raise_()

        pop_scale = QPropertyAnimation(self, b"badge_scale", self)
        pop_scale.setDuration(260)
        pop_scale.setStartValue(0.35)
        pop_scale.setEndValue(1.0)
        pop_scale.setEasingCurve(QEasingCurve.Type.OutBack)

        pop_alpha = QPropertyAnimation(self, b"badge_opacity", self)
        pop_alpha.setDuration(200)
        pop_alpha.setStartValue(0.0)
        pop_alpha.setEndValue(1.0)

        pop_group = QParallelAnimationGroup(self)
        pop_group.addAnimation(pop_scale)
        pop_group.addAnimation(pop_alpha)

        fade_out = QPropertyAnimation(self, b"badge_opacity", self)
        fade_out.setDuration(300)
        fade_out.setStartValue(1.0)
        fade_out.setEndValue(0.0)

        seq = QSequentialAnimationGroup(self)
        seq.addAnimation(pop_group)
        seq.addPause(450)
        seq.addAnimation(fade_out)
        seq.finished.connect(self.hide)
        self._anim = seq
        seq.start()

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        if self._opacity <= 0.01:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(max(0.0, min(1.0, self._opacity)))

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        radius = max(24.0, min(self.width(), self.height()) * 0.14) * self._scale

        painter.setPen(QPen(QColor(255, 255, 255, 235), max(3.0, radius * 0.08)))
        painter.setBrush(QColor("#5bcf6a"))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

        painter.setPen(
            QPen(
                QColor("#ffffff"),
                max(4.0, radius * 0.18),
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolyline(
            QPolygonF(
                [
                    QPointF(cx - radius * 0.42, cy + radius * 0.04),
                    QPointF(cx - radius * 0.10, cy + radius * 0.36),
                    QPointF(cx + radius * 0.44, cy - radius * 0.30),
                ]
            )
        )


class _PuzzleTitleOverlay(QWidget):
    """Animated puzzle title banner shown when advancing after solving a puzzle."""

    _DIFFICULTY_COLORS: dict[str, str] = {
        "Dễ": "#5bcf6a",
        "Cơ bản": "#f2f4eb",
        "Trung bình": "#f5c542",
        "Nâng cao": "#ff5c5c",
    }

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._title = ""
        self._color = QColor("#f2f4eb")
        self._scale = 0.72
        self._opacity = 0.0
        self._anim: QSequentialAnimationGroup | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.hide()

    def _get_scale(self) -> float:
        return self._scale

    def _set_scale(self, value: float) -> None:
        self._scale = float(value)
        self.update()

    banner_scale = Property(float, _get_scale, _set_scale)

    def _get_opacity(self) -> float:
        return self._opacity

    def _set_opacity(self, value: float) -> None:
        self._opacity = float(value)
        self.update()

    banner_opacity = Property(float, _get_opacity, _set_opacity)

    def play(self, title: str, difficulty: str = "") -> None:
        self._title = title.split(" · ")[0].strip()
        self._color = QColor(self._DIFFICULTY_COLORS.get(difficulty, "#f2f4eb"))
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        if self._anim is not None:
            self._anim.stop()
        self.show()
        self.raise_()

        pop_scale = QPropertyAnimation(self, b"banner_scale", self)
        pop_scale.setDuration(260)
        pop_scale.setStartValue(0.72)
        pop_scale.setEndValue(1.0)
        pop_scale.setEasingCurve(QEasingCurve.Type.OutBack)

        pop_alpha = QPropertyAnimation(self, b"banner_opacity", self)
        pop_alpha.setDuration(200)
        pop_alpha.setStartValue(0.0)
        pop_alpha.setEndValue(1.0)

        pop_group = QParallelAnimationGroup(self)
        pop_group.addAnimation(pop_scale)
        pop_group.addAnimation(pop_alpha)

        fade_out = QPropertyAnimation(self, b"banner_opacity", self)
        fade_out.setDuration(320)
        fade_out.setStartValue(1.0)
        fade_out.setEndValue(0.0)

        seq = QSequentialAnimationGroup(self)
        seq.addAnimation(pop_group)
        seq.addPause(900)
        seq.addAnimation(fade_out)
        seq.finished.connect(self.hide)
        self._anim = seq
        seq.start()

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        if self._opacity <= 0.01 or not self._title:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(max(0.0, min(1.0, self._opacity)))

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        painter.translate(cx, cy)
        painter.scale(self._scale, self._scale)
        painter.translate(-cx, -cy)

        min_dim = max(120, min(self.width(), self.height()))
        title_font = QFont(self.font())
        title_font.setPixelSize(max(16, min(24, int(min_dim * 0.052))))
        title_font.setWeight(QFont.Weight.Bold)

        title_fm = QFontMetricsF(title_font)

        max_box_w = max(160.0, self.width() * 0.82)
        pad_x = 24.0
        pad_y = 14.0
        max_text_w = max(80.0, max_box_w - 2.0 * pad_x)

        title_text = title_fm.elidedText(self._title, Qt.TextElideMode.ElideRight, max_text_w)
        title_w = title_fm.horizontalAdvance(title_text)
        title_h = title_fm.height()

        box_w = min(max_box_w, title_w + 2.0 * pad_x)
        box_h = title_h + 2.0 * pad_y
        rect = QRectF(cx - box_w / 2.0, cy - box_h / 2.0, box_w, box_h)

        painter.setPen(QPen(self._color, 2.0))
        painter.setBrush(QColor(23, 27, 20, 238))
        painter.drawRoundedRect(rect, 14.0, 14.0)

        title_rect = QRectF(
            rect.left() + pad_x,
            rect.top() + pad_y,
            rect.width() - 2.0 * pad_x,
            title_h,
        )
        painter.setFont(title_font)
        painter.setPen(self._color)
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignCenter, title_text)


class TacticsTab(QWidget):
    """Learning hub + interactive chess tactics trainer with smooth transitions."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = QSettings("ChessAI", "DesktopAnalyzer")
        self._solved_ids: set[str] = self._load_solved_ids()
        self._mode: str = "tactics"
        self._filtered_puzzles: list[TacticPuzzle] = list(TACTIC_PUZZLES)
        self._current_puzzle: TacticPuzzle = TACTIC_PUZZLES[0]
        self._board = chess.Board(self._current_puzzle.fen)
        self._step_index = 0
        self._selected_square: int | None = None
        self._last_move_uci: str | None = None
        self._hint_stage = 0
        self._solved_current = False
        self._wrong_attempt = False
        self._prev_last_move_uci: str | None = None

        self._reply_timer = QTimer(self)
        self._reply_timer.setSingleShot(True)
        self._reply_timer.setInterval(320)
        self._reply_timer.timeout.connect(self._play_opponent_reply)

        self._drawer_anim: QPropertyAnimation | None = None
        self._fade_anim: QPropertyAnimation | None = None

        self._build_ui()
        self._connect_signals()
        self._refresh_motif_list()
        self._populate_list()
        self._load_puzzle(self._filtered_puzzles[0])

    def _load_solved_ids(self) -> set[str]:
        raw = self._settings.value("tactics/solved", [])
        if isinstance(raw, str):
            return {raw} if raw else set()
        if isinstance(raw, (list, tuple)):
            return {str(item) for item in raw if item}
        return set()

    def _save_solved_ids(self) -> None:
        self._settings.setValue("tactics/solved", sorted(self._solved_ids))

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 4, 0, 0)
        root_layout.setSpacing(0)

        self._stack = QStackedWidget()
        root_layout.addWidget(self._stack, 1)

        # --- Page 0: Learning Hub ---
        hub_page = QWidget()
        hub_layout = QVBoxLayout(hub_page)
        hub_layout.setContentsMargins(0, 4, 0, 0)
        hub_layout.setSpacing(10)

        hub_card = QFrame()
        hub_card.setObjectName("card")
        hub_card_layout = QVBoxLayout(hub_card)
        hub_card_layout.setContentsMargins(12, 12, 12, 12)
        hub_card_layout.setSpacing(8)

        hub_header = QLabel("CHỌN CHUYÊN ĐỀ HỌC")
        hub_header.setObjectName("eyebrow")
        hub_card_layout.addWidget(hub_header)

        self.tactics_section_button = QPushButton("⚔ Đòn chiến thuật  ▸")
        self.tactics_section_button.setObjectName("accentButton")
        self.tactics_section_button.setCheckable(True)
        self.tactics_section_button.setMinimumHeight(44)
        self.tactics_section_button.setToolTip("Bấm để mở danh sách các đòn chiến thuật")
        hub_card_layout.addWidget(self.tactics_section_button)

        self.tactics_drawer = QWidget()
        self.tactics_drawer.setMaximumHeight(0)
        drawer_layout = QVBoxLayout(self.tactics_drawer)
        drawer_layout.setContentsMargins(0, 4, 0, 0)
        drawer_layout.setSpacing(6)

        self.motif_list = QListWidget()
        self.motif_list.setObjectName("motifList")
        self.motif_list.setMouseTracking(True)
        self.motif_list.setCursor(Qt.CursorShape.PointingHandCursor)
        self.motif_list.setSpacing(4)
        self.motif_list.setMinimumHeight(340)
        self.motif_list.setMaximumHeight(400)
        drawer_layout.addWidget(self.motif_list)
        hub_card_layout.addWidget(self.tactics_drawer)

        self.puzzle_section_button = QPushButton("🧩 Puzzle  ▸")
        self.puzzle_section_button.setObjectName("primaryButton")
        self.puzzle_section_button.setMinimumHeight(44)
        self.puzzle_section_button.setToolTip("Bấm để mở 100 bài Puzzle tổng hợp (Dễ → Nâng cao)")
        hub_card_layout.addWidget(self.puzzle_section_button)

        self.hub_progress_label = QLabel("")
        self.hub_progress_label.setObjectName("muted")
        hub_card_layout.addWidget(self.hub_progress_label)

        hub_layout.addWidget(hub_card)
        hub_layout.addStretch(1)
        self._stack.addWidget(hub_page)

        # --- Page 1: Interactive Tactics Trainer ---
        self._trainer_page = QWidget()
        self._trainer_opacity = QGraphicsOpacityEffect(self._trainer_page)
        self._trainer_opacity.setOpacity(1.0)
        self._trainer_page.setGraphicsEffect(self._trainer_opacity)

        layout = QVBoxLayout(self._trainer_page)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        self.back_button = QPushButton("← Học")
        self.back_button.setObjectName("primaryButton")
        self.back_button.setToolTip("Quay lại danh sách chuyên đề học")
        self.category_combo = QComboBox()
        for category in TACTIC_CATEGORIES:
            self.category_combo.addItem(category, category)
        self.progress_label = QLabel("")
        self.progress_label.setObjectName("badge")
        filter_row.addWidget(self.back_button)
        filter_row.addWidget(self.category_combo, 1)
        filter_row.addWidget(self.progress_label)
        layout.addLayout(filter_row)

        self.board = ChessBoardWidget()
        self.board.set_interactive(True)
        self.board.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._solved_badge = _SolvedBadgeOverlay(self.board)
        self._title_overlay = _PuzzleTitleOverlay(self.board)
        layout.addWidget(self.board, 1)

        controls = QFrame()
        controls.setObjectName("card")
        controls_layout = QVBoxLayout(controls)
        controls_layout.setContentsMargins(10, 8, 10, 8)
        controls_layout.setSpacing(6)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        self.hint_button = QPushButton("💡 Gợi ý")
        self.retry_button = QPushButton("↺ Làm lại")
        self.next_puzzle_button = QPushButton("Bài tiếp ⏭")
        self.next_puzzle_button.setObjectName("accentButton")
        for btn in (
            self.hint_button,
            self.retry_button,
            self.next_puzzle_button,
        ):
            btn_row.addWidget(btn, 1)
        controls_layout.addLayout(btn_row)

        self.puzzle_list = QListWidget()
        self.puzzle_list.setMaximumHeight(96)
        controls_layout.addWidget(self.puzzle_list)
        layout.addWidget(controls)

        status_card = QFrame()
        status_card.setObjectName("statusCard")
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(11, 8, 11, 8)
        status_layout.setSpacing(3)
        self.title_label = QLabel("")
        self.title_label.setObjectName("turn")
        self.title_label.setWordWrap(True)
        self.status_label = QLabel("")
        self.status_label.setObjectName("statusText")
        self.status_label.setWordWrap(True)
        self.explanation_label = QLabel("")
        self.explanation_label.setObjectName("muted")
        self.explanation_label.setWordWrap(True)
        self.explanation_label.setVisible(False)
        status_layout.addWidget(self.title_label)
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.explanation_label)
        layout.addWidget(status_card)

        self._stack.addWidget(self._trainer_page)
        self._stack.setCurrentIndex(0)

    def _connect_signals(self) -> None:
        self.tactics_section_button.toggled.connect(self._toggle_tactics_drawer)
        self.motif_list.itemClicked.connect(self._motif_chosen)
        self.puzzle_section_button.clicked.connect(self._open_puzzle_mode)
        self.back_button.clicked.connect(self._go_back_to_hub)
        self.category_combo.currentIndexChanged.connect(self._category_changed)
        self.puzzle_list.currentRowChanged.connect(self._puzzle_row_selected)
        self.hint_button.clicked.connect(self._show_hint)
        self.retry_button.clicked.connect(self._retry_puzzle)
        self.next_puzzle_button.clicked.connect(self._next_puzzle)
        self.board.square_clicked.connect(self._on_square_clicked)
        self.board.move_dropped.connect(self._on_move_dropped)

    def _toggle_tactics_drawer(self, expanded: bool) -> None:
        self.tactics_section_button.setText(
            "⚔ Đòn chiến thuật  ▾" if expanded else "⚔ Đòn chiến thuật  ▸"
        )
        target_height = 410 if expanded else 0
        if self._drawer_anim is not None:
            self._drawer_anim.stop()
        anim = QPropertyAnimation(self.tactics_drawer, b"maximumHeight", self)
        anim.setDuration(240)
        anim.setStartValue(self.tactics_drawer.maximumHeight())
        anim.setEndValue(target_height)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._drawer_anim = anim
        anim.start()

    def _refresh_motif_list(self) -> None:
        self.motif_list.clear()
        for category in TACTIC_CATEGORIES:
            puzzles = (
                list(TACTIC_PUZZLES)
                if category == "Tất cả chủ đề"
                else [p for p in TACTIC_PUZZLES if p.category == category]
            )
            solved = sum(1 for p in puzzles if p.id in self._solved_ids)
            item = QListWidgetItem(f"▸ {category}  ({solved}/{len(puzzles)} bài)")
            item.setData(Qt.ItemDataRole.UserRole, category)
            self.motif_list.addItem(item)
        solved_tactics = sum(1 for p in TACTIC_PUZZLES if p.id in self._solved_ids)
        solved_puzzles = sum(1 for p in GENERAL_PUZZLES if p.id in self._solved_ids)
        self.puzzle_section_button.setText(
            f"🧩 Puzzle  ({solved_puzzles}/{len(GENERAL_PUZZLES)} bài)  ▸"
        )
        self.hub_progress_label.setText(
            f"Tiến độ tổng: {solved_tactics}/{len(TACTIC_PUZZLES)} đòn chiến thuật · "
            f"{solved_puzzles}/{len(GENERAL_PUZZLES)} puzzle"
        )

    def _fade_to_trainer(self) -> None:
        self._stack.setCurrentIndex(1)
        if self._fade_anim is not None:
            self._fade_anim.stop()
        fade = QPropertyAnimation(self._trainer_opacity, b"opacity", self)
        fade.setDuration(200)
        fade.setStartValue(0.25)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim = fade
        fade.start()

    def _motif_chosen(self, item: QListWidgetItem) -> None:
        self._mode = "tactics"
        self.category_combo.setVisible(True)
        category = str(item.data(Qt.ItemDataRole.UserRole) or "Tất cả chủ đề")
        idx = self.category_combo.findData(category)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        self._fade_to_trainer()

    def _open_puzzle_mode(self) -> None:
        self._mode = "puzzle"
        self.category_combo.setVisible(False)
        self._filtered_puzzles = list(GENERAL_PUZZLES)
        if self._filtered_puzzles:
            start_idx = next(
                (i for i, p in enumerate(self._filtered_puzzles) if p.id not in self._solved_ids),
                0,
            )
            self._load_puzzle(self._filtered_puzzles[start_idx])
        self._populate_list()
        self._fade_to_trainer()

    def _go_back_to_hub(self) -> None:
        self._reply_timer.stop()
        self._solved_badge.hide()
        self._title_overlay.hide()
        self._refresh_motif_list()
        self._stack.setCurrentIndex(0)

    def _update_progress_label(self) -> None:
        if self._mode == "puzzle":
            solved = sum(1 for p in GENERAL_PUZZLES if p.id in self._solved_ids)
            self.progress_label.setText(f"Puzzle: {solved}/{len(GENERAL_PUZZLES)}")
        else:
            solved = sum(1 for p in TACTIC_PUZZLES if p.id in self._solved_ids)
            self.progress_label.setText(f"Đã giải: {solved}/{len(TACTIC_PUZZLES)}")

    def _is_puzzle_unlocked(self, index: int) -> bool:
        if index <= 0:
            return True
        if index >= len(self._filtered_puzzles):
            return False
        return all(p.id in self._solved_ids for p in self._filtered_puzzles[:index])

    def _is_last_in_specific_category(self) -> bool:
        if self._mode != "tactics":
            return False
        category = str(self.category_combo.currentData() or "Tất cả chủ đề")
        if category == "Tất cả chủ đề" or not self._filtered_puzzles:
            return False
        current_idx = next(
            (i for i, p in enumerate(self._filtered_puzzles) if p.id == self._current_puzzle.id),
            0,
        )
        return current_idx >= len(self._filtered_puzzles) - 1

    def _update_next_button_state(self) -> None:
        if self._wrong_attempt:
            self.next_puzzle_button.setText("↺ Thử lại")
            self.next_puzzle_button.setEnabled(True)
            return
        if self._is_last_in_specific_category():
            self.next_puzzle_button.setText("Đòn chiến thuật khác ⏭")
        else:
            self.next_puzzle_button.setText("Bài tiếp ⏭")
        can_advance = self._solved_current or (self._current_puzzle.id in self._solved_ids)
        self.next_puzzle_button.setEnabled(can_advance)

    def _reset_hint_button(self) -> None:
        self._hint_stage = 0
        self.hint_button.setText("💡 Gợi ý")
        self.hint_button.setEnabled(not self._solved_current)

    def _populate_list(self) -> None:
        self.puzzle_list.blockSignals(True)
        self.puzzle_list.clear()
        for idx, puzzle in enumerate(self._filtered_puzzles):
            unlocked = self._is_puzzle_unlocked(idx)
            if puzzle.id in self._solved_ids:
                mark = "✅ "
            elif unlocked:
                mark = "⬜ "
            else:
                mark = "🔒 "
            item = QListWidgetItem(f"{mark}{puzzle.title} ({puzzle.difficulty})")
            item.setData(Qt.ItemDataRole.UserRole, puzzle.id)
            if not unlocked:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled & ~Qt.ItemFlag.ItemIsSelectable)
            self.puzzle_list.addItem(item)
        if self._filtered_puzzles:
            current_idx = next(
                (i for i, p in enumerate(self._filtered_puzzles) if p.id == self._current_puzzle.id),
                0,
            )
            self.puzzle_list.setCurrentRow(current_idx)
        self.puzzle_list.blockSignals(False)
        self._update_progress_label()
        self._update_next_button_state()

    def _category_changed(self) -> None:
        category = str(self.category_combo.currentData() or "Tất cả chủ đề")
        if category == "Tất cả chủ đề":
            self._filtered_puzzles = list(TACTIC_PUZZLES)
        else:
            self._filtered_puzzles = [p for p in TACTIC_PUZZLES if p.category == category]
        if not self._filtered_puzzles:
            self._filtered_puzzles = list(TACTIC_PUZZLES)
        self._load_puzzle(self._filtered_puzzles[0])
        self._populate_list()

    def _puzzle_row_selected(self, row: int) -> None:
        if 0 <= row < len(self._filtered_puzzles):
            if not self._is_puzzle_unlocked(row):
                current_idx = next(
                    (i for i, p in enumerate(self._filtered_puzzles) if p.id == self._current_puzzle.id),
                    0,
                )
                self.puzzle_list.blockSignals(True)
                self.puzzle_list.setCurrentRow(current_idx)
                self.puzzle_list.blockSignals(False)
                return
            self._load_puzzle(self._filtered_puzzles[row])

    def _set_wrong_state(
        self,
        wrong: bool,
        from_sq: str | None = None,
        to_sq: str | None = None,
    ) -> None:
        self._wrong_attempt = bool(wrong)
        self.board.set_wrong_squares(from_sq, to_sq)
        self.next_puzzle_button.setProperty("wrong", bool(wrong))
        self.next_puzzle_button.style().unpolish(self.next_puzzle_button)
        self.next_puzzle_button.style().polish(self.next_puzzle_button)
        self._update_next_button_state()

    def _undo_wrong_attempt(self) -> None:
        if not self._wrong_attempt:
            return
        if self._board.move_stack:
            self._board.pop()
        self._last_move_uci = self._prev_last_move_uci
        self._set_wrong_state(False)
        self._refresh_board()
        side = "Trắng" if self._board.turn == chess.WHITE else "Đen"
        self._set_status(f"{side} đi · Hãy tìm lại nước chính xác!")

    def _load_puzzle(self, puzzle: TacticPuzzle) -> None:
        self._reply_timer.stop()
        self._solved_badge.hide()
        self._title_overlay.hide()
        self._current_puzzle = puzzle
        self._board = chess.Board(puzzle.fen)
        self._step_index = 0
        self._selected_square = None
        self._last_move_uci = None
        self._prev_last_move_uci = None
        self._hint_stage = 0
        self._solved_current = False
        self._set_wrong_state(False)
        self._wrong_attempt = False
        self._prev_last_move_uci: str | None = None
        self._reset_hint_button()
        self._update_next_button_state()
        self.board.set_orientation(puzzle.orientation)
        self.board.set_best_move(None)
        side = "Trắng" if self._board.turn == chess.WHITE else "Đen"
        self.title_label.setText(f"{puzzle.title} · {puzzle.difficulty}")
        self.explanation_label.setText("")
        self.explanation_label.setVisible(False)
        self._set_status(f"{side} đi · {puzzle.category}. Kéo hoặc chạm quân để giải!")
        self._refresh_board()

    def _refresh_board(self) -> None:
        self.board.set_position(
            self._board.board_fen(),
            last_move=self._last_move_uci,
            best_move=None,
        )
        check_sq = None
        if self._board.is_check():
            king_sq = self._board.king(self._board.turn)
            if king_sq is not None:
                check_sq = chess.square_name(king_sq)
        self.board.set_check_square(check_sq)

        if self._selected_square is not None:
            empty_targets: set[str] = set()
            capture_targets: set[str] = set()
            for move in self._board.legal_moves:
                if move.from_square == self._selected_square:
                    dst = chess.square_name(move.to_square)
                    if self._board.is_capture(move):
                        capture_targets.add(dst)
                    else:
                        empty_targets.add(dst)
            self.board.set_selection(
                chess.square_name(self._selected_square),
                empty_targets,
                capture_targets,
            )
        else:
            self.board.set_selection(None)

    def _is_player_turn(self) -> bool:
        if (
            self._solved_current
            or self._wrong_attempt
            or self._step_index >= len(self._current_puzzle.solution)
        ):
            return False
        return self._step_index % 2 == 0

    def _on_square_clicked(self, square: str) -> None:
        if not self._is_player_turn() or self._reply_timer.isActive():
            return
        sq = chess.parse_square(square)
        if self._selected_square is None:
            piece = self._board.piece_at(sq)
            if piece is not None and piece.color == self._board.turn:
                self._selected_square = sq
                self._refresh_board()
            return

        if sq == self._selected_square:
            self._selected_square = None
            self._refresh_board()
            return

        from_sq = self._selected_square
        self._selected_square = None
        self._attempt_move(from_sq, sq)

    def _on_move_dropped(self, from_square: str, to_square: str) -> None:
        if not self._is_player_turn() or self._reply_timer.isActive():
            return
        self._selected_square = None
        self._attempt_move(chess.parse_square(from_square), chess.parse_square(to_square))

    def _choose_promotion(self) -> chess.PieceType | None:
        menu = QMenu(self)
        choices = (
            ("♕ Hậu", chess.QUEEN),
            ("♖ Xe", chess.ROOK),
            ("♗ Tượng", chess.BISHOP),
            ("♘ Mã", chess.KNIGHT),
        )
        actions = {menu.addAction(label): piece_type for label, piece_type in choices}
        chosen = menu.exec(QCursor.pos())
        return actions.get(chosen)

    def _attempt_move(self, from_sq: int, to_sq: int) -> None:
        matching = [
            m for m in self._board.legal_moves
            if m.from_square == from_sq and m.to_square == to_sq
        ]
        if not matching:
            piece = self._board.piece_at(to_sq)
            if piece is not None and piece.color == self._board.turn:
                self._selected_square = to_sq
            self._refresh_board()
            return

        move = matching[0]
        if any(m.promotion is not None for m in matching):
            promo = self._choose_promotion()
            if promo is None:
                self._refresh_board()
                return
            move = next((m for m in matching if m.promotion == promo), matching[0])

        expected_uci = self._current_puzzle.solution[self._step_index]
        if move.uci() != expected_uci:
            probe = self._board.copy(stack=False)
            probe.push(move)
            if not (probe.is_checkmate() and self._step_index == len(self._current_puzzle.solution) - 1):
                self._prev_last_move_uci = self._last_move_uci
                self._board.push(move)
                self._last_move_uci = move.uci()
                self._set_wrong_state(
                    True,
                    chess.square_name(move.from_square),
                    chess.square_name(move.to_square),
                )
                self._refresh_board()
                self._show_error("❌ Nước đi chưa đúng — bấm Thử lại để đi tiếp!")
                return

        board_before = self._board.copy(stack=False)
        self._board.push(move)
        self._last_move_uci = move.uci()
        self._step_index += 1
        self._reset_hint_button()
        self.board.set_best_move(None)
        play_sound(classify_move_sound(board_before, move, self._board))
        self._refresh_board()

        if self._step_index >= len(self._current_puzzle.solution) or self._board.is_checkmate():
            self._mark_solved()
            return

        self._set_status("Chính xác! Đang chờ đối thủ đáp trả…")
        self._reply_timer.start()

    def _play_opponent_reply(self) -> None:
        if self._step_index >= len(self._current_puzzle.solution):
            return
        reply_uci = self._current_puzzle.solution[self._step_index]
        move = chess.Move.from_uci(reply_uci)
        if move not in self._board.legal_moves:
            return
        board_before = self._board.copy(stack=False)
        self._board.push(move)
        self._last_move_uci = move.uci()
        self._step_index += 1
        play_sound(classify_move_sound(board_before, move, self._board))
        self._refresh_board()
        if self._step_index >= len(self._current_puzzle.solution):
            self._mark_solved()
        else:
            self._set_status("Chính xác! Tìm nước tiếp theo để kết thúc đòn chiến thuật.")

    def _mark_solved(self) -> None:
        self._solved_current = True
        self._solved_ids.add(self._current_puzzle.id)
        self._save_solved_ids()
        self._reset_hint_button()
        self._populate_list()
        self._refresh_motif_list()
        self._set_status(f"✅ Chính xác! {self._current_puzzle.explanation}")
        self.explanation_label.setText(explain_tactic_move(self._current_puzzle, 0))
        self.explanation_label.setVisible(True)
        self._solved_badge.play()

    def _show_hint(self) -> None:
        if self._wrong_attempt:
            self._undo_wrong_attempt()
        if self._solved_current or self._step_index >= len(self._current_puzzle.solution):
            return
        expected_uci = self._current_puzzle.solution[self._step_index]
        if self._hint_stage == 0:
            self._hint_stage = 1
            self._selected_square = chess.parse_square(expected_uci[:2])
            self._refresh_board()
            self._set_status(f"💡 Gợi ý: {self._current_puzzle.hint}")
        elif self._hint_stage == 1:
            self._hint_stage = 2
            self.board.set_move_suggestions([{"move": expected_uci, "category": "best"}])
            self.hint_button.setText("👁 Đáp án")
            self._set_status(f"💡 Mũi tên gợi ý: {expected_uci}")
        else:
            self._step_solution()

    def _step_solution(self) -> None:
        self._reply_timer.stop()
        if self._wrong_attempt:
            self._undo_wrong_attempt()
        if self._step_index >= len(self._current_puzzle.solution):
            return
        step = self._step_index
        uci = self._current_puzzle.solution[step]
        move = chess.Move.from_uci(uci)
        if move not in self._board.legal_moves:
            return
        why = explain_tactic_move(self._current_puzzle, step)
        board_before = self._board.copy(stack=False)
        self._board.push(move)
        self._last_move_uci = uci
        self._step_index += 1
        self._selected_square = None
        play_sound(classify_move_sound(board_before, move, self._board))
        self._refresh_board()
        self.explanation_label.setText(why)
        self.explanation_label.setVisible(True)
        if self._step_index >= len(self._current_puzzle.solution) or self._board.is_checkmate():
            self._solved_current = True
            self._solved_ids.add(self._current_puzzle.id)
            self._save_solved_ids()
            self._reset_hint_button()
            self._populate_list()
            self._refresh_motif_list()
            self._set_status(f"👁 Đáp án: {self._current_puzzle.explanation}")
        else:
            self._reset_hint_button()
            self._set_status(f"👁 Đáp án bước {self._step_index}: {uci}")

    def _retry_puzzle(self) -> None:
        self._load_puzzle(self._current_puzzle)

    def _next_puzzle(self) -> None:
        if self._wrong_attempt:
            self._undo_wrong_attempt()
            return
        if not self._filtered_puzzles:
            return
        if not (self._solved_current or self._current_puzzle.id in self._solved_ids):
            return
        was_solved = self._solved_current
        if self._is_last_in_specific_category():
            specific_categories = [c for c in TACTIC_CATEGORIES if c != "Tất cả chủ đề"]
            current_cat = str(self.category_combo.currentData() or "")
            if current_cat in specific_categories and specific_categories:
                cat_idx = specific_categories.index(current_cat)
                next_cat = specific_categories[(cat_idx + 1) % len(specific_categories)]
                combo_idx = self.category_combo.findData(next_cat)
                if combo_idx >= 0:
                    self.category_combo.setCurrentIndex(combo_idx)
                    if was_solved and self._filtered_puzzles:
                        first_puzzle = self._filtered_puzzles[0]
                        self._title_overlay.play(first_puzzle.title, first_puzzle.difficulty)
                    return
        current_idx = next(
            (i for i, p in enumerate(self._filtered_puzzles) if p.id == self._current_puzzle.id),
            0,
        )
        next_idx = (current_idx + 1) % len(self._filtered_puzzles)
        next_puzzle = self._filtered_puzzles[next_idx]
        self._load_puzzle(next_puzzle)
        self.puzzle_list.blockSignals(True)
        self.puzzle_list.setCurrentRow(next_idx)
        self.puzzle_list.blockSignals(False)
        if was_solved:
            self._title_overlay.play(next_puzzle.title, next_puzzle.difficulty)

    def _set_status(self, message: str) -> None:
        self.status_label.setProperty("error", False)
        self.status_label.setText(message)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def _show_error(self, message: str) -> None:
        self.status_label.setProperty("error", True)
        self.status_label.setText(message)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
