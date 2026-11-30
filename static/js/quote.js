const $ = id => document.getElementById(id);
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
const csrfHeaders = () => ({"X-CSRFToken": csrfToken});
let current = null, page = 1, pages = 1;

async function generate() {
  $("spin").classList.remove("d-none"); $("btn-new").disabled = true; $("msg").textContent = "";
  try {
    const r = await fetch("/generate", {method: "POST", headers: {...csrfHeaders(), "Content-Type": "application/json"}, body: "{}"});
    const d = await r.json();
    if (!r.ok) { $("msg").textContent = d.error || "Something went wrong."; return; }
    if (d.fallback) $("msg").textContent = d.message;
    show(d.quote); page = 1; loadHistory();
  } catch { $("msg").textContent = "Network error. Check your connection."; }
  finally { $("spin").classList.add("d-none"); $("btn-new").disabled = false; }
}
function show(q) {
  const box = $("quote-box"); box.classList.add("fade");
  setTimeout(() => {
    current = q;
    $("quote-text").textContent = "“" + q.quote_text + "”";
    $("quote-author").textContent = "— " + q.author + (q.category ? " · " + q.category : "");
    heart(q.is_favorite); box.classList.remove("fade");
  }, 300);
}
const heart = on => $("btn-fav").innerHTML = `<i class="bi bi-heart${on ? "-fill" : ""}"></i>`;

async function toggleFav(id) {
  const r = await fetch("/favorite/" + id, {method: "POST", headers: csrfHeaders()}); const d = await r.json();
  if (r.ok) { if (current && current.id === id) { current.is_favorite = d.is_favorite; heart(d.is_favorite); } loadHistory(); }
}
async function loadHistory() {
  const p = new URLSearchParams({page, per_page: 8, q: $("search").value, order: $("order").value,
                                 favorites: $("favonly").checked ? 1 : 0});
  const r = await fetch("/history?" + p);
  if (!r.ok) {
    $("stats").textContent = "Could not load quote history. Please sign in again.";
    return;
  }
  const d = await r.json();
  pages = d.pages || 1;
  $("pageinfo").textContent = `Page ${d.page} / ${pages}`;
  $("stats").textContent = `${d.total} quote(s)`;
  const ul = $("history"); ul.innerHTML = "";
  d.items.forEach(q => {
    const li = document.createElement("li"); li.className = "hist-item d-flex justify-content-between gap-2";
    const txt = document.createElement("div");
    txt.textContent = `“${q.quote_text}” — ${q.author}`;
    const meta = document.createElement("small"); meta.className = "d-block text-white-50";
    meta.textContent = `${q.date} ${q.time} · ${q.source_api}`; txt.appendChild(meta);
    const act = document.createElement("div"); act.className = "text-nowrap";
    const f = document.createElement("button"); f.className = "btn btn-sm btn-link text-white";
    f.setAttribute("aria-label", "Toggle favorite");
    f.innerHTML = `<i class="bi bi-heart${q.is_favorite ? "-fill" : ""}"></i>`; f.onclick = () => toggleFav(q.id);
    const x = document.createElement("button"); x.className = "btn btn-sm btn-link text-danger";
    x.setAttribute("aria-label", "Delete quote"); x.innerHTML = '<i class="bi bi-trash"></i>';
    x.onclick = async () => { if (confirm("Delete this quote?")) { await fetch("/delete/" + q.id, {method: "DELETE", headers: csrfHeaders()}); loadHistory(); } };
    act.append(f, x); li.append(txt, act); ul.appendChild(li);
  });
}
$("btn-new").onclick = generate;
$("btn-fav").onclick = () => current && toggleFav(current.id);
$("btn-copy").onclick = async () => { if (current) { await navigator.clipboard.writeText(`"${current.quote_text}" — ${current.author}`); $("msg").textContent = "Copied!"; } };
$("btn-speak").onclick = () => {
  if (!current || !("speechSynthesis" in window)) return;
  if (speechSynthesis.speaking) { speechSynthesis.cancel(); return; }
  speechSynthesis.speak(new SpeechSynthesisUtterance(`${current.quote_text} by ${current.author}`));
};
$("btn-clear").onclick = async () => { if (confirm("Delete ALL history? This cannot be undone.")) { await fetch("/clear-history", {method: "DELETE", headers: csrfHeaders()}); loadHistory(); } };
$("prev").onclick = () => { if (page > 1) { page--; loadHistory(); } };
$("next").onclick = () => { if (page < pages) { page++; loadHistory(); } };
let t; $("search").oninput = () => { clearTimeout(t); t = setTimeout(() => { page = 1; loadHistory(); }, 300); };
$("order").onchange = $("favonly").onchange = () => { page = 1; loadHistory(); };
loadHistory();
