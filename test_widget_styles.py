"""Regression checks for the shared Tk controls; skip when Tk has no display."""
import tkinter as tk
from tkinter import ttk
import unittest

from planar_magnetics_studio import CoilApp


class WidgetStyleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Tk display unavailable: {exc}") from exc
        cls.root.withdraw()
        cls.addClassCleanup(cls.root.destroy)
        CoilApp._configure_theme(cls.root)
        cls.style = ttk.Style(cls.root)

    def luminance(self, color):
        rgb = [n / 65535 for n in self.root.winfo_rgb(color)]
        linear = [n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4 for n in rgb]
        return sum(n * weight for n, weight in zip(linear, (.2126, .7152, .0722)))

    def test_combobox_text_stays_readable_with_and_without_selection(self):
        for state in (('readonly',), ('readonly', 'focus'), ('readonly', 'pressed'),
                      ('readonly', 'focus', 'pressed'), ('disabled', 'readonly')):
            for fg, bg in [('foreground','fieldbackground'), ('selectforeground','selectbackground')]:
                with self.subTest(state=state, text=fg):
                    colors = [self.style.lookup('TCombobox', name, state) for name in (fg,bg)]
                    darker, lighter = sorted(self.luminance(c) for c in colors)
                    self.assertGreaterEqual((lighter + .05) / (darker + .05), 4.5)

    def test_locked_entry_text_stays_readable(self):
        for name in ('TEntry', 'TSpinbox'):
            with self.subTest(widget=name):
                colors = [self.style.lookup(name, option, ('disabled',))
                          for option in ('foreground', 'fieldbackground')]
                darker, lighter = sorted(self.luminance(c) for c in colors)
                self.assertGreaterEqual((lighter + .05) / (darker + .05), 4.5)

    def test_tab_has_a_focus_cue_without_a_dashed_focus_element(self):
        def elements(layout):
            for element, options in layout:
                yield element.rsplit('.', 1)[-1]
                yield from elements(options.get('children', []))

        self.assertNotIn('focus', elements(self.style.layout('TNotebook.Tab')))
        def palette(state):
            return tuple(self.style.lookup('TNotebook.Tab', option, state)
                         for option in ('foreground', 'background', 'bordercolor'))
        self.assertNotEqual(palette(('selected', 'focus')), palette(('selected',)))


if __name__ == '__main__':
    unittest.main()
