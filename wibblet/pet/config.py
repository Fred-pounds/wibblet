"""Ricky's sizes, timings, skins, idle lines and small shared helpers."""
import wibblet.pet  # noqa: F401  (GTK setup)
import datetime
import json
import os
import time

from wibblet import core


W, H = 250, 240


BODY_R = 36


FOOT_Y = H - 14          # where the feet touch the ground inside the window


SLEEP_AFTER = 180        # seconds of no input before Ricky naps


BREAK_AFTER = 300        # an idle stretch this long counts as a real break


HUNGRY_AFTER = 2 * 3600  # no break for this long -> hungry


PORT = int(os.environ.get("WIBBLET_PORT", "7777"))  # change for a second Ricky (demos, development)


OUTLINE = (0.17, 0.13, 0.25)


SKINS = {"default": (0.36, 0.78, 1.0), "bubblegum": (1.0, 0.48, 0.78)}


LINES = {
    "pet": ["Hehe, that tickles!", "Ricky Ricky! 💙", "Again! Again!", "Wheee!", "*happy wobble*",
            "You're my favourite human.", "Ta-daa! ✨", "I've been practising that one!"],
    "wake": ["Oh! You're back! 👀", "*yawn* ...I wasn't sleeping.", "Hi hi hi! Missed you!",
             "Break over? Let's GO! 🚀"],
    "hungry": ["I'm hungry... take a break? 🍪", "Psst. 2 hours! Stretch those legs!",
               "My tummy says: break time! 🥺", "Water? Snack? Walk? Anything? 🙏"],
    "idle": ["La la la~ 🎵", "Did you drink water? 💧", "You're doing great!", "Ricky.",
             "Commit early, commit often!", "*looks around curiously*", "Nice desktop you've got here."],
    "fed": ["Nom nom nom! 🍪 Thanks!", "Yum! Break XP for you!", "Refreshed! Let's go! ⚡"],
    "full": ["I'm still full! Come back later 😋"],
}


LIVE = {name: os.path.join(core.HOME, f"{name}.json") for name in ("weather", "focus", "gallery_now", "stickers")}


def read_live(name, max_age=None):
    try:
        with open(LIVE[name]) as f:
            data = json.load(f)
        if max_age and time.time() - data.get("t", 0) > max_age:
            return None
        return data
    except (OSError, ValueError):
        return None


def holiday(day=None):
    """Seasonal outfit for today: (outfit, greeting or None)."""
    import datetime
    d = day or datetime.date.today()
    first_friday_dec = next(datetime.date(d.year, 12, k) for k in range(1, 8)
                            if datetime.date(d.year, 12, k).weekday() == 4)
    ghana = core.settings().get("flavour") == "ghana"
    if ghana and d == first_friday_dec:
        return "straw", "Happy Farmers' Day! 🌾 Thank a farmer today!"
    if ghana and (d.month, d.day) in ((3, 6),):
        return "flag", "Happy Independence Day, Ghana! 🇬🇭 Freedom and justice!"
    if ghana and (d.month, d.day) == (7, 1):
        return "flag", "Happy Republic Day! 🇬🇭"
    if ghana and (d.month, d.day) == (9, 21):
        return "flag", "Happy Founders' Day! 🇬🇭"
    if (d.month, d.day) in ((12, 31), (1, 1)):
        return "newyear", "Happy New Year!! 🎆🥳"
    if (d.month, d.day) == (2, 14):
        return "hearts", "Happy Val's Day! 💖 You're loved!"
    if (d.month, d.day) == (10, 31):
        return "witch", "Boo! 🎃 Happy Halloween!"
    if d.month == 12 and d.day <= 26:
        return "santa", ("Merry Christmas!! 🎄🎁" if d.day == 25 else None)
    return None, None


def hsv(h, s=0.65, v=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]
