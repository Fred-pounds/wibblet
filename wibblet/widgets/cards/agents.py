"""The agent board: what Claude, Codex, Gemini... are doing right now."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import os
import time

from wibblet import agents
from wibblet.widgets.card import Widget
from wibblet.widgets.draw import GREEN, INK, PINK, PURPLE, YELLOW, hexc, rrect, stroke, text

ROWS = 4
CHIP = {"needs_you": (PINK, (1, 1, 1, 1)), "working": (YELLOW, INK), "done": (GREEN, INK)}


class AgentsWidget(Widget):
    id, title, color = "agents", "🤖  Agent board", PURPLE
    w, h = 380, 262

    def __init__(self, app):
        super().__init__(app)
        self.rows = []
        self.mtime = None
        self.next = 0

    def tick(self):
        now = time.time()
        try:
            m = os.path.getmtime(agents.FILE)
        except OSError:
            m = 0
        if m == self.mtime and now < self.next:
            return False
        self.mtime, self.next = m, now + 15  # refresh the timers every 15 s
        self.rows = agents.sessions(now)
        return True

    def draw(self, cr, t):
        self.frame(cr)
        now = time.time()
        if any(s["state"] == "done" for s in self.rows):
            rrect(cr, self.w - 132, 9, 56, 22, 11)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            text(cr, "clear ✓", self.w - 104, 12, "Sans Bold 8.5", INK, "center")
        y = 54
        if not self.rows:
            text(cr, "No agents at work right now 😴", 20, y + 6, "Sans Bold 11", INK)
            text(cr, "When Claude, Codex or Gemini start a job,", 20, y + 40, "Sans 9.5", hexc("7a6a99"))
            text(cr, "it shows up here and Ricky tells you when", 20, y + 57, "Sans 9.5", hexc("7a6a99"))
            text(cr, "it's done or needs you.", 20, y + 74, "Sans 9.5", hexc("7a6a99"))
            rrect(cr, 20, y + 110, self.w - 40, 34, 12)
            cr.set_source_rgb(*hexc("f1ecff"))
            cr.fill_preserve()
            stroke(cr, 2)
            text(cr, "Connect them:  fun agents connect", self.w / 2, y + 119, "Sans Bold 10", INK, "center")
            return
        for s in self.rows[:ROWS]:
            rrect(cr, 16, y, self.w - 32, 40, 12)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            where = f" · {s['project']}" if s.get("project") else ""
            text(cr, f"{s['icon']} {s['label']}{where}", 26, y + 4, "Sans Bold 10", INK, width=self.w - 140)
            line = s.get("note") if s["state"] == "needs_you" and s.get("note") else s.get("what") or "…"
            text(cr, line, 26, y + 21, "Sans 8.5", hexc("7a6a99"), width=self.w - 140)
            if s["state"] == "working":
                chip = f"⏳ {agents.ago(now - s.get('start', now))}"
            elif s["state"] == "needs_you":
                chip = "👋 you!"
            else:
                chip = f"✓ {agents.ago(s.get('secs', 0))}" if s.get("secs") else "✓ done"
            bg, fg = CHIP[s["state"]]
            rrect(cr, self.w - 104, y + 9, 76, 22, 11)
            cr.set_source_rgb(*bg)
            cr.fill_preserve()
            stroke(cr, 2)
            text(cr, chip, self.w - 66, y + 12, "Sans Bold 8.5", fg, "center")
            y += 46
        extra = len(self.rows) - ROWS
        if extra > 0:
            text(cr, f"+{extra} more · fun agents", 20, y + 2, "Sans 9", hexc("7a6a99"))

    def click(self, lx, ly, button=1):
        if self.w - 132 <= lx <= self.w - 76 and 9 <= ly <= 31 and any(s["state"] == "done" for s in self.rows):
            agents.clear_done()
            self.next = 0
            self.tick()
            self.app.redraw(self)
            return True
        return False
