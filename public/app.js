/* The Golden Ticket — Cast Dossier (spoiler-free renderer) */
(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  const state = {
    data: null,
    view: "pairs",
    filter: "all",
    query: "",
  };

  const FILTER_TAGS = {
    all: null,
    high: "high",
    performer: "performer",
    wealth: "wealth",
    regular: "regular",
    tea: "tea",
  };

  const escapeHtml = (str) =>
    String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const tickets = (score) => {
    let html = '<span class="tickets" aria-hidden="true">';
    for (let i = 1; i <= 5; i++) html += `<i class="${i <= score ? "on" : ""}"></i>`;
    return html + "</span>";
  };

  const scoreBadge = (p) =>
    `<span class="score score-${p.suspicionScore}">${tickets(p.suspicionScore)} ${p.suspicionScore}/5 · ${escapeHtml(p.suspicionLabel)}</span>`;

  const personMatches = (p) => {
    const tag = FILTER_TAGS[state.filter];
    if (tag && !p.tags.includes(tag)) return false;
    const q = state.query.trim().toLowerCase();
    if (!q) return true;
    const hay = [
      p.name,
      p.rawName,
      ...(p.alsoKnownAs || []),
      p.hometown,
      p.officialShowJob,
      p.realProfession,
      ...(p.realProfessionFacts || []),
      p.wealthSignals,
      p.entertainmentAndActing,
      p.franchiseOrNetflixConnections,
      p.verdictCategory,
      p.suspicionTagline,
      p.partnerName,
      p.pairLabel,
      ...(p.teaAndWordOnTheStreet || []).map((t) => `${t.source} ${t.summary}`),
    ]
      .join(" ")
      .toLowerCase();
    return hay.includes(q);
  };

  const linkPills = (links) => {
    const items = [];
    const core = [
      ["linkedin", "LinkedIn"],
      ["instagram", "Instagram"],
      ["imdb", "IMDb"],
      ["tiktok", "TikTok"],
      ["x", "X"],
    ];
    for (const [key, label] of core) {
      if (links[key]) {
        items.push(
          `<a class="link-pill" href="${escapeHtml(links[key])}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>`
        );
      }
    }
    const shortLabel = (label) => {
      const s = (label || "Link").trim();
      return s.length > 46 ? `${s.slice(0, 43).trim()}…` : s;
    };
    for (const o of links.other || []) {
      if (o && o.url) {
        items.push(
          `<a class="link-pill" href="${escapeHtml(o.url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(o.label || "Link")}">${escapeHtml(shortLabel(o.label))}</a>`
        );
      }
    }
    return items.length ? `<div class="links">${items.join("")}</div>` : "";
  };

  const teaBlock = (tea) => {
    if (!tea || !tea.length) {
      return `<div class="block"><h4>Tea &amp; word on the street</h4><p>No firsthand dirt found.</p></div>`;
    }
    const items = tea
      .map((t) => {
        const src = t.url
          ? `<a class="tea-source" href="${escapeHtml(t.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(t.source)}</a>`
          : `<span class="tea-source">${escapeHtml(t.source)}</span>`;
        return `<li class="tea-item">${src}<p>${escapeHtml(t.summary)}</p></li>`;
      })
      .join("");
    return `<div class="block"><h4>Tea &amp; word on the street</h4><ul class="tea-list">${items}</ul></div>`;
  };

  const sourcesBlock = (sources) => {
    if (!sources || !sources.length) return "";
    const lis = sources
      .map((s) => {
        const title = escapeHtml(s.title);
        if (s.url) {
          return `<li><a href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">${title}</a></li>`;
        }
        return `<li>${title}</li>`;
      })
      .join("");
    return `<details class="sources"><summary>Sources (${sources.length})</summary><ol>${lis}</ol></details>`;
  };

  const personCard = (p, { dimmed = false } = {}) => {
    const aka = (p.alsoKnownAs || []).length
      ? `<p class="aka">Also known as ${escapeHtml(p.alsoKnownAs.join(" · "))}</p>`
      : "";
    const facts = (p.realProfessionFacts || []).length
      ? `<ul class="facts">${p.realProfessionFacts.map((f) => `<li>${escapeHtml(f)}</li>`).join("")}</ul>`
      : "";
    return `
      <section class="person${dimmed ? " dimmed" : ""}" id="${escapeHtml(p.slug)}" data-id="${p.id}">
        <h3 class="person-name">${escapeHtml(p.name)}</h3>
        ${aka}
        <p class="meta">${escapeHtml(String(p.age))} · ${escapeHtml(p.hometown)}</p>
        <div class="badges">
          ${scoreBadge(p)}
          <span class="verdict-badge">${escapeHtml(p.verdictCategory)}</span>
        </div>
        <p class="tagline">${escapeHtml(p.suspicionTagline)}</p>
        <div class="jobs">
          <div class="job-box"><h4>Show job</h4><p>${escapeHtml(p.officialShowJob)}</p></div>
          <div class="job-box"><h4>Real job / background</h4><p>${escapeHtml(p.realProfession)}</p>${facts}</div>
        </div>
        <div class="block"><h4>Wealth &amp; lifestyle signals</h4><p>${escapeHtml(p.wealthSignals)}</p></div>
        <div class="block"><h4>Acting / performing / media history</h4><p>${escapeHtml(p.entertainmentAndActing)}</p></div>
        <div class="block"><h4>Netflix / Wonka / studio ties</h4><p>${escapeHtml(p.franchiseOrNetflixConnections)}</p></div>
        ${teaBlock(p.teaAndWordOnTheStreet)}
        ${linkPills(p.links)}
        ${sourcesBlock(p.sources)}
      </section>`;
  };

  const pairPhoto = (pair, { ranked = false } = {}) => {
    const names = (pair.memberNames || []).join(" and ");
    const cls = ranked ? "ranked-photo" : "pair-photo";
    const loading = pair.pairNumber <= 2 && !ranked ? "eager" : "lazy";
    return `
      <figure class="${cls}">
        <img src="${escapeHtml(pair.photoFile)}" alt="Official Netflix show photo of ${escapeHtml(names)}" width="900" height="1177" loading="${loading}" decoding="async">
        <figcaption>${escapeHtml(pair.photoCaption)}</figcaption>
      </figure>`;
  };

  const renderPairs = (people, pairs) => {
    const visibleIds = new Set(people.filter(personMatches).map((p) => p.id));
    const blocks = [];
    for (const pair of pairs) {
      const members = pair.memberIds.map((id) => people.find((p) => p.id === id));
      if (!members.some((m) => visibleIds.has(m.id))) continue;
      const cards = members
        .map((m) => personCard(m, { dimmed: !visibleIds.has(m.id) }))
        .join("");
      blocks.push(`
        <article class="pair-card" id="pair-${pair.pairNumber}">
          <header class="pair-head">
            <h2 class="pair-kicker">Pair ${pair.pairNumber} · <span>${escapeHtml(pair.pairLabel)}</span></h2>
            <div class="pair-badge">Pair suspicion · ${pair.maxSuspicion}/5</div>
          </header>
          ${pairPhoto(pair)}
          <div class="pair-grid">${cards}</div>
        </article>`);
    }
    return blocks.length
      ? blocks.join("")
      : `<p class="empty">No contestants match that search or filter.</p>`;
  };

  const renderRanked = (people, pairs) => {
    const pairByNum = Object.fromEntries(pairs.map((p) => [p.pairNumber, p]));
    const list = people
      .filter(personMatches)
      .slice()
      .sort((a, b) => b.suspicionScore - a.suspicionScore || a.id - b.id);
    if (!list.length) return `<p class="empty">No contestants match that search or filter.</p>`;
    return `<div class="ranked-list">${list
      .map((p) => {
        const pair = pairByNum[p.pairNumber];
        return `
          <article class="ranked-card" id="ranked-${escapeHtml(p.slug)}">
            ${pairPhoto(pair, { ranked: true })}
            <div>
              <p class="pair-tag" style="padding: 16px 18px 0">Pair ${p.pairNumber} · ${escapeHtml(p.pairLabel)} · with ${escapeHtml(p.partnerName)}</p>
              ${personCard(p)}
            </div>
          </article>`;
      })
      .join("")}</div>`;
  };

  const render = () => {
    const { contestants, pairs, meta } = state.data;
    const root = $("#dossier");
    root.innerHTML = state.view === "ranked" ? renderRanked(contestants, pairs) : renderPairs(contestants, pairs);

    $("#stat-high").textContent = meta.counts.highSuspicion;
    $("#stat-media").textContent = meta.counts.performersMedia;

    // Refresh filter counts on the pills
    const counts = {
      all: contestants.length,
      high: contestants.filter((p) => p.tags.includes("high")).length,
      performer: contestants.filter((p) => p.tags.includes("performer")).length,
      wealth: contestants.filter((p) => p.tags.includes("wealth")).length,
      regular: contestants.filter((p) => p.tags.includes("regular")).length,
      tea: contestants.filter((p) => p.tags.includes("tea")).length,
    };
    const labels = {
      all: `All (${counts.all})`,
      high: `High Suspicion (4–5)`,
      performer: `Actors / Performers / Media`,
      wealth: `Wealth / High-Income`,
      regular: `Regular Folks`,
      tea: `Has Tea / Buzz`,
    };
    $$("#filters .pill").forEach((btn) => {
      const key = btn.dataset.filter;
      const n = counts[key];
      if (key === "all") btn.textContent = labels.all;
      else if (n != null) btn.textContent = `${labels[key]} (${n})`;
    });
  };

  const syncUrl = () => {
    const url = new URL(location.href);
    url.searchParams.set("view", state.view);
    url.searchParams.set("filter", state.filter);
    if (state.query) url.searchParams.set("q", state.query);
    else url.searchParams.delete("q");
    history.replaceState(null, "", url);
  };

  const readUrl = () => {
    const url = new URL(location.href);
    const view = url.searchParams.get("view");
    const filter = url.searchParams.get("filter");
    const q = url.searchParams.get("q");
    if (view === "ranked" || view === "pairs") state.view = view;
    if (filter && FILTER_TAGS.hasOwnProperty(filter)) state.filter = filter;
    if (q) state.query = q;
  };

  const bind = () => {
    const pairsBtn = $("#btn-pairs");
    const rankedBtn = $("#btn-ranked");
    const setView = (view) => {
      state.view = view;
      pairsBtn.classList.toggle("is-on", view === "pairs");
      rankedBtn.classList.toggle("is-on", view === "ranked");
      pairsBtn.setAttribute("aria-pressed", String(view === "pairs"));
      rankedBtn.setAttribute("aria-pressed", String(view === "ranked"));
      render();
      syncUrl();
    };
    pairsBtn.addEventListener("click", () => setView("pairs"));
    rankedBtn.addEventListener("click", () => setView("ranked"));
    // honor initial
    pairsBtn.classList.toggle("is-on", state.view === "pairs");
    rankedBtn.classList.toggle("is-on", state.view === "ranked");
    pairsBtn.setAttribute("aria-pressed", String(state.view === "pairs"));
    rankedBtn.setAttribute("aria-pressed", String(state.view === "ranked"));

    $$("#filters .pill").forEach((btn) => {
      btn.classList.toggle("is-on", btn.dataset.filter === state.filter);
      btn.addEventListener("click", () => {
        state.filter = btn.dataset.filter;
        $$("#filters .pill").forEach((b) => b.classList.toggle("is-on", b === btn));
        render();
        syncUrl();
      });
    });

    const search = $("#search");
    search.value = state.query;
    let t = null;
    search.addEventListener("input", () => {
      state.query = search.value;
      clearTimeout(t);
      t = setTimeout(() => {
        render();
        syncUrl();
      }, 120);
    });
  };

  const boot = async () => {
    try {
      const res = await fetch("./data/cast.json", { cache: "no-cache" });
      if (!res.ok) throw new Error(`Failed to load dossier (${res.status})`);
      state.data = await res.json();
      readUrl();
      bind();
      render();
    } catch (err) {
      $("#dossier").innerHTML = `<p class="empty">Couldn’t load the dossier. ${escapeHtml(err.message)}</p>`;
    }
  };

  boot();
})();
