// Wibblet game kit: top bar, sounds, confetti, toasts, XP, best scores, game-over panel.
const Fun = (() => {
  const $ = (s) => document.querySelector(s);
  let muted = localStorage.getItem("fun-muted") === "1";
  let audio;

  function bar(title, extra = "") {
    const el = document.createElement("div");
    el.className = "topbar";
    el.innerHTML = `<a class="btn small white" href="index.html" title="All activities">🏠 Fun Zone</a>
      <span class="chip title">${title}</span>${extra}<span class="spacer"></span>
      <button class="btn small white" id="mute">${muted ? "🔇" : "🔊"}</button>`;
    document.body.prepend(el);
    $("#mute").onclick = () => {
      muted = !muted; localStorage.setItem("fun-muted", muted ? "1" : "0");
      $("#mute").textContent = muted ? "🔇" : "🔊";
    };
  }

  // tiny synth so we need no sound files
  function tone(freq, dur = 0.12, type = "sine", vol = 0.18, slide = 0) {
    if (muted) return;
    audio = audio || new (window.AudioContext || window.webkitAudioContext)();
    const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime;
    o.type = type; o.frequency.setValueAtTime(freq, t);
    if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(40, freq + slide), t + dur);
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    o.connect(g).connect(audio.destination); o.start(t); o.stop(t + dur);
  }
  const sfx = {
    pop: () => tone(500 + Math.random() * 500, 0.09, "sine", 0.2, 400),
    coin: () => { tone(988, 0.08, "square", 0.08); setTimeout(() => tone(1319, 0.14, "square", 0.08), 70); },
    jump: () => tone(300, 0.16, "triangle", 0.18, 500),
    boom: () => tone(160, 0.35, "sawtooth", 0.15, -120),
    click: () => tone(700, 0.04, "square", 0.06),
    flip: () => tone(420, 0.06, "triangle", 0.12, 150),
    win: () => [523, 659, 784, 1047].forEach((f, i) => setTimeout(() => tone(f, 0.18, "triangle", 0.16), i * 110)),
    lose: () => [392, 330, 262].forEach((f, i) => setTimeout(() => tone(f, 0.22, "triangle", 0.14), i * 140)),
    laser: () => tone(1200, 0.1, "sawtooth", 0.07, -900),
  };

  // particles
  let cv, cx, parts = [];
  function ensureFx() {
    if (cv) return;
    cv = document.createElement("canvas"); cv.className = "fx"; document.body.appendChild(cv);
    cx = cv.getContext("2d");
    const size = () => { cv.width = innerWidth * devicePixelRatio; cv.height = innerHeight * devicePixelRatio; cx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0); };
    size(); addEventListener("resize", size);
    (function loop() {
      cx.clearRect(0, 0, innerWidth, innerHeight);
      parts = parts.filter((p) => p.life > 0 && p.y < innerHeight + 40);
      for (const p of parts) {
        p.x += p.vx; p.y += p.vy; p.vy += p.g; p.life -= p.decay; p.rot += 0.15;
        cx.globalAlpha = Math.max(0, Math.min(1, p.life));
        cx.fillStyle = p.color;
        cx.save(); cx.translate(p.x, p.y); cx.rotate(p.rot);
        if (p.kind === "conf") cx.fillRect(-5, -3, 10, 6); else star(0, 0, p.r);
        cx.restore();
      }
      cx.globalAlpha = 1;
      requestAnimationFrame(loop);
    })();
  }
  function star(x, y, r) {
    cx.beginPath();
    for (let i = 0; i < 10; i++) { const rr = i % 2 ? r * 0.45 : r, a = i * Math.PI / 5 - Math.PI / 2; cx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); }
    cx.closePath(); cx.fill();
  }
  const COLORS = ["#ff5fa2", "#ffd23f", "#3ec5ff", "#5ee27a", "#a06bff", "#ff9a3c"];
  function burst(x, y, n = 18, color) {
    ensureFx();
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, s = 2 + Math.random() * 5;
      parts.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s - 2, g: 0.15, life: 1, decay: 0.025, r: 4 + Math.random() * 5, rot: 0, kind: "star", color: color || COLORS[i % 6] });
    }
  }
  function confetti() {
    ensureFx();
    for (let i = 0; i < 180; i++) parts.push({ x: Math.random() * innerWidth, y: -20 - Math.random() * 300, vx: (Math.random() - 0.5) * 3, vy: 2 + Math.random() * 3, g: 0.02, life: 2, decay: 0.006, r: 6, rot: Math.random() * 6, kind: "conf", color: COLORS[i % 6] });
  }

  let toastTimer;
  function toast(text, ms = 3000) {
    let el = $(".toast");
    if (!el) { el = document.createElement("div"); el.className = "toast"; document.body.appendChild(el); }
    el.textContent = text; el.classList.add("show");
    clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove("show"), ms);
  }

  async function award(game, score) {
    try {
      const r = await fetch(`/api/play/${game}/${Math.max(0, Math.floor(score))}`, { method: "POST" });
      const j = await r.json();
      return j.msgs || [];
    } catch (e) { return ["(Ricky is asleep: XP not saved. Run fun-pet)"]; }
  }

  function best(game, score) {
    const key = `fun-best-${game}`, old = +(localStorage.getItem(key) || 0);
    if (score > old) localStorage.setItem(key, score);
    return Math.max(score, old);
  }

  // Game-over / start panels
  function panel({ title, html = "", buttons = [] }) {
    let ov = $("#overlay");
    if (!ov) { ov = document.createElement("div"); ov.id = "overlay"; ov.className = "overlay"; document.body.appendChild(ov); }
    ov.innerHTML = `<div class="panel"><h1>${title}</h1>${html}<div class="row"></div></div>`;
    const row = ov.querySelector(".row");
    buttons.forEach((b) => {
      const btn = document.createElement(b.href ? "a" : "button");
      btn.className = "btn " + (b.cls || ""); btn.innerHTML = b.label;
      if (b.href) btn.href = b.href; else btn.onclick = () => { ov.hidden = true; b.onClick && b.onClick(); };
      row.appendChild(btn);
    });
    ov.hidden = false;
    const first = row.querySelector("button"); first && setTimeout(() => first.focus(), 50);
    return ov;
  }

  async function gameOver(game, score, { title = "Game over!", replay, winning = false, label = "Score" } = {}) {
    const top = best(game, score);
    (winning ? sfx.win : sfx.lose)();
    if (winning || score >= top) confetti();
    const ov = panel({
      title,
      html: `<p>${label}</p><div class="big">${score}</div><p>🏅 Best: <b>${top}</b></p><p class="msgs">Saving XP…</p>`,
      buttons: [{ label: "🔁 Play again", onClick: replay }, { label: "🏠 Fun Zone", href: "index.html", cls: "white" }],
    });
    const msgs = await award(game, score);
    const m = ov.querySelector(".msgs"); if (m) m.textContent = msgs.length ? "✨ " + msgs.join(" · ") : "";
  }

  return { bar, sfx, burst, confetti, toast, award, best, panel, gameOver, COLORS };
})();
