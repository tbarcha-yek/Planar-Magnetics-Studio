"""Exercise the Results tab with actual Tk font measurements and geometry."""
from types import SimpleNamespace
import tkinter as tk
from tkinter import font, ttk
import unittest

from planar_magnetics_dialogs import AnalysisWindow, _scroll_body


class ResultsLayoutTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable ({exc})")
        self.addCleanup(self.root.destroy)
        root = self.root
        root.geometry("510x420")
        page = _scroll_body(root)
        self.window = SimpleNamespace(
            metric_bar=tk.Frame(root), compact_metrics=tk.Frame(page, padx=12),
            data=tk.Frame(page), badge=tk.Label(root), _place_badge=lambda: None,
            kind="coupling", context="Transformer", fields=[], title=root.title,
            notes=tk.Text(root), _mount=lambda fig: None, copy_button=ttk.Button(root))
        self.window.compact_metrics.pack(fill="x")
        self.window.data.pack(fill="x")
        style = ttk.Style(root)
        style.configure("Treeview.Heading", font=("Arial", 13, "bold"))
        style.configure("Treeview", font=("Arial", 13))
        self.body = font.Font(root=root, font=style.lookup("Treeview", "font"))
        self.heading = font.Font(root=root, font=style.lookup("Treeview.Heading", "font"))
        self.metrics = [("Inductance factor", "4460 nH/turn²"), ("Primary", "177.869 µH"),
                        ("Secondary", "28.459 µH"), ("Coupling", "0.998434")]
        columns = ("Winding", "P1", "S1", "Maximum winding current (A)")
        rows = [("Primary winding connection", "+1.000000", "-0.998434", "5.0"),
                ("S1", "-0.998434", "+1.000000", "18.0")]
        title = "Coupling coefficient matrix for the active winding connections at the selected frequency"
        AnalysisWindow._install(self.window, None, self.metrics, [(title, columns, rows)], "", {})
        root.update()

    def test_table_uses_header_and_cell_fonts(self):
        title, frame = self.window.data.winfo_children()
        tree, scrollbar = frame.winfo_children()
        self.assertLessEqual(title.winfo_reqwidth(), title.winfo_width())
        self.assertTrue(scrollbar.winfo_ismapped())
        for column in tree["columns"]:
            width = tree.column(column, "minwidth")
            self.assertGreater(width, self.heading.measure(tree.heading(column, "text")))
            for item in tree.get_children():
                self.assertGreater(width, self.body.measure(tree.set(item, column)))
        self.assertGreaterEqual(tree.bbox(tree.get_children()[0])[3], self.body.metrics("linespace"))

    def test_metric_values_and_units_follow_available_width(self):
        labels = self.window.metric_values[-1]
        for size in ("510x420", "1300x720", "510x420"):
            self.root.geometry(size)
            self.root.update()
            rows = {label.master.grid_info()["row"] for label in labels}
            self.assertEqual(len(rows) > 1, size.startswith("510"))
            for label, (_, value) in zip(labels, self.metrics):
                self.assertEqual(label.cget("text"), value)
                self.assertTrue(label.winfo_ismapped())
                self.assertGreaterEqual(label.winfo_width(), label.winfo_reqwidth())
                self.assertGreaterEqual(label.winfo_height(), label.winfo_reqheight())


if __name__ == "__main__":
    unittest.main()
