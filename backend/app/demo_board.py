from __future__ import annotations

import sys

import chess
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.desktop.widgets import ChessBoardWidget


SAMPLE_LINE = ["e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4"]


class DemoBoardWindow(QMainWindow):
    """A separate board window used to exercise desktop screen capture."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ChessAI — Nguồn bàn cờ thử nghiệm")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.board_state = chess.Board()
        self.sample_index = 0

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 14, 18, 16)
        layout.setSpacing(9)

        title = QLabel("Bàn cờ nguồn thử nghiệm")
        title.setObjectName("title")
        hint = QLabel(
            "Mở ChessAI Desktop, bấm Chọn vùng và crop sát bàn cờ bên dưới. "
            "Hiệu chỉnh khi bàn đang ở vị trí khởi đầu."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        self.board = ChessBoardWidget()
        self.board.setFixedSize(512, 512)
        layout.addWidget(self.board, alignment=Qt.AlignmentFlag.AlignHCenter)

        controls = QHBoxLayout()
        self.move_input = QLineEdit()
        self.move_input.setPlaceholderText("Nhập nước UCI, ví dụ e2e4")
        apply_button = QPushButton("Đi nước")
        sample_button = QPushButton("Nước mẫu tiếp theo")
        reset_button = QPushButton("Về vị trí đầu")
        self.orientation = QComboBox()
        self.orientation.addItem("Trắng ở dưới", "white")
        self.orientation.addItem("Đen ở dưới", "black")
        controls.addWidget(self.move_input, 1)
        controls.addWidget(apply_button)
        controls.addWidget(sample_button)
        controls.addWidget(reset_button)
        controls.addWidget(self.orientation)
        layout.addLayout(controls)

        self.status = QLabel("Sẵn sàng hiệu chỉnh · Trắng đến lượt")
        self.status.setObjectName("status")
        layout.addWidget(self.status)

        apply_button.clicked.connect(self._apply_typed_move)
        sample_button.clicked.connect(self._apply_sample_move)
        reset_button.clicked.connect(self._reset)
        self.move_input.returnPressed.connect(self._apply_typed_move)
        self.orientation.currentIndexChanged.connect(self._orientation_changed)

        self.setCentralWidget(root)
        self.setFixedSize(760, 720)
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background: #10130e; color: #edf0e7; font-family: "Segoe UI"; }
            QLabel#title { font-size: 20px; font-weight: 700; color: #d9ff61; }
            QLabel#hint { color: #98a08f; font-size: 10px; }
            QLabel#status { color: #b8c2ad; padding: 4px; }
            QLineEdit, QComboBox { background: #191d16; border: 1px solid #343c2d; border-radius: 7px; padding: 7px; }
            QPushButton { background: #293120; border: 1px solid #465336; border-radius: 7px; padding: 8px 10px; }
            QPushButton:hover { border-color: #93ad47; }
            """
        )
        self._refresh()

    def _apply_typed_move(self) -> None:
        uci = self.move_input.text().strip()
        if not uci:
            return
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            self.status.setText(f"Nước UCI không đúng định dạng: {uci}")
            return
        self._apply_move(move)

    def _apply_sample_move(self) -> None:
        if self.sample_index >= len(SAMPLE_LINE):
            self._reset()
        move = chess.Move.from_uci(SAMPLE_LINE[self.sample_index])
        self.sample_index += 1
        self._apply_move(move)

    def _apply_move(self, move: chess.Move) -> None:
        if move not in self.board_state.legal_moves:
            self.status.setText(f"Nước {move.uci()} không hợp lệ trong vị trí hiện tại")
            return
        san = self.board_state.san(move)
        self.board_state.push(move)
        self.move_input.clear()
        self._refresh(last_move=move.uci())
        side = "Trắng" if self.board_state.turn == chess.WHITE else "Đen"
        self.status.setText(f"Đã đi {san} ({move.uci()}) · {side} đến lượt")

    def _reset(self) -> None:
        self.board_state.reset()
        self.sample_index = 0
        self._refresh()
        self.status.setText("Đã về vị trí đầu · sẵn sàng hiệu chỉnh")

    def _orientation_changed(self) -> None:
        self.board.set_orientation(str(self.orientation.currentData()))

    def _refresh(self, last_move: str | None = None) -> None:
        self.board.set_position(self.board_state.board_fen(), last_move=last_move)


def run() -> int:
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 9))
    window = DemoBoardWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run())

