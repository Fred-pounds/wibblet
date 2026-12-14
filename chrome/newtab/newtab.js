// Go to Ricky's start page if it's running; otherwise show a friendly note.
fetch("http://127.0.0.1:7777/api/state", { cache: "no-store" })
  .then((r) => { if (!r.ok) throw new Error(); location.replace("http://127.0.0.1:7777/"); })
  .catch(() => { document.getElementById("off").style.display = "flex"; });
