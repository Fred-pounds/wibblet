"""Hello plugin: a tiny example of everything a Wibblet plugin can do.

Try it:  fun plugins add examples/plugins/hello   (then restart Ricky: fun-pet)
"""
import random

# A quest you tick by hand (+1 on the quest card or Ricky's menu). Ids are namespaced for you.
QUESTS = [{"id": "text_friend", "name": "Text a friend", "icon": "💬", "goal": 1, "xp": 20}]

# Extra things Ricky might say when he's idle.
LINES = ["Fun fact: honey never spoils. 🍯",
         "When did you last drink water? 💧",
         "You're doing better than you think 💙"]

CHEERS = ["Tick! ✅ Another one down!", "Look at you go! 🚀", "That's how it's done ✨"]


def on_event(event, data):
    """Called when something happens. Return text for Ricky to say, or None."""
    if event == "todo_done":
        return random.choice(CHEERS)
    if event == "level_up":
        return f"Level {data['level']}! The hello plugin is proud of you 🎉"
    return None


def cards():
    """A small desktop card. Import UI code inside this function so the `fun` command stays fast."""
    import random as rnd
    from wibblet.widgets.card import Widget
    from wibblet.widgets.draw import BLUE, text

    class KindWords(Widget):
        id, title, color = "kind", "💌  Kind words", BLUE
        w, h = 300, 130
        WORDS = ["Small steps still move you forward.", "Rest is part of the work.",
                 "You've got this. Ricky says so.", "Progress, not perfection."]

        def __init__(self, app):
            super().__init__(app)
            self.word = rnd.choice(self.WORDS)

        def draw(self, cr, t):
            self.frame(cr)
            text(cr, self.word, 20, 56, "Sans Bold 12", width=self.w - 40, wrap=True)
            text(cr, "click for another", 20, 100, "Sans 9", (0.5, 0.45, 0.6, 1))

        def click(self, lx, ly, button=1):
            self.word = rnd.choice([w for w in self.WORDS if w != self.word])
            self.app.redraw(self)
            return True

    return [KindWords]
