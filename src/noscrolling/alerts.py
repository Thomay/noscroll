"""Alerts. For now: an always-on-top popup with a roast."""

import tkinter as tk
from collections.abc import Callable
from tkinter import font as tkfont
from typing import Protocol


class Alert(Protocol):
    """Anything that can deliver a roast. Swap PopupAlert for another implementation."""

    def show(self, title: str, message: str) -> None: ...


class PopupAlert:
    """One always-on-top window. A new alert updates it instead of stacking windows.

    Needs a Tk root that the main loop keeps pumping with root.update().
    `on_recalibrate` adds an "I wasn't on my phone" button for false alarms.
    """

    def __init__(
        self,
        root: tk.Tk,
        sound: bool = True,
        on_recalibrate: Callable[[], None] | None = None,
    ) -> None:
        self._root = root
        self._sound = sound
        self._on_recalibrate = on_recalibrate
        self._window = window = tk.Toplevel(root)
        window.withdraw()
        window.title("noscrolling")
        window.attributes("-topmost", True)
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", window.withdraw)

        base = tkfont.nametofont("TkDefaultFont", root=root)
        title_font, text_font = base.copy(), base.copy()
        title_font.configure(size=18, weight="bold")
        text_font.configure(size=13)
        self._fonts = (title_font, text_font)  # Tk drops fonts that get garbage collected

        frame = tk.Frame(window, padx=28, pady=22)
        frame.pack()
        self._title = tk.Label(frame, font=title_font, fg="#c0392b")
        self._title.pack(anchor="w")
        self._message = tk.Label(frame, font=text_font, wraplength="300p", justify="left")
        self._message.pack(anchor="w", pady=(10, 18))
        buttons = tk.Frame(frame)
        buttons.pack(anchor="e")
        if on_recalibrate is not None:
            tk.Button(buttons, text="I wasn't on my phone", command=self._false_alarm).pack(
                side="left", padx=(0, 8)
            )
        tk.Button(buttons, text="Fine, I'll put it down", command=window.withdraw).pack(side="left")

    def show(self, title: str, message: str) -> None:
        self._title.configure(text=title)
        self._message.configure(text=message)
        self._center()
        # Unlike deiconify, `wm state normal` doesn't force focus on Windows:
        # a false alarm mustn't eat your keystrokes.
        self._window.state("normal")
        self._window.lift()
        if self._sound:
            self._root.bell()

    def _false_alarm(self) -> None:
        """You were looking at the screen, so the baseline is off: learn it again."""
        self._window.withdraw()
        if self._on_recalibrate is not None:
            self._on_recalibrate()

    def _center(self) -> None:
        window = self._window
        window.update_idletasks()
        x = (window.winfo_screenwidth() - window.winfo_reqwidth()) // 2
        y = (window.winfo_screenheight() - window.winfo_reqheight()) // 3
        window.geometry(f"+{x}+{y}")
        window.update_idletasks()  # apply the move now: `wm state normal` won't flush it
