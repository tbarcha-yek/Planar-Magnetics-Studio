"""Opt-in device inductance comparison and LTspice field inputs."""
from concurrent.futures import Future
from threading import Thread
import tkinter as tk
from tkinter import ttk, messagebox

from planar_magnetics_dialogs import ask_export, _place, PAPER, NAVY, INK
from planar_magnetics_inductance import field_choices, field_inductance, field_report


STATIC = "Static window energy"
LOW = "Gap fringing at 100 Hz"


def field_fields(models, f_khz):
    return [("inductance", "Inductance from", next(iter(models)), list(models)),
            ("field_f", "AC field frequency (kHz)", "%g" % f_khz, None),
            ("field_mesh", "Field mesh", "Standard", ["Standard", "Fine"])]


def run_field(parent, operation):
    """Keep Tk responsive during a modal field calculation. No Tk in worker."""
    wait = tk.Toplevel(parent)
    wait.title("Field inductance")
    wait.transient(parent)
    wait.configure(bg=PAPER)
    wait.protocol("WM_DELETE_WINDOW", lambda: None)
    tk.Label(wait, text="Solving the device field…", fg=NAVY, bg=PAPER).pack(pady=(14, 8))
    progress = ttk.Progressbar(wait, mode="indeterminate")
    progress.pack(fill="x", padx=20)
    _place(wait, parent, 340, 95)
    wait.wait_visibility()
    wait.grab_set()
    progress.start()
    future = Future()

    def calculate():
        try:
            future.set_result(operation())
        except Exception as exc:
            future.set_exception(exc)

    def poll():
        if future.done():
            progress.stop()
            wait.destroy()
        else:
            wait.after(80, poll)

    Thread(target=calculate, daemon=True).start()
    poll()
    if wait.winfo_exists():
        wait.wait_window()
    return future.result()


def show_field(parent, d, plan, stack, core, mat, *, f_khz, temp_C,
               gap_mm, t_adh_um, pcb_bottom_clearance_mm):
    models = {LOW: None, **field_choices(t_adh_um)}
    prm = ask_export(
        parent, "Field inductance", field_fields(models, f_khz) +
        [("temp", "Copper temperature (°C)", "%g" % temp_C, None)],
        note="The 100 Hz check compares open self-inductance with static magnetizing "
             "inductance. Other choices use the entered AC frequency for the device "
             "matrix and terminal shorts. All exclude external leads." +
             (" Bonded Coupled foil is unavailable pending validation." if t_adh_um else ""),
        accept_label="Solve")
    if not prm:
        return
    model = models[prm["inductance"]]
    params = dict(gap_mm=gap_mm, t_adh_um=t_adh_um, pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                  mesh=prm["field_mesh"].lower(), temp_C=float(prm["temp"]))

    def calculate():
        if model is None:
            from planar_magnetics_fringe import low_frequency_inductance
            return low_frequency_inductance(d, plan, stack, core, mat, **params).report()
        return field_report(field_inductance(d, plan, stack, core, mat, solver=model,
                                             f_hz=float(prm["field_f"])*1e3, **params))

    try:
        text = parent.context + "\n\n" + run_field(parent, calculate)
    except (ValueError, ArithmeticError, ImportError, RuntimeError, MemoryError) as exc:
        messagebox.showerror("Field inductance", str(exc) or "Insufficient memory.", parent=parent)
        return
    sheet = tk.Toplevel(parent)
    sheet.title("Field inductance")
    sheet.configure(bg=PAPER)
    _place(sheet, parent, 820, 540)
    label = tk.Label(sheet, text=prm["inductance"], background=PAPER, foreground=NAVY,
                     font="TkHeadingFont")
    label.pack(anchor="w", padx=14, pady=10)
    footer = tk.Frame(sheet, bg=PAPER)
    footer.pack(side="bottom", fill="x", padx=12, pady=6)

    def copy():
        sheet.clipboard_clear()
        sheet.clipboard_append(text)
        copy_button.configure(text="Copied")

    ttk.Button(footer, text="Close", command=sheet.destroy).pack(side="right")
    copy_button = ttk.Button(footer, text="Copy report", command=copy)
    copy_button.pack(side="right", padx=6)
    ybar = ttk.Scrollbar(sheet)
    ybar.pack(side="right", fill="y")
    xbar = ttk.Scrollbar(sheet, orient="horizontal")
    xbar.pack(side="bottom", fill="x")
    box = tk.Text(sheet, wrap="none", font="TkFixedFont", bg=PAPER, fg=INK,
                  relief="flat", padx=14, pady=8, xscrollcommand=xbar.set, yscrollcommand=ybar.set)
    box.pack(fill="both", expand=True)
    ybar.configure(command=box.yview)
    xbar.configure(command=box.xview)
    box.insert("end", text)
    box.configure(state="disabled")
    return sheet
