"""Edit measured Maxwell results for one terminal choice and RMS drive."""
from itertools import combinations_with_replacement
import math
import tkinter as tk
from tkinter import ttk

import planar_magnetics_help as guide
from planar_magnetics_comparison import matching_heat, validate_reference


def _reading(text, signed):
    text = text.strip().replace("−", "-")
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        raise ValueError("Enter a number or leave the cell blank.") from None
    if not math.isfinite(value):
        raise ValueError("Enter a finite number.")
    if value < 0 and not signed:
        raise ValueError("Enter zero or a positive value.")
    return value


def ask_reference(parent, names, title, currents, initial=None):
    """Return symmetric reference matrices and heat for this drive, or None on cancel.

    Missing cells stay None. An entirely blank matrix is returned as None,
    and an entirely blank loss column gives an empty list of drives.
    """
    # Use the analysis window's shared helpers without a circular import.
    from planar_magnetics_dialogs import (ERROR, INK, MUTED, NAVY, PALE, PAPER,
                                          _label, _place, _scroll_body)

    heat = matching_heat(initial, currents)
    owner = parent.winfo_toplevel()
    win = tk.Toplevel(owner)
    win.withdraw()
    win.transient(owner)
    win.title("Maxwell reference")
    win.configure(bg=PAPER)
    guide.bind_help(win, "maxwell")

    def wrap(label):
        reserve = 6 + 2 * int(label.cget("padx"))
        label.bind("<Configure>", lambda e: label.configure(wraplength=max(1, e.width - reserve)))
        return label

    header = tk.Frame(win, bg=NAVY, padx=16, pady=12)
    header.pack(fill="x")
    guide.button(header, "maxwell", full=True).pack(side="right", padx=(10, 0))
    wrap(_label(header, "Maxwell reference", 15, PAPER, NAVY, True)).pack(fill="x")
    wrap(_label(header, title, 10, PAPER, NAVY, justify="left")).pack(fill="x", pady=(3, 0))

    footer = tk.Frame(win, bg=PALE, padx=16, pady=10)
    footer.pack(side="bottom", fill="x")
    error = wrap(_label(footer, "", 9, ERROR, PALE, justify="left"))
    panel = tk.Frame(win, bg=PAPER)
    panel.pack(fill="both", expand=True)
    body = _scroll_body(panel)
    for i in range(3):
        body.columnconfigure(i, weight=1, uniform="reference")

    def note(row, text):
        wrap(_label(body, text, 9, MUTED, justify="left")).grid(
            row=row, columnspan=3, sticky="ew", padx=16, pady=(10, 6))

    def caption(row, col, text, heading=False):
        wrap(_label(body, text, 10, NAVY if heading else INK, PALE if heading else PAPER,
                    heading, padx=6, pady=4, justify="left")).grid(
            row=row, column=col, sticky="ew", padx=(10 if col == 0 else 0, 10 if col == 2 else 0))

    def reveal(event):
        field = event.widget
        viewport = body.master
        top = field.winfo_y()
        if (top < viewport.canvasy(0) or
                top + field.winfo_height() > viewport.canvasy(viewport.winfo_height())):
            viewport.yview_moveto(max(0, top - 48) / max(1, body.winfo_height()))

    entries = {}

    def cell(row, col, key, label, value=None, signed=False):
        field = ttk.Entry(body, justify="right", width=1)
        field.grid(row=row, column=col, sticky="ew", padx=(6, 16 if col == 2 else 6), pady=3)
        if value is not None:
            field.insert(0, str(float(value)))
        field.bind("<FocusIn>", reveal)
        entries[key] = field, label, signed

    initial = initial or {}
    note(0, "Positive current enters IN. Reversing one winding changes the signs of its "
            "mutual R and L entries. Leave unavailable values blank. Zero is a measured value.")
    for col, label in enumerate(("Winding pair", "RAC (mΩ)", "L (µH)")):
        caption(1, col, label, True)
    n = len(names)
    pairs = list(combinations_with_replacement(range(n), 2))
    for row, (i, j) in enumerate(pairs, 2):
        pair = f"{names[i]} / {names[j]}"
        caption(row, 0, pair)
        for col, key in enumerate(("R_mohm", "L_uH"), 1):
            source = initial.get(key)
            cell(row, col, (key, i, j), f"{pair} · {'RAC' if col == 1 else 'L'}",
                 None if source is None else source[i][j], signed=i != j)

    row = 2 + len(pairs)
    note(row, "Use the loss for this drive. Include fixture copper only for jumper or boundary "
              "terminals. For a sine, divide peak amperes by √2 to get RMS amperes.")
    for col, label in enumerate(("Winding", "Drive (A RMS)", "Loss (mW)")):
        caption(row + 1, col, label, True)
    for i, name in enumerate(names):
        r = row + 2 + i
        caption(r, 0, name)
        caption(r, 1, f"{currents[i]:+.9g}" if currents[i] else "0")
        cell(r, 2, i, f"{name} loss", None if heat is None else heat[i])
    body.grid_rowconfigure(row + 2 + n, minsize=12)
    result = None

    def accept(event=None):
        nonlocal result
        if event is not None and event.widget == cancel:
            win.destroy()
            return "break"
        values = {}
        for key, (field, label, signed) in entries.items():
            try:
                values[key] = _reading(field.get(), signed)
            except ValueError as exc:
                error.configure(text=f"{label}  ·  {exc}")
                error.pack(fill="x", pady=(0, 5), before=buttons)
                field.focus_set()
                field.selection_range(0, "end")
                return "break"
        if all(x is None for x in values.values()):
            error.configure(text="Enter at least one Maxwell value.")
            error.pack(fill="x", pady=(0, 5), before=buttons)
            return "break"
        losses = tuple(values[i] for i in range(n))
        result = {"drives": [(tuple(currents), losses)] if any(x is not None for x in losses) else []}
        for key in ("R_mohm", "L_uH"):
            matrix = [[None] * n for _ in names]
            for i, j in pairs:
                matrix[i][j] = matrix[j][i] = values[key, i, j]
            result[key] = matrix if any(matrix[i][j] is not None for i, j in pairs) else None
        try:
            validate_reference(result, n)
        except ValueError as exc:
            result = None
            error.configure(text=str(exc))
            error.pack(fill="x", pady=(0, 5), before=buttons)
            return "break"
        win.destroy()
        return "break"

    buttons = tk.Frame(footer, bg=PALE)
    buttons.pack(fill="x")
    ttk.Button(buttons, text="Apply reference", style="Accent.TButton", command=accept).pack(side="right")
    cancel = ttk.Button(buttons, text="Cancel", width=-6, command=win.destroy)
    cancel.pack(side="right", padx=8)
    win.bind("<Escape>", lambda _: win.destroy())
    win.bind("<Return>", accept)
    win.bind("<KP_Enter>", accept)
    scale = max(1., owner.winfo_fpixels("1i") / 96.)
    win.minsize(min(int(410 * scale), win.winfo_screenwidth() - 24),
                min(int(300 * scale), win.winfo_screenheight() - 86))
    _place(win, owner, 565, 420)
    win.deiconify()
    win.wait_visibility()
    win.update_idletasks()
    height = sum(w.winfo_reqheight() for w in (header, body, footer))
    _place(win, owner, 565, min(round(720 * scale), height + 4), measured_height=True)
    win.grab_set()
    next(iter(entries.values()))[0].focus_set()
    win.wait_window()
    return result
