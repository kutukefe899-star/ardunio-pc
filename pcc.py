import random
import time
import serial
from serial.tools import list_ports

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, Line
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget


def detect_ports():
    ports = [p.device for p in list_ports.comports()]
    return ports if ports else ["/dev/ttyUSB0", "/dev/ttyACM0"]


# 7 Tetromino tipi: (Harf, Ana Renk, Parlak Kenar, Golge Kenar, 4 Donus Matrisi)
TETROMINOES = {
    0: (  # I
        "I",
        (0.16, 0.78, 0.98, 1),
        (0.58, 0.92, 1.00, 1),
        (0.06, 0.42, 0.62, 1),
        [
            ["....", "IIII", "....", "...."],
            ["..I.", "..I.", "..I.", "..I."],
            ["....", "....", "IIII", "...."],
            [".I..", ".I..", ".I..", ".I.."],
        ],
    ),
    1: (  # O
        "O",
        (0.96, 0.80, 0.16, 1),
        (1.00, 0.94, 0.55, 1),
        (0.62, 0.46, 0.05, 1),
        [
            [".OO.", ".OO.", "....", "...."],
            [".OO.", ".OO.", "....", "...."],
            [".OO.", ".OO.", "....", "...."],
            [".OO.", ".OO.", "....", "...."],
        ],
    ),
    2: (  # T
        "T",
        (0.72, 0.30, 0.95, 1),
        (0.90, 0.66, 1.00, 1),
        (0.38, 0.12, 0.58, 1),
        [
            [".T..", "TTT.", "....", "...."],
            [".T..", ".TT.", ".T..", "...."],
            ["....", "TTT.", ".T..", "...."],
            [".T..", "TT..", ".T..", "...."],
        ],
    ),
    3: (  # S
        "S",
        (0.20, 0.84, 0.42, 1),
        (0.60, 0.98, 0.70, 1),
        (0.08, 0.46, 0.20, 1),
        [
            [".SS.", "SS..", "....", "...."],
            [".S..", ".SS.", "..S.", "...."],
            ["....", ".SS.", "SS..", "...."],
            ["S...", "SS..", ".S..", "...."],
        ],
    ),
    4: (  # Z
        "Z",
        (0.92, 0.25, 0.32, 1),
        (1.00, 0.62, 0.66, 1),
        (0.52, 0.08, 0.14, 1),
        [
            ["ZZ..", ".ZZ.", "....", "...."],
            ["..Z.", ".ZZ.", ".Z..", "...."],
            ["....", "ZZ..", ".ZZ.", "...."],
            [".Z..", "ZZ..", "Z...", "...."],
        ],
    ),
    5: (  # J
        "J",
        (0.24, 0.48, 0.96, 1),
        (0.62, 0.76, 1.00, 1),
        (0.10, 0.22, 0.56, 1),
        [
            ["J...", "JJJ.", "....", "...."],
            [".JJ.", ".J..", ".J..", "...."],
            ["....", "JJJ.", "..J.", "...."],
            [".J..", ".J..", "JJ..", "...."],
        ],
    ),
    6: (  # L
        "L",
        (0.96, 0.54, 0.16, 1),
        (1.00, 0.80, 0.48, 1),
        (0.56, 0.26, 0.04, 1),
        [
            ["..L.", "LLL.", "....", "...."],
            [".L..", ".L..", ".LL.", "...."],
            ["....", "LLL.", "L...", "...."],
            ["LL..", ".L..", ".L..", "...."],
        ],
    ),
}


def draw_bevel_block(bx, by, bs, main_col, hi_col, lo_col):
    """3D gorunumlu parlak ve golgeli blok cizer."""
    if bs <= 2:
        Color(*main_col)
        Rectangle(pos=(bx, by), size=(bs, bs))
        return
    bevel = max(2.0, bs * 0.16)
    Color(*main_col)
    Rectangle(pos=(bx, by), size=(bs, bs))

    # Ust ve sol parlak kenar
    Color(*hi_col)
    Rectangle(pos=(bx, by + bs - bevel), size=(bs, bevel))
    Rectangle(pos=(bx, by), size=(bevel, bs))

    # Alt ve sag golge kenar
    Color(*lo_col)
    Rectangle(pos=(bx, by), size=(bs, bevel))
    Rectangle(pos=(bx + bs - bevel, by), size=(bevel, bs))

    # Dis cerceve
    Color(0.04, 0.06, 0.10, 0.95)
    Line(rectangle=(bx, by, bs, bs), width=1.1)


