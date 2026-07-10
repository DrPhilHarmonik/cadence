"""CadenceApp — the Textual TUI shell.

Owns the database lifecycle (init on mount) and global bindings, and pushes
the Dashboard. Detail screens for each domain are added in later phases.
"""
from textual.app import App
from textual.binding import Binding

import db
from screens.dashboard import Dashboard


class CadenceApp(App):
    CSS_PATH = "cadence.tcss"
    TITLE = "Cadence"
    SCREENS = {"dashboard": Dashboard}
    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit"),
    ]

    def on_mount(self) -> None:
        db.init_db()
        self.push_screen("dashboard")


def main() -> None:
    CadenceApp().run()


if __name__ == "__main__":
    main()
