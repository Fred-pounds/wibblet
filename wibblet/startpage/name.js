// Your wibblet has the name you gave it: swap the default "Ricky" for it in everything on the page
// (including text added later). Only touches text, never the page's code.
(async () => {
  let name;
  try { name = (await (await fetch("/api/state")).json()).pet_name; } catch (e) { return; }
  if (!name || name === "Ricky") return;
  const re = /\bRicky\b/g;
  const fixText = (n) => { if (n.nodeValue && re.test(n.nodeValue)) n.nodeValue = n.nodeValue.replace(re, name); re.lastIndex = 0; };
  const fix = (root) => {
    if (root.nodeType === Node.TEXT_NODE) return fixText(root);
    if (root.nodeType !== Node.ELEMENT_NODE) return;
    for (const a of ["alt", "title", "aria-label", "placeholder"]) {
      const v = root.getAttribute && root.getAttribute(a);
      if (v && /\bRicky\b/.test(v)) root.setAttribute(a, v.replace(re, name));
    }
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    while (w.nextNode()) {
      const n = w.currentNode;
      if (n.nodeType === Node.TEXT_NODE) fixText(n);
      else if (n.tagName !== "SCRIPT" && n.tagName !== "STYLE") for (const a of ["alt", "title", "aria-label", "placeholder"]) {
        const v = n.getAttribute(a);
        if (v && /\bRicky\b/.test(v)) n.setAttribute(a, v.replace(re, name));
      }
    }
  };
  document.title = document.title.replace(re, name);
  fix(document.body);
  new MutationObserver((ms) => ms.forEach((m) => {
    if (m.type === "characterData") fixText(m.target);
    m.addedNodes.forEach(fix);
  })).observe(document.body, { childList: true, subtree: true, characterData: true });
})();
