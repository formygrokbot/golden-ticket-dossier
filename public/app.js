(() => {
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const LINK_LABELS = { linkedin: "LinkedIn", instagram: "Instagram", imdb: "IMDb", tiktok: "TikTok", x: "X" };

  const linksRow = (links) => {
    const pills = [];
    for (const [key, label] of Object.entries(LINK_LABELS)) {
      if (links[key]) {
        pills.push(
          `<a class="link" href="${esc(links[key])}" target="_blank" rel="noopener noreferrer">${label}</a>`
        );
      }
    }
    return pills.length ? `<div class="links">${pills.join("")}</div>` : "";
  };

  const card = (p) => {
    const loc = [p.age, p.hometown].filter(Boolean).join(" · ");
    const aka = (p.alsoKnownAs || []).length
      ? `<p class="aka">${esc(p.alsoKnownAs[0])}</p>`
      : "";
    const tea = p.tea
      ? `<p class="tea"><strong>Tea</strong>${esc(p.tea)}</p>`
      : "";
    return `<section class="card" id="${esc(p.slug)}">
      <div class="tag">${esc(p.categoryLabel)}</div>
      <h3 class="name">${esc(p.name)}</h3>
      ${aka}
      <p class="meta">${esc(loc)}</p>
      <p class="showjob">On the show: ${esc(p.showJob)}</p>
      <p class="blurb">${esc(p.blurb)}</p>
      ${tea}
      ${linksRow(p.links)}
    </section>`;
  };

  const boot = async () => {
    const root = document.getElementById("guide");
    try {
      const res = await fetch("./data/cast.json", { cache: "no-cache" });
      if (!res.ok) throw new Error("Couldn’t load the guide.");
      const data = await res.json();
      const byId = Object.fromEntries(data.contestants.map((p) => [p.id, p]));
      root.innerHTML = data.pairs
        .map((pair, i) => {
          const names = (pair.memberNames || []).join(" and ");
          const members = pair.memberIds.map((id) => byId[id]);
          const loading = i < 2 ? "eager" : "lazy";
          return `<article class="pair" id="pair-${pair.pairNumber}">
            <header class="pair-head">
              <h2 class="pair-kicker">Pair ${pair.pairNumber} · <span>${esc(pair.pairLabel)}</span></h2>
            </header>
            <figure class="pair-photo">
              <img src="${esc(pair.photoFile)}" alt="Official Netflix photo of ${esc(names)}" width="900" height="1177" loading="${loading}" decoding="async">
              <figcaption>${esc(pair.photoCaption)}</figcaption>
            </figure>
            <div class="grid">${members.map(card).join("")}</div>
          </article>`;
        })
        .join("");
    } catch (err) {
      root.innerHTML = `<p class="empty">${esc(err.message)}</p>`;
    }
  };
  boot();
})();
