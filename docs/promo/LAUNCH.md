# Launching Wibblet 🫧

The videos are in `docs/promo/out/`:

- **`wibblet-vertical.mp4`** (1080×1920): for TikTok, Instagram Reels and YouTube Shorts.
- **`wibblet-landscape.mp4`** (1920×1080): for X, LinkedIn, YouTube, Reddit and the README.

Both are 32 seconds. The music is original, made by `make_promo.py`, so no platform will mute it or flag it for copyright. To change any text, edit the script and run it again with `python3 docs/promo/make_promo.py`.

## The one-line pitch

> **Wibblet is your personal desktop pet that gets things done for you.**

Use it everywhere. The cute part ("your own pet, with the name you give it") gets the click. The useful part ("it finds your files, tidies up, reminds you, plans your week") gets the install.

## What to say about it (all true today)

Lead with the first four points. Use the rest when people ask "but what does it actually do?"

1. **It's yours.** Pick a blob, cat, bunny, frog or sprout and name it anything. It knows your day, your to-dos and your deadlines.
2. **It gets things done.** "Find my database assignment and open it." "Put the PDFs in Downloads into School." "Run the tests in my project."
3. **It's safe.** It asks before changing anything, it never deletes (only moves things to Trash), and `fun undo` puts back whatever it changed. It only touches your home folder, never your passwords or keys.
4. **It remembers for you.** Say "Hey Mochi, remind me to submit at 5" and it reminds you, on your phone too if you're away from the laptop.
5. **It helps you study.** Give it an exam date and topics, and it spreads revision sessions over the days before, then nudges you each day.
6. **It looks back with you.** Every Sunday it writes up your week: what you finished, what slipped, and one idea for next week.
7. **It works with your AI agents.** Claude Code, Codex and Gemini CLI tell it when they finish or need you, and they can put their plans on your to-do list.
8. **It's private and free.** Everything stays on your computer. Bring your own AI key, or use a local model so nothing leaves. Voice works offline. Free and open source.
9. **It keeps you going.** Focus timers, break reminders, daily quests and XP, a diary, and little games for two-minute breaks.
10. **It respects your desktop.** You choose just the pet, the pet plus widgets, or the full makeover, and uninstalling puts everything back.

**Who it's for:** students (study plans, deadlines, reminders), developers (agents, tests, a pet that cheers your commits), and anyone whose Downloads folder is a mess.

## Where to post, in order

Put all of it in one week: early momentum from a few places beats a trickle.

| Day | Where | Why it can work | What to post |
|---|---|---|---|
| 1 (Tue/Wed, 8–10am US Eastern) | **r/unixporn** | This crowd loves cute, themed desktops | The screenshot `docs/desktop.jpg` plus the landscape video. Title: `[GNOME] My desktop has a pet now. Mochi finds my files, tidies my Downloads and reminds me about deadlines`. Read their title rules first. |
| 1 | **X / Twitter** | AI-dev audience | The landscape video, with Caption A below. Tag @AnthropicAI, @claudeai and @OpenAIDevs only if it fits naturally. |
| 1 | **TikTok + Reels + Shorts** | Huge reach for "cute + useful" | The vertical video with Caption B. Post all three the same day. |
| 2 | **Show HN** (Hacker News) | Developers who like local-first tools | Title: `Show HN: Wibblet – a desktop pet that gets things done (local-first, undoable)`. Link the GitHub repo, not the video, then post a first comment about why you built it. Be online for 3 hours to answer. |
| 2 | **r/ClaudeAI, r/LocalLLaMA, r/OpenAI** | The safe-agent angle | Lead with "a desktop agent that asks before it changes anything, and you can undo everything", and for r/LocalLLaMA, "runs on a local model". |
| 3 | **r/GetStudying, r/college, r/productivity** | Students and organisers | Lead with "it plans my exam week and reminds me on my phone". Read each sub's self-promotion rules first. |
| 3 | **r/linux, r/Ubuntu, r/gnome** | Linux desktop fans | Lead with "free and open source, everything local, uninstall puts your desktop back". |
| 4 | **Product Hunt** | A launch-day spike plus a badge for the README | Needs a 240×240 logo, 3–5 images (take stills with `--frame`) and the video. Launch at 12:01am Pacific. |
| 5 | **dev.to / Hashnode / Medium** | Long-tail search traffic | Write "How I made my AI coding agents talk to a desktop pet (MCP + hooks)". A tutorial brings stars for months. |
| any | **Your university** | Your first 50 users are around you | Class group chats, the CS society, a short demo at a hackathon. Students are the exact audience: study plans, reminders, quests. |

