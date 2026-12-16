#!/usr/bin/env python3
"""Star Catcher: a 60-second terminal arcade break. Catch stars, dodge rocks."""
import curses
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from wibblet import core  # noqa: E402

ROUND = 60
BASKET = "\\___/"
ITEMS = {  # char: (points, colour pair, weight)
    "*": (1, 1, 70),
    "$": (5, 2, 8),
    "@": (-3, 3, 22),
}


def play(scr):
    curses.curs_set(0)
    scr.nodelay(True)
    scr.keypad(True)
    curses.start_color()
    curses.use_default_colors()
    for i, c in enumerate([curses.COLOR_YELLOW, curses.COLOR_GREEN, curses.COLOR_RED,
                           curses.COLOR_MAGENTA, curses.COLOR_CYAN], 1):
        curses.init_pair(i, c, -1)

    h, w = scr.getmaxyx()
    if h < 12 or w < 40:
        return None
    x = w // 2
    falling = []
    score, lives, combo = 0, 3, 0
    start = time.time()
    last_spawn = 0.0
    flash = ("", 0.0)
    pops = []  # (y, x, text, until)

    while True:
        now = time.time()
        left = ROUND - (now - start)
        if left <= 0 or lives <= 0:
            break
        key = scr.getch()
        while key != -1:
            if key in (curses.KEY_LEFT, ord("a"), ord("A")):
                x = max(0, x - 3)
            elif key in (curses.KEY_RIGHT, ord("d"), ord("D")):
                x = min(w - len(BASKET) - 1, x + 3)
            elif key in (ord("q"), 27):
                return score
            key = scr.getch()

        speed = 1 + (ROUND - left) / 20  # gets faster
        if now - last_spawn > 0.35 / speed:
            last_spawn = now
            ch = random.choices(list(ITEMS), weights=[v[2] for v in ITEMS.values()])[0]
            falling.append([1.0, random.randint(1, w - 2), ch])

        basket_y = h - 2
        keep = []
        for item in falling:
            item[0] += 0.35 * speed
            y, ix, ch = int(item[0]), item[1], item[2]
            if y == basket_y and x <= ix < x + len(BASKET):
                pts = ITEMS[ch][0]
                if pts > 0:
                    combo += 1
                    bonus = combo // 5
                    score += pts + bonus
                    pops.append((basket_y - 1, ix, f"+{pts + bonus}", now + 0.5))
                    if combo and combo % 10 == 0:
                        flash = (f"  COMBO x{combo}!  ", now + 1)
                else:
                    combo = 0
                    lives -= 1
                    score = max(0, score + pts)
                    flash = ("  OUCH! -1 life  ", now + 0.8)
                continue
            if y < h - 1:
                keep.append(item)
            elif ITEMS[ch][0] > 0:
                combo = 0
        falling = keep

        scr.erase()
        hud = f" ★ STAR CATCHER   score {score}   lives {'♥' * lives}   time {int(left):>2}s   combo {combo} "
        scr.addstr(0, 0, hud[: w - 1].ljust(w - 1), curses.color_pair(4) | curses.A_REVERSE | curses.A_BOLD)
        for fy, fx, ch in falling:
            if 0 < int(fy) < h - 1:
                scr.addstr(int(fy), fx, ch, curses.color_pair(ITEMS[ch][1]) | curses.A_BOLD)
        pops = [p for p in pops if p[3] > now]
        for py, px, text, _ in pops:
            scr.addstr(py, min(px, w - len(text) - 1), text, curses.color_pair(2) | curses.A_BOLD)
        scr.addstr(basket_y, x, BASKET, curses.color_pair(5) | curses.A_BOLD)
        if flash[1] > now:
            scr.addstr(h // 2, max(0, (w - len(flash[0])) // 2), flash[0],
                       curses.color_pair(1) | curses.A_REVERSE | curses.A_BOLD)
        scr.addstr(h - 1, 1, "←/→ or A/D move   * star +1   $ gold +5   @ rock -1 life   q quit"[: w - 2],
                   curses.A_DIM)
        scr.refresh()
        time.sleep(1 / 30)
    return score


def main():
    print("\n  ★ STAR CATCHER ★   60 seconds. Catch * and $, dodge @.  Starting in 2...")
    time.sleep(2)
    score = curses.wrapper(play)
    if score is None:
        print("  Make the terminal window a bit bigger (40x12) and try again!")
        return
    print(f"\n  🎮 GAME OVER!  Final score: {score}")
    for m in core.on_arcade(score):
        print(f"  ✨ {m}")
    print()


if __name__ == "__main__":
    main()