class NextPiecePreviewWidget(Widget):
    """Siradaki 4x4 tetromino blogunu grafikli kutuda gosterir."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.piece_type = 0
        self.bind(pos=self._redraw, size=self._redraw)

    def set_piece_type(self, ptype: int):
        self.piece_type = ptype % 7
        self._redraw()

    def _redraw(self, *_):
        self.canvas.clear()
        if self.width <= 8 or self.height <= 8:
            return
        _, main_col, hi_col, lo_col, rot_list = TETROMINOES[self.piece_type]
        shape = rot_list[0]

        cell = min(self.width / 4.6, self.height / 4.6)
        ox = self.x + (self.width - cell * 4) / 2.0
        oy = self.y + (self.height - cell * 4) / 2.0

        with self.canvas:
            Color(0.07, 0.09, 0.14, 1)
            Rectangle(pos=self.pos, size=self.size)

            Color(0.24, 0.32, 0.45, 0.9)
            Line(rectangle=(self.x, self.y, self.width, self.height), width=1.2)

            for r in range(4):
                ky = oy + (3 - r) * cell
                for c in range(4):
                    if shape[r][c] != ".":
                        draw_bevel_block(ox + c * cell + 1, ky + 1, cell - 2, main_col, hi_col, lo_col)


class TetrisBoardWidget(Widget):
    """10x20 grafikli Tetris oyun tahtasi + hayalet parca."""

    COLS = 10
    ROWS = 20

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.grid = [[None for _ in range(self.COLS)] for _ in range(self.ROWS)]
        self.piece_type = 0
        self.piece_rot = 0
        self.piece_x = 3
        self.piece_y = 0
        self.has_piece = False
        self.bind(pos=self._redraw, size=self._redraw)

    def clear_board(self):
        self.grid = [[None for _ in range(self.COLS)] for _ in range(self.ROWS)]
        self.has_piece = False
        self._redraw()

    def set_piece(self, ptype: int, px=3, py=0, rot=0):
        self.piece_type = ptype % 7
        self.piece_rot = rot % 4
        self.piece_x = px
        self.piece_y = py
        self.has_piece = True
        self._redraw()

    def get_cells(self, ptype, px, py, rot):
        shape = TETROMINOES[ptype % 7][4][rot % 4]
        cells = []
        for r in range(4):
            for c in range(4):
                if shape[r][c] != ".":
                    cells.append((px + c, py + r))
        return cells

    def collides(self, ptype, px, py, rot):
        for cx, cy in self.get_cells(ptype, px, py, rot):
            if cx < 0 or cx >= self.COLS or cy >= self.ROWS:
                return True
            if cy >= 0 and self.grid[cy][cx] is not None:
                return True
        return False

    def ghost_y(self):
        gy = self.piece_y
        while not self.collides(self.piece_type, self.piece_x, gy + 1, self.piece_rot):
            gy += 1
        return gy

    def lock_piece(self):
        _, main_col, hi_col, lo_col, _ = TETROMINOES[self.piece_type]
        palette = (main_col, hi_col, lo_col)
        for cx, cy in self.get_cells(self.piece_type, self.piece_x, self.piece_y, self.piece_rot):
            if 0 <= cy < self.ROWS and 0 <= cx < self.COLS:
                self.grid[cy][cx] = palette
        self.has_piece = False

        cleared = 0
        new_rows = []
        for row in self.grid:
            if all(cell is not None for cell in row):
                cleared += 1
            else:
                new_rows.append(row)
        while len(new_rows) < self.ROWS:
            new_rows.insert(0, [None for _ in range(self.COLS)])
        self.grid = new_rows
        self._redraw()
        return cleared

    def _redraw(self, *_):
        self.canvas.clear()
        if self.width <= 10 or self.height <= 10:
            return
        cell_w = self.width / float(self.COLS)
        cell_h = self.height / float(self.ROWS)
        cell = min(cell_w, cell_h)
        bw = cell * self.COLS
        bh = cell * self.ROWS
        ox = self.x + (self.width - bw) / 2.0
        oy = self.y + (self.height - bh) / 2.0

        with self.canvas:
            # Tahta arka plani
            Color(0.05, 0.07, 0.11, 1)
            Rectangle(pos=(ox, oy), size=(bw, bh))

            # Hafif dama hucreleri
            for r in range(self.ROWS):
                ky = oy + (self.ROWS - 1 - r) * cell
                for c in range(self.COLS):
                    if (r + c) % 2 == 0:
                        Color(0.07, 0.10, 0.15, 0.85)
                        Rectangle(pos=(ox + c * cell, ky), size=(cell, cell))

            # Izgara cizgileri
            Color(0.16, 0.22, 0.32, 0.7)
            for c in range(self.COLS + 1):
                x = ox + c * cell
                Line(points=[x, oy, x, oy + bh], width=1)
            for r in range(self.ROWS + 1):
                y = oy + r * cell
                Line(points=[ox, y, ox + bw, y], width=1)

            # Yerlesmis 3D bloklar
            for r in range(self.ROWS):
                ky = oy + (self.ROWS - 1 - r) * cell
                for c in range(self.COLS):
                    pal = self.grid[r][c]
                    if pal is not None:
                        draw_bevel_block(ox + c * cell + 1, ky + 1, cell - 2, pal[0], pal[1], pal[2])

            # Aktif parca + hayalet (ghost) parca
            if self.has_piece:
                _, main_col, hi_col, lo_col, _ = TETROMINOES[self.piece_type]
                gy = self.ghost_y()
                if gy != self.piece_y:
                    Color(main_col[0], main_col[1], main_col[2], 0.22)
                    for cx, cy in self.get_cells(self.piece_type, self.piece_x, gy, self.piece_rot):
                        if 0 <= cy < self.ROWS and 0 <= cx < self.COLS:
                            ky = oy + (self.ROWS - 1 - cy) * cell
                            Rectangle(pos=(ox + cx * cell + 2, ky + 2), size=(cell - 4, cell - 4))
                            Color(hi_col[0], hi_col[1], hi_col[2], 0.55)
                            Line(rectangle=(ox + cx * cell + 2, ky + 2, cell - 4, cell - 4), width=1)
                            Color(main_col[0], main_col[1], main_col[2], 0.22)

                for cx, cy in self.get_cells(self.piece_type, self.piece_x, self.piece_y, self.piece_rot):
                    if 0 <= cy < self.ROWS and 0 <= cx < self.COLS:
                        ky = oy + (self.ROWS - 1 - cy) * cell
                        draw_bevel_block(ox + cx * cell + 1, ky + 1, cell - 2, main_col, hi_col, lo_col)

            # Dis neon cerceve
            Color(0.35, 0.68, 1.0, 0.95)
            Line(rectangle=(ox - 1, oy - 1, bw + 2, bh + 2), width=1.6)


class DualLiveGraphWidget(Widget):
    """Kayan ikili canli grafik: mavi = SRAM %, yesil = CPU %."""

    def __init__(self, max_points=55, **kwargs):
        super().__init__(**kwargs)
        self.max_points = max_points
        self.ram_hist = [0.0] * max_points
        self.cpu_hist = [0.0] * max_points
        self.bind(pos=self._redraw, size=self._redraw)

    def push_sample(self, ram_pct: float, cpu_pct: float):
        self.ram_hist.append(max(0.0, min(100.0, ram_pct)))
        self.cpu_hist.append(max(0.0, min(100.0, cpu_pct)))
        if len(self.ram_hist) > self.max_points:
            self.ram_hist.pop(0)
        if len(self.cpu_hist) > self.max_points:
            self.cpu_hist.pop(0)
        self._redraw()

    def _redraw(self, *_):
        self.canvas.clear()
        x0, y0 = self.x, self.y
        w, h = self.width, self.height
        if w <= 10 or h <= 10:
            return

        with self.canvas:
            Color(0.08, 0.10, 0.15, 1)
            Rectangle(pos=(x0, y0), size=(w, h))

            Color(0.22, 0.27, 0.36, 0.7)
            for frac in (0.25, 0.5, 0.75):
                gy = y0 + h * frac
                Line(points=[x0, gy, x0 + w, gy], width=1)

            for i in range(1, 6):
                gx = x0 + (w * i / 6.0)
                Line(points=[gx, y0, gx, y0 + h], width=1)

            if len(self.cpu_hist) > 1:
                Color(0.20, 0.88, 0.45, 1)
                pts_cpu = []
                step = w / float(len(self.cpu_hist) - 1)
                for idx, val in enumerate(self.cpu_hist):
                    pts_cpu.extend([x0 + idx * step, y0 + (val / 100.0) * (h - 6) + 3])
                Line(points=pts_cpu, width=1.8)

            if len(self.ram_hist) > 1:
                Color(0.32, 0.68, 1.0, 1)
                pts_ram = []
                step = w / float(len(self.ram_hist) - 1)
                for idx, val in enumerate(self.ram_hist):
                    pts_ram.extend([x0 + idx * step, y0 + (val / 100.0) * (h - 6) + 3])
                Line(points=pts_ram, width=2.0)

            Color(0.35, 0.62, 0.95, 0.9)
            Line(rectangle=(x0, y0, w, h), width=1.1)


class DesktopWindow(BoxLayout):
    def __init__(
        self,
        title: str,
        content_widget,
        sram_app_id=None,
        on_close_cb=None,
        pos=(40, 120),
        size=(450, 340),
        **kwargs,
    ):
        super().__init__(orientation="vertical", size_hint=(None, None), size=size, pos=pos, **kwargs)
        self.win_title = title
        self.sram_app_id = sram_app_id
        self._on_close_cb = on_close_cb
        self._dragging = False
        self._drag_offset = (0, 0)

        with self.canvas.before:
            Color(0.11, 0.13, 0.18, 0.99)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
            Color(0.35, 0.62, 0.95, 0.95)
            self.border_line = Line(rectangle=(self.x, self.y, self.width, self.height), width=1.4)

        self.bind(pos=self._update_canvas, size=self._update_canvas)

        tbar = BoxLayout(size_hint_y=None, height=34, padding=[8, 2], spacing=6)
        with tbar.canvas.before:
            Color(0.17, 0.22, 0.32, 1)
            self.tbar_rect = Rectangle(pos=tbar.pos, size=tbar.size)
        tbar.bind(
            pos=lambda inst, val: setattr(self.tbar_rect, "pos", val),
            size=lambda inst, val: setattr(self.tbar_rect, "size", val),
        )
        tbar.bind(on_touch_down=self._on_down, on_touch_move=self._on_move, on_touch_up=self._on_up)

        lbl = Label(text=title, bold=True, halign="left", valign="middle")
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        close_b = Button(text="X", size_hint=(None, None), size=(28, 28))
        close_b.bind(on_press=lambda *_: self.close_win())

        tbar.add_widget(lbl)
        tbar.add_widget(close_b)
        self.add_widget(tbar)
        self.add_widget(content_widget)

    def _update_canvas(self, *_):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
        self.border_line.rectangle = (self.x, self.y, self.width, self.height)

    def bring_to_front(self):
        if self.parent:
            p = self.parent
            p.remove_widget(self)
            p.add_widget(self)

    def close_win(self):
        if self.parent:
            self.parent.remove_widget(self)
        if self._on_close_cb:
            self._on_close_cb(self)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.bring_to_front()
        return super().on_touch_down(touch)

    def _on_down(self, inst, touch):
        if inst.collide_point(*touch.pos) and not any(
            c.collide_point(*touch.pos) for c in inst.children if isinstance(c, Button)
        ):
            self._dragging = True
            self._drag_offset = (touch.x - self.x, touch.y - self.y)
            return True
        return False

    def _on_move(self, inst, touch):
        if self._dragging and self.parent:
            nx = max(0, min(touch.x - self._drag_offset[0], self.parent.width - self.width))
            ny = max(56, min(touch.y - self._drag_offset[1], self.parent.height - self.height - 40))
            self.pos = (nx, ny)
            return True
        return False

    def _on_up(self, inst, touch):
        if self._dragging:
            self._dragging = False
            return True
        return False


class ArduinoThunarDesktopV9(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.ser = None
        self.open_windows = []
        self.spawn_count = 0
        self._pending_app_windows = []
        self.auto_sys_enabled = True

        # Tetris durumu (Python tahta + Arduino blok sirasi)
        self.tetris_running = False
        self.tetris_score = 0
        self.tetris_lines = 0
        self.next_piece_id = random.randint(0, 6)
        self.awaiting_arduino_piece = False
        self.tetris_boards = []
        self.tetris_previews = []
        self.tetris_info_labels = []

        self._latest_ram_pct = 0.0
        self._latest_cpu_pct = 0.0
        self.latest_sys_text = "SRAM: - | CPU: - | Durum: Bagli Degil"

        self.file_rows_boxes = []
        self.file_content_inputs = []
        self.calc_result_labels = []
        self.terminal_labels = []
        self.sys_monitor_labels = []
        self.graph_widgets = []
        self.proc_list_boxes = []

        self._ls_active = False
        self._ls_buffer = []
        self._cat_active = False
        self._cat_buffer = []

        with self.canvas.before:
            Color(0.06, 0.08, 0.13, 1)
            self.wall = Rectangle(pos=self.pos, size=self.size)
            # Dekoratif arka plan grafik cizgileri
            Color(0.11, 0.16, 0.25, 0.55)
            self.bg_grid_lines = []
            for i in range(1, 14):
                gx = i * 110
                self.bg_grid_lines.append(Line(points=[gx, 0, gx, 1400], width=1))
        self.bind(pos=self._update_wall, size=self._update_wall)

        # Ust Panel
        self.top_bar = BoxLayout(size_hint=(1, None), height=36, pos=(0, self.height - 36), padding=[8, 3], spacing=6)
        with self.top_bar.canvas.before:
            Color(0.13, 0.16, 0.24, 1)
            self.top_bg = Rectangle(pos=self.top_bar.pos, size=self.top_bar.size)
        self.top_bar.bind(
            pos=lambda inst, val: setattr(self.top_bg, "pos", val),
            size=lambda inst, val: setattr(self.top_bg, "size", val),
        )
        self.bind(size=self._layout_bars)

        self.port_in = TextInput(text=detect_ports()[0], multiline=False, size_hint_x=0.20)
        self.conn_btn = Button(text="Baglan", size_hint_x=0.13)
        self.conn_btn.bind(on_press=self.toggle_conn)

        self.info_lbl = Label(text="UNO OS v9 | Bagli Degil", size_hint_x=0.47, halign="left", valign="middle")
        self.info_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        self.clk_lbl = Label(text="00:00:00", size_hint_x=0.20)

        self.top_bar.add_widget(self.port_in)
        self.top_bar.add_widget(self.conn_btn)
        self.top_bar.add_widget(self.info_lbl)
        self.top_bar.add_widget(self.clk_lbl)
        self.add_widget(self.top_bar)

        # Alt Dock
        self.dock = BoxLayout(size_hint=(None, None), size=(940, 44), pos=((self.width - 940) / 2, 6), spacing=6, padding=[6, 4])
        with self.dock.canvas.before:
            Color(0.14, 0.18, 0.27, 0.98)
            self.dock_bg = Rectangle(pos=self.dock.pos, size=self.dock.size)
        self.dock.bind(
            pos=lambda inst, val: setattr(self.dock_bg, "pos", val),
            size=lambda inst, val: setattr(self.dock_bg, "size", val),
        )

        for lbl, wtype in [
            ("+ Tetris", "tetris"),
            ("+ Gorev Yon.", "sysmon"),
            ("+ Dosyalar", "files"),
            ("+ Arduino Kod", "pincode"),
            ("+ Hesap Mak.", "calc"),
            ("+ Terminal", "term"),
        ]:
            b = Button(text=lbl)
            b.bind(on_press=lambda inst, wt=wtype: self.launch_app(wt))
            self.dock.add_widget(b)
        self.add_widget(self.dock)

        Window.bind(on_key_down=self._on_key_down)

        self.launch_app("sysmon", alloc_sram=False)
        self.launch_app("tetris", alloc_sram=True)

        Clock.schedule_interval(self.poll_serial, 0.05)
        Clock.schedule_interval(self.tick_clock, 1.0)
        Clock.schedule_interval(self.poll_auto_sys, 0.6)
        Clock.schedule_interval(self.tetris_gravity_tick, 0.55)

    def _update_wall(self, *_):
        self.wall.pos = self.pos
        self.wall.size = self.size
        for idx, ln in enumerate(self.bg_grid_lines):
            gx = (idx + 1) * 110
            ln.points = [gx, 0, gx, self.height]

    def _layout_bars(self, *_):
        self.top_bar.pos = (0, self.height - self.top_bar.height)
        self.dock.pos = ((self.width - self.dock.width) / 2, 6)

    def tick_clock(self, _dt):
        self.clk_lbl.text = time.strftime("%H:%M:%S")

    def poll_auto_sys(self, _dt):
        if self.auto_sys_enabled and self.ser and self.ser.is_open:
            self.send_cmd("SYS", quiet=True)
        elif not (self.ser and self.ser.is_open):
            for gw in self.graph_widgets:
                gw.push_sample(self._latest_ram_pct, 0.0)

    def _on_key_down(self, _win, key, _scancode, codepoint, _modifiers):
        for child in self.walk():
            if isinstance(child, TextInput) and child.focus:
                return False

        if not self.tetris_running:
            return False

        if key == 276 or (codepoint and codepoint.lower() == "a"):  # Sol
            self.tetris_move(-1, 0)
            return True
        if key == 275 or (codepoint and codepoint.lower() == "d"):  # Sag
            self.tetris_move(1, 0)
            return True
        if key == 274 or (codepoint and codepoint.lower() == "s"):  # Asagi
            self.tetris_move(0, 1)
            return True
        if key == 273 or (codepoint and codepoint.lower() == "w"):  # Yukari / Dondur
            self.tetris_rotate()
            return True
        return False

    def _update_tetris_labels(self):
        nxt_ch = TETROMINOES[self.next_piece_id % 7][0]
        src = "Arduino" if (self.ser and self.ser.is_open) else "Yerel"
        durum = "Aktif" if self.tetris_running else "Durdu"
        txt = (
            f"Durum: {durum} ({src})  |  Skor: {self.tetris_score}  |  Satir: {self.tetris_lines}\n"
            f"Siradaki: {nxt_ch}  |  Tuslar: Sol / Sag / Asagi / Yukari"
        )
        for lbl in self.tetris_info_labels:
            lbl.text = txt
        for prev in self.tetris_previews:
            prev.set_piece_type(self.next_piece_id)

    def start_tetris(self):
        self.tetris_running = True
        self.tetris_score = 0
        self.tetris_lines = 0
        self.awaiting_arduino_piece = False
        for brd in self.tetris_boards:
            brd.clear_board()
        self._update_tetris_labels()

        if self.ser and self.ser.is_open:
            self.awaiting_arduino_piece = True
            self.send_cmd("T_START", quiet=True)
        else:
            p = random.randint(0, 6)
            self.next_piece_id = random.randint(0, 6)
            self._spawn_piece(p)

    def _request_next_piece(self):
        if self.ser and self.ser.is_open:
            self.awaiting_arduino_piece = True
            self.send_cmd("T_NEXT", quiet=True)
        else:
            p = self.next_piece_id
            self.next_piece_id = random.randint(0, 6)
            self._spawn_piece(p)

    def _spawn_piece(self, ptype: int):
        for brd in self.tetris_boards:
            if brd.collides(ptype, 3, 0, 0):
                self.tetris_running = False
                self._update_tetris_labels()
                self.log(f"[TETRIS] Oyun Bitti! Skor: {self.tetris_score}")
                if self.ser and self.ser.is_open:
                    self.send_cmd(f"T_STAT {self.tetris_score} {self.tetris_lines}", quiet=True)
                return
            brd.set_piece(ptype, 3, 0, 0)
        self._update_tetris_labels()

    def tetris_move(self, dx: int, dy: int):
        if not self.tetris_running or self.awaiting_arduino_piece:
            return
        for brd in self.tetris_boards:
            if not brd.has_piece:
                continue
            nx = brd.piece_x + dx
            ny = brd.piece_y + dy
            if not brd.collides(brd.piece_type, nx, ny, brd.piece_rot):
                brd.set_piece(brd.piece_type, nx, ny, brd.piece_rot)
            elif dy > 0:
                cleared = brd.lock_piece()
                if cleared > 0:
                    self.tetris_lines += cleared
                    self.tetris_score += cleared * 100
                else:
                    self.tetris_score += 10
                if self.ser and self.ser.is_open:
                    self.send_cmd(f"T_STAT {self.tetris_score} {self.tetris_lines}", quiet=True)
                self._request_next_piece()

    def tetris_rotate(self):
        if not self.tetris_running or self.awaiting_arduino_piece:
            return
        for brd in self.tetris_boards:
            if not brd.has_piece:
                continue
            nrot = (brd.piece_rot + 1) % 4
            if not brd.collides(brd.piece_type, brd.piece_x, brd.piece_y, nrot):
                brd.set_piece(brd.piece_type, brd.piece_x, brd.piece_y, nrot)

    def tetris_gravity_tick(self, _dt):
        if self.tetris_running and not self.awaiting_arduino_piece:
            self.tetris_move(0, 1)

    def _next_pos(self):
        self.spawn_count += 1
        offset = (self.spawn_count * 24) % 160
        x = max(20, min(25 + offset, max(20, self.width - 480)))
        y = max(65, min(115 + offset, max(65, self.height - 440)))
        return (x, y)

    def _register_window(self, win: DesktopWindow):
        win._on_close_cb = self._on_window_closed
        self.open_windows.append(win)
        self.add_widget(win)
        win.bring_to_front()
        self.refresh_process_lists()

    def _on_window_closed(self, win: DesktopWindow):
        if win in self.open_windows:
            self.open_windows.remove(win)
        if win.sram_app_id is not None and self.ser and self.ser.is_open:
            self.send_cmd(f"APP_CLOSE {win.sram_app_id}", quiet=True)
            Clock.schedule_once(lambda *_: self.send_cmd("SYS", quiet=True), 0.12)
        self.refresh_process_lists()

    def refresh_process_lists(self):
        for pbox in self.proc_list_boxes:
            pbox.clear_widgets()
            if not self.open_windows:
                pbox.add_widget(Label(text="Acik pencere yok", size_hint_y=None, height=26))
                continue
            for idx, w in enumerate(self.open_windows):
                row = BoxLayout(size_hint_y=None, height=28, spacing=4)
                tag = f" [SRAM#{w.sram_app_id}]" if w.sram_app_id is not None else " [GUI]"
                lbl = Label(text=f"#{idx+1} {w.win_title}{tag}", size_hint_x=0.58, halign="left", valign="middle")
                lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))

                focus_b = Button(text="One Al", size_hint_x=0.22)
                focus_b.bind(on_press=lambda _inst, target=w: target.bring_to_front())

                kill_b = Button(text="Kapat", size_hint_x=0.20)
                kill_b.bind(on_press=lambda _inst, target=w: target.close_win())

                row.add_widget(lbl)
                row.add_widget(focus_b)
                row.add_widget(kill_b)
                pbox.add_widget(row)

    def launch_app(self, wtype: str, alloc_sram: bool = True):
        pos = self._next_pos()
        if wtype == "tetris":
            win = self._make_tetris_window(pos)
            short_name = "tetris"
        elif wtype == "sysmon":
            win = self._make_sysmon_window(pos)
            short_name = "sysmon"
        elif wtype == "files":
            win = self._make_files_window(pos)
            short_name = "files"
        elif wtype == "pincode":
            win = self._make_pincode_window(pos)
            short_name = "pincode"
        elif wtype == "calc":
            win = self._make_calc_window(pos)
            short_name = "calc"
        else:
            win = self._make_term_window(pos)
            short_name = "term"

        self._register_window(win)

        if alloc_sram and self.ser and self.ser.is_open:
            self._pending_app_windows.append(win)
            self.send_cmd(f"APP_OPEN {short_name}", quiet=True)
            Clock.schedule_once(lambda *_: self.send_cmd("SYS", quiet=True), 0.12)

    def _make_tetris_window(self, pos):
        root_box = BoxLayout(orientation="vertical", padding=8, spacing=6)

        top_hud = BoxLayout(size_hint_y=None, height=74, spacing=8)
        info_lbl = Label(
            text="Durum: Hazir  |  Skor: 0  |  Satir: 0\nSiradaki: -  |  Tuslar: Sol / Sag / Asagi / Yukari",
            size_hint_x=0.72,
            halign="left",
            valign="middle",
        )
        info_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.tetris_info_labels.append(info_lbl)

        side_prev = BoxLayout(orientation="vertical", size_hint_x=0.28, spacing=2)
        side_prev.add_widget(Label(text="SIRADAKI", font_size="11sp", bold=True, size_hint_y=None, height=16))
        prev_widget = NextPiecePreviewWidget(size_hint=(1, 1))
        prev_widget.set_piece_type(self.next_piece_id)
        self.tetris_previews.append(prev_widget)
        side_prev.add_widget(prev_widget)

        top_hud.add_widget(info_lbl)
        top_hud.add_widget(side_prev)

        board = TetrisBoardWidget(size_hint=(1, 1))
        self.tetris_boards.append(board)

        pad = GridLayout(cols=4, spacing=4, size_hint_y=None, height=34)
        b_left = Button(text="< Sol")
        b_right = Button(text="Sag >")
        b_rot = Button(text="^ Dondur")
        b_down = Button(text="v Asagi")
        b_left.bind(on_press=lambda *_: self.tetris_move(-1, 0))
        b_right.bind(on_press=lambda *_: self.tetris_move(1, 0))
        b_rot.bind(on_press=lambda *_: self.tetris_rotate())
        b_down.bind(on_press=lambda *_: self.tetris_move(0, 1))
        pad.add_widget(b_left)
        pad.add_widget(b_right)
        pad.add_widget(b_rot)
        pad.add_widget(b_down)

        ctrl = BoxLayout(size_hint_y=None, height=34, spacing=6)
        start_b = Button(text="Yeni Oyun")
        start_b.bind(on_press=lambda *_: self.start_tetris())
        stop_b = Button(text="Durdur")
        stop_b.bind(on_press=lambda *_: (setattr(self, "tetris_running", False), self._update_tetris_labels()))
        ctrl.add_widget(start_b)
        ctrl.add_widget(stop_b)

        root_box.add_widget(top_hud)
        root_box.add_widget(board)
        root_box.add_widget(pad)
        root_box.add_widget(ctrl)
        return DesktopWindow("Tetris (Grafik + Arduino Blok Sirasi)", root_box, pos=pos, size=(390, 545))

    def _make_sysmon_window(self, pos):
        sbox = BoxLayout(orientation="vertical", padding=8, spacing=6)

        legend = Label(
            text="Mavi: Arduino SRAM %  |  Yesil: Arduino CPU %",
            size_hint_y=None,
            height=20,
            halign="left",
            valign="middle",
        )
        legend.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        graph = DualLiveGraphWidget(max_points=55, size_hint=(1, None), height=120)
        graph.push_sample(self._latest_ram_pct, self._latest_cpu_pct)
        self.graph_widgets.append(graph)

        detail_lbl = Label(
            text=self.latest_sys_text,
            size_hint_y=None,
            height=78,
            halign="left",
            valign="top",
        )
        detail_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.sys_monitor_labels.append(detail_lbl)

        quick_spawn = GridLayout(cols=3, spacing=4, size_hint_y=None, height=32)
        for lbl, wt in [("+ Tetris SRAM", "tetris"), ("+ Kod SRAM", "pincode"), ("+ Calc SRAM", "calc")]:
            qb = Button(text=lbl)
            qb.bind(on_press=lambda _i, t=wt: self.launch_app(t, alloc_sram=True))
            quick_spawn.add_widget(qb)

        btn_row = BoxLayout(size_hint_y=None, height=32, spacing=6)
        now_b = Button(text="Simdi Yenile")
        now_b.bind(on_press=lambda *_: self.send_cmd("SYS"))

        auto_b = Button(text="Oto: Acik" if self.auto_sys_enabled else "Oto: Kapali")

        def toggle_auto(*_):
            self.auto_sys_enabled = not self.auto_sys_enabled
            auto_b.text = "Oto: Acik" if self.auto_sys_enabled else "Oto: Kapali"
            if self.auto_sys_enabled:
                self.send_cmd("SYS")

        auto_b.bind(on_press=toggle_auto)
        btn_row.add_widget(now_b)
        btn_row.add_widget(auto_b)

        sbox.add_widget(Label(text="Acik Uygulamalar ve SRAM Bloklari:", bold=True, size_hint_y=None, height=22))
        proc_box = GridLayout(cols=1, spacing=3, size_hint_y=None)
        proc_box.bind(minimum_height=proc_box.setter("height"))
        proc_scroll = ScrollView(size_hint=(1, 1))
        proc_scroll.add_widget(proc_box)
        self.proc_list_boxes.append(proc_box)

        sbox.add_widget(legend)
        sbox.add_widget(graph)
        sbox.add_widget(detail_lbl)
        sbox.add_widget(quick_spawn)
        sbox.add_widget(btn_row)
        sbox.add_widget(proc_scroll)

        return DesktopWindow("Gorev Yoneticisi - UNO OS v9", sbox, pos=pos, size=(460, 445))

    def _make_files_window(self, pos):
        fbox = BoxLayout(orientation="vertical", padding=8, spacing=6)

        path_bar = BoxLayout(size_hint_y=None, height=32, spacing=4)
        path_lbl = Label(text="Konum: /", size_hint_x=0.72, halign="left", valign="middle")
        path_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        refresh_b = Button(text="Yenile", size_hint_x=0.28)
        refresh_b.bind(on_press=lambda *_: self.send_cmd("LS"))
        path_bar.add_widget(path_lbl)
        path_bar.add_widget(refresh_b)

        create_bar = BoxLayout(size_hint_y=None, height=34, spacing=4)
        entry_in = TextInput(text="yeni", multiline=False, hint_text="Klasor veya dosya (max 9)", size_hint_x=0.46)
        mkdir_b = Button(text="+ Klasor", size_hint_x=0.27)
        touch_b = Button(text="+ Dosya", size_hint_x=0.27)
        create_bar.add_widget(entry_in)
        create_bar.add_widget(mkdir_b)
        create_bar.add_widget(touch_b)

        rows_box = GridLayout(cols=1, spacing=3, size_hint_y=None)
        rows_box.bind(minimum_height=rows_box.setter("height"))
        scroll = ScrollView(size_hint=(1, 1))
        scroll.add_widget(rows_box)

        content_in = TextInput(text="", multiline=False, hint_text="Dosya icerigi...", size_hint_y=None, height=34)
        act_bar = BoxLayout(size_hint_y=None, height=34, spacing=4)
        read_b = Button(text="Oku")
        save_b = Button(text="Kaydet")
        del_b = Button(text="Sil")
        act_bar.add_widget(read_b)
        act_bar.add_widget(save_b)
        act_bar.add_widget(del_b)

        def refresh_soon():
            Clock.schedule_once(lambda *_: self.send_cmd("LS"), 0.25)

        mkdir_b.bind(on_press=lambda *_: (self.send_cmd(f"MKDIR {entry_in.text.strip()}"), refresh_soon()))
        touch_b.bind(on_press=lambda *_: (self.send_cmd(f"WRITE {entry_in.text.strip()} "), refresh_soon()))
        read_b.bind(on_press=lambda *_: self.send_cmd(f"CAT {entry_in.text.strip()}"))
        save_b.bind(on_press=lambda *_: (self.send_cmd(f"WRITE {entry_in.text.strip()} {content_in.text}"), refresh_soon()))
        del_b.bind(on_press=lambda *_: (self.send_cmd(f"RM {entry_in.text.strip()}"), refresh_soon()))

        fbox.add_widget(path_bar)
        fbox.add_widget(create_bar)
        fbox.add_widget(scroll)
        fbox.add_widget(content_in)
        fbox.add_widget(act_bar)

        self.file_rows_boxes.append((rows_box, entry_in, path_lbl))
        self.file_content_inputs.append(content_in)
        return DesktopWindow("Thunar - EEPROM", fbox, pos=pos, size=(460, 380))

    def _make_pincode_window(self, pos):
        pbox = BoxLayout(orientation="vertical", padding=8, spacing=6)
        pbox.add_widget(Label(text="Saf Arduino C++ Kodu Yaz (satir satir calisir):", size_hint_y=None, height=22))
        code_in = TextInput(
            text="pinMode(13, OUTPUT);\ndigitalWrite(13, HIGH);\ndelay(200);\ndigitalWrite(13, LOW);",
            multiline=True,
            size_hint=(1, 1),
        )

        quick_row = GridLayout(cols=4, spacing=4, size_hint_y=None, height=34)
        for lbl, snippet in [
            ("Blink 13", "pinMode(13, OUTPUT);\ndigitalWrite(13, HIGH);\ndelay(200);\ndigitalWrite(13, LOW);"),
            ("Tone 600", "tone(9, 600, 150);"),
            ("NoTone 9", "noTone(9);"),
            ("Oku A0", "analogRead(A0);"),
        ]:
            b = Button(text=lbl)
            b.bind(on_press=lambda inst, s=snippet: setattr(code_in, "text", s))
            quick_row.add_widget(b)

        run_b = Button(text="Saf Kodu Arduino'da Calistir", size_hint_y=None, height=38)

        def run_raw_statements(*_):
            lines = [ln.strip() for ln in code_in.text.splitlines() if ln.strip() and not ln.strip().startswith("//")]
            for idx, stmt in enumerate(lines):
                Clock.schedule_once(lambda _dt, s=stmt: self.send_cmd(f"EXEC {s}"), idx * 0.08)

        run_b.bind(on_press=run_raw_statements)
        pbox.add_widget(code_in)
        pbox.add_widget(quick_row)
        pbox.add_widget(run_b)
        return DesktopWindow("Saf Arduino Kod Editoru", pbox, pos=pos, size=(440, 320))

    def _make_calc_window(self, pos):
        cbox = BoxLayout(orientation="vertical", padding=8, spacing=6)
        row_nums = BoxLayout(size_hint_y=None, height=34, spacing=6)
        num_a = TextInput(text="24", multiline=False, hint_text="Sayi A (veya ANS)")
        num_b = TextInput(text="8", multiline=False, hint_text="Sayi B")
        row_nums.add_widget(num_a)
        row_nums.add_widget(num_b)

        ops_grid = GridLayout(cols=4, spacing=4, size_hint_y=None, height=128)
        for op in ["+", "-", "*", "/", "%", "^", "SQRT", "AVG", "GCD", "LCM", "FACT", "FIB", "PRIME", "MIN", "MAX", "ABS"]:
            btn = Button(text=op)
            btn.bind(on_press=lambda inst, o=op: self.send_cmd(f"CALC {o} {num_a.text.strip() or '0'} {num_b.text.strip()}".strip()))
            ops_grid.add_widget(btn)

        res_lbl = Label(text="Sonuc: -", size_hint_y=None, height=28, halign="left", valign="middle")
        res_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.calc_result_labels.append(res_lbl)

        cbox.add_widget(row_nums)
        cbox.add_widget(ops_grid)
        cbox.add_widget(res_lbl)
        return DesktopWindow("Hesap Makinesi", cbox, pos=pos, size=(390, 255))

    def _make_term_window(self, pos):
        tbox = BoxLayout(orientation="vertical", padding=8, spacing=6)
        term_out = Label(text="Arduino Terminal hazir.\n", size_hint_y=None, halign="left", valign="top")
        term_out.bind(
            texture_size=lambda inst, val: setattr(inst, "height", val[1] + 16),
            size=lambda inst, val: setattr(inst, "text_size", (val[0], None)),
        )
        sc = ScrollView(size_hint=(1, 1))
        sc.add_widget(term_out)

        in_row = BoxLayout(size_hint_y=None, height=34, spacing=4)
        term_in = TextInput(text="", multiline=False, hint_text="Komut gir (T_START, T_NEXT, SYS, tone(9, 600, 150);)...")
        sb = Button(text="Gonder", size_hint_x=0.25)

        def submit(*_):
            txt = term_in.text.strip()
            if txt:
                self.send_cmd(txt)
                term_in.text = ""

        term_in.bind(on_text_validate=submit)
        sb.bind(on_press=submit)
        in_row.add_widget(term_in)
        in_row.add_widget(sb)

        tbox.add_widget(sc)
        tbox.add_widget(in_row)
        self.terminal_labels.append(term_out)
        return DesktopWindow("Terminal", tbox, pos=pos, size=(450, 340))

    def _rebuild_all_file_lists(self, entries):
        for rows_box, entry_in, path_lbl in self.file_rows_boxes:
            rows_box.clear_widgets()
            if not entries:
                rows_box.add_widget(Label(text="(bos)", size_hint_y=None, height=28))
                continue
            for kind, size_str, name in entries:
                prefix = "[KLASOR]" if kind == "DIR" else f"[DOSYA | {size_str}B]"
                btn = Button(
                    text=f"{prefix}  {name}",
                    size_hint_y=None,
                    height=30,
                    halign="left",
                    valign="middle",
                )
                btn.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0] - 12, val[1])))

                def pick(inst, n=name, ei=entry_in, pl=path_lbl):
                    ei.text = n
                    pl.text = f"Konum: / -> {n}"

                btn.bind(on_press=pick)
                rows_box.add_widget(btn)

    def _handle_tetris_line(self, msg: str):
        if "PIECE=" in msg:
            try:
                p_val = int(msg.split("PIECE=", 1)[1].split()[0]) % 7
                if "NEXT=" in msg:
                    self.next_piece_id = int(msg.split("NEXT=", 1)[1].split()[0]) % 7
                self.awaiting_arduino_piece = False
                self._spawn_piece(p_val)
            except Exception:
                self.awaiting_arduino_piece = False

    def _handle_sys_line(self, msg: str):
        parts = msg.split()
        kv = {}
        for p in parts[1:]:
            if "=" in p:
                k, v = p.split("=", 1)
                kv[k] = v

        free_b = kv.get("FREE_RAM", "?")
        used_raw = kv.get("USED_RAM", "0/2048")
        app_ram = kv.get("APP_RAM", "0")
        apps_raw = kv.get("APPS", "0/6")
        cpu_raw = kv.get("CPU", "0%").rstrip("%")
        uptime = kv.get("UPTIME", "?")
        slots = kv.get("SLOTS", "?")
        score_val = kv.get("SCORE", "0")
        ans = kv.get("ANS", "?")

        try:
            used_num = float(used_raw.split("/")[0])
            ram_pct = (used_num / 2048.0) * 100.0
        except Exception:
            ram_pct = 0.0

        try:
            cpu_pct = float(cpu_raw)
        except Exception:
            cpu_pct = 0.0

        self._latest_ram_pct = ram_pct
        self._latest_cpu_pct = cpu_pct

        for gw in self.graph_widgets:
            gw.push_sample(ram_pct, cpu_pct)

        self.latest_sys_text = (
            f"SRAM: %{ram_pct:.1f} ({used_raw}B) | Bos: {free_b}B | App SRAM: {app_ram}B ({apps_raw})\n"
            f"CPU: %{cpu_pct:.0f} | Skor: {score_val} | Sure: {uptime} | EEPROM: {slots} | ANS: {ans}"
        )
        for lbl in self.sys_monitor_labels:
            lbl.text = self.latest_sys_text

        if self.ser and self.ser.is_open:
            self.info_lbl.text = f"UNO OS v9 | SRAM %{ram_pct:.0f} | CPU %{cpu_pct:.0f} | Skor {score_val}"

    def log(self, msg: str, quiet: bool = False):
        if not quiet:
            for lbl in self.terminal_labels:
                lbl.text += msg + "\n"

        if msg.startswith("TETRIS "):
            self._handle_tetris_line(msg)
            return

        if msg.startswith("OK APP_OPEN ID="):
            try:
                id_part = msg.split("ID=", 1)[1].split()[0]
                aid = int(id_part)
                if self._pending_app_windows:
                    w = self._pending_app_windows.pop(0)
                    w.sram_app_id = aid
                    self.refresh_process_lists()
            except Exception:
                pass
            return

        if msg.startswith("SYS "):
            self._handle_sys_line(msg)
            return

        if msg.startswith("OK ANS=") or msg.startswith("OK PRIME"):
            for cl in self.calc_result_labels:
                cl.text = f"Sonuc: {msg}"

        if msg == "BEGIN_LS":
            self._ls_active = True
            self._ls_buffer = []
            return
        if msg == "END_LS":
            self._ls_active = False
            self._rebuild_all_file_lists(self._ls_buffer)
            return
        if self._ls_active:
            if msg != "(bos)":
                parts = msg.split("\t", 2)
                if len(parts) == 3:
                    self._ls_buffer.append((parts[0], parts[1], parts[2]))
            return

        if msg == "BEGIN_CAT":
            self._cat_active = True
            self._cat_buffer = []
            return
        if msg == "END_CAT":
            self._cat_active = False
            joined = "\n".join(self._cat_buffer)
            for ci in self.file_content_inputs:
                ci.text = joined
            return
        if self._cat_active:
            self._cat_buffer.append(msg)

    def toggle_conn(self, *_):
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.ser = None
            self.conn_btn.text = "Baglan"
            self.info_lbl.text = "UNO OS v9 | Bagli Degil"
            self.log("[!] Baglanti kapatildi.")
            return

        port = self.port_in.text.strip()
        try:
            self.ser = serial.Serial(port, 115200, timeout=0.2)
            time.sleep(2.0)
            self.ser.reset_input_buffer()
            self.conn_btn.text = "Kes"
            self.info_lbl.text = f"UNO OS v9 | {port}"
            self.log(f"[+] {port} baglandi.")
            self.send_cmd("SYS")
            Clock.schedule_once(lambda *_: self.send_cmd("LS"), 0.25)
        except Exception as exc:
            self.info_lbl.text = "UNO OS v9 | Hata"
            self.log(f"[!] Baglanti hatasi: {exc}")

    def send_cmd(self, cmd: str, quiet: bool = False):
        cmd = cmd.rstrip("\r\n")
        if not cmd.strip():
            return
        if not self.ser or not self.ser.is_open:
            if not quiet:
                self.log("[!] Once seri porta baglan.")
            return
        try:
            self.ser.write((cmd + "\n").encode("utf-8"))
            self.ser.flush()
            if not quiet:
                self.log(f"> {cmd}")
        except Exception as exc:
            if not quiet:
                self.log(f"[!] Yazma hatasi: {exc}")

    def poll_serial(self, _dt):
        if not self.ser or not self.ser.is_open:
            return
        try:
            while self.ser.in_waiting:
                line = self.ser.readline().decode("utf-8", errors="replace").rstrip("\r\n")
                if line:
                    self.log(line)
        except Exception as exc:
            self.log(f"[!] Okuma hatasi: {exc}")


class ArduinoThunarDesktopV9App(App):
    def build(self):
        self.title = "Arduino Thunar Masaüstü v9"
        return ArduinoThunarDesktopV9()


if __name__ == "__main__":
    ArduinoThunarDesktopV9App().run()