## Captions (copy and paste)

**Caption A (X / LinkedIn / Reddit):**
> I built a desktop pet that actually gets things done. 🫧
>
> You pick a creature and name it (mine's Mochi), and it lives on your screen. Then you just ask:
> "find my assignment and open it", "tidy my Downloads", "remind me to submit at 5", "plan my exam week".
>
> It asks before it changes anything, and you can undo everything. It works with Claude Code, Codex and Gemini too.
>
> Free, open source, private. Linux for now → github.com/Fred-pounds/wibblet

**Caption B (TikTok / Reels / Shorts):**
> POV: your desktop pet does your chores 🫧 Name yours 👇 (free, link in bio)
> #linux #ubuntu #desktopsetup #coding #programming #ai #claude #cozy #productivity #studytok

**Hacker News first comment:**
> Hi HN! I'm a student. I wanted an assistant I'd actually enjoy having around, so I made it a pet. Wibblet is a small GTK pet you name yourself. You can ask it to find a file, tidy a folder or run your tests. It plans one step at a time, asks before anything that changes something, never deletes, and logs every change so `fun undo` reverts it; those rules live in code, not in the prompt. It also does reminders (to your phone too), exam study plans and a weekly review. Claude Code, Codex and Gemini CLI report to it through hooks, and it's an MCP server, so they can put their plans on your list. Everything stays in ~/.wibblet. The AI is bring-your-own-key or a local model, and voice works offline with faster-whisper. Uninstalling puts your desktop back exactly as it was. Happy to answer anything, and I'd love to hear what you'd want it to do.

## Before you post: 30-minute checklist

- [ ] **Put the video at the top of the README.** Drag `wibblet-landscape.mp4` into a GitHub issue comment box and copy the link it makes; GitHub will play it inline. Then paste that link under the title.
- [ ] **Create the v1.0.0 release** with the .deb and the wheel, so "download and run" works.
- [ ] **Add repo topics** on GitHub (About → ⚙️): `desktop-pet`, `linux`, `gnome`, `mcp`, `claude-code`, `ai-agents`, `productivity`, `gtk`.
- [ ] **Set a social preview image** (Settings → Social preview). Use the end card: `python3 docs/promo/make_promo.py --frame 31 --landscape`.
- [ ] **Turn on Discussions** in the repo, so people have somewhere to post ideas and their pets.
- [ ] **Test the install on a clean machine** (a VM or a friend's laptop). One broken first run on launch day costs more than any post earns.

## Ideas to make it spread

1. **"Show us your wibblet."** Add a `fun share` command that renders a cute card of your pet, its name and level, ready to post. Every user then becomes an ad, and a shared hashtag (#mywibblet) gives you a feed of them.
2. **Community creatures.** Let people add a creature with one small Python file (like plugins). Run a monthly "creature contest" and ship the winner. Contributors become promoters.
3. **Be easy to install.** Get onto Flathub, AUR and a PPA. Each one is its own small launch, and Flathub alone puts you in front of every Linux app store.
4. **One "watch it do this" clip a week.** Post a short screen recording of a real job: "Mochi, tidy my Downloads", the ask-first card, done, then undo. Real recordings build trust more than any ad, and the undo is the part people don't expect.
5. **Friends mode is a growth loop.** A pet can visit a friend's desktop. Make that a highlight: "my wibblet visited my roommate's laptop" is a story people tell.
6. **Streamer and study mode.** Make an OBS overlay where the pet reacts to chat and focus timers. Study-with-me streamers and coding streamers show it to thousands of people a night.
7. **Mac and Windows waitlist.** Most people asking "can I get this?" won't be on Linux. Collect emails or GitHub reactions on an issue. It shows demand and gives you a launch list for later.
8. **A post per milestone.** At 100 stars, 1,000 stars, the first community creature and the first plugin, post a short clip with a thank-you. Milestones give you a reason to post again without repeating yourself.

## Measure it

- Note the stars, clones and the top referrers each day (GitHub → Insights → Traffic). Do more of whatever brings people in.
- Reply to every comment in the first 48 hours; the algorithms reward it, and so do people.
- Pin an issue called "What should your wibblet do next?" and point people there for ideas.
