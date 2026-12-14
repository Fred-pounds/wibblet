// Ricky, drawn on a canvas. drawRicky(ctx, x, y, scale, {squash, mood, rot, hat})  (x, y = bottom centre)
function drawRicky(cx, x, y, s = 1, o = {}) {
  const INK = "#2b2340", sq = o.squash || 0;
  cx.save(); cx.translate(x, y); cx.rotate(o.rot || 0); cx.scale(s * (1 + sq * 0.6), s * (1 - sq));
  cx.lineWidth = 4; cx.strokeStyle = INK; cx.lineJoin = "round"; cx.lineCap = "round";
  cx.beginPath(); cx.moveTo(-36, -30); cx.bezierCurveTo(-36, -84, 36, -84, 36, -30); cx.bezierCurveTo(36, -2, -36, -2, -36, -30); cx.closePath();
  const g = cx.createLinearGradient(0, -70, 0, 0); g.addColorStop(0, "#8fdcff"); g.addColorStop(1, "#3aa3d6"); cx.fillStyle = g; cx.fill(); cx.stroke();
  cx.beginPath(); cx.moveTo(0, -66); cx.quadraticCurveTo(-4, -86, -14, -92); cx.stroke();
  cx.beginPath(); cx.arc(-15, -94, 6, 0, 7); cx.fillStyle = "#ffd23f"; cx.fill(); cx.stroke();
  cx.beginPath(); cx.ellipse(-14, -56, 7, 4, -0.5, 0, 7); cx.fillStyle = "rgba(255,255,255,.7)"; cx.fill();
  const wow = o.mood === "wow", happy = o.mood === "happy";
  for (const sgn of [-1, 1]) {
    if (happy) { cx.beginPath(); cx.arc(sgn * 11 + 4, -38, 6, Math.PI + 0.3, -0.3); cx.lineWidth = 3; cx.stroke(); continue; }
    cx.beginPath(); cx.ellipse(sgn * 11 + 4, -40, wow ? 8 : 6.5, wow ? 9.5 : 8, 0, 0, 7); cx.fillStyle = "#fff"; cx.fill(); cx.lineWidth = 2.5; cx.stroke();
    cx.beginPath(); cx.arc(sgn * 11 + 7, -39, 3.6, 0, 7); cx.fillStyle = INK; cx.fill();
  }
  for (const sgn of [-1, 1]) { cx.beginPath(); cx.ellipse(sgn * 24 + 4, -28, 5, 3, 0, 0, 7); cx.fillStyle = "rgba(255,110,160,.5)"; cx.fill(); }
  cx.lineWidth = 3;
  if (wow) { cx.beginPath(); cx.arc(6, -22, 4.5, 0, 7); cx.fillStyle = INK; cx.fill(); }
  else { cx.beginPath(); cx.arc(6, -26, 6, 0.2, Math.PI - 0.2); cx.stroke(); }
  if (o.hat === "beanie") {
    cx.beginPath(); cx.moveTo(-30, -64); cx.bezierCurveTo(-26, -96, 26, -96, 30, -64); cx.closePath(); cx.fillStyle = "#ff5fa2"; cx.fill(); cx.lineWidth = 3.5; cx.stroke();
    cx.fillStyle = "#fff"; cx.fillRect(-32, -68, 64, 10); cx.strokeRect(-32, -68, 64, 10);
    cx.beginPath(); cx.arc(0, -92, 7, 0, 7); cx.fillStyle = "#fff"; cx.fill(); cx.stroke();
  }
  cx.restore();
}
function emoji(cx, ch, x, y, size, rot = 0, flip = false) {
  cx.save(); cx.translate(x, y); cx.rotate(rot); if (flip) cx.scale(-1, 1);
  cx.font = `${size}px "Noto Color Emoji", sans-serif`; cx.textAlign = "center"; cx.textBaseline = "middle";
  cx.fillText(ch, 0, 0); cx.restore();
}
