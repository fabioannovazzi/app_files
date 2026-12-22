(() => {
  const data = window.fiscalBenchmarkComparison;
  const sole = document.documentElement.dataset.benchmark === "sole";
  const english = sole && document.documentElement.lang === "en";
  const t = (italian, translated) => english ? translated : italian;
  const titleForCase = (item) => (english && window.fiscalBenchmarkEnglishTitles?.[item.id]) || item.title;
  const examples = window.fiscalBenchmarkExamples || {};
  const outcomes = window.fiscalBenchmarkOutcomes;
  const pointRegisters = window.fiscalBenchmarkPointRegisters;
  const verificationByCase = window.fiscalBenchmarkPointVerification || {};
  const byId = (id) => document.getElementById(id);
  const controls = {
    left: byId("left"), right: byId("right"), query: byId("query"), sort: byId("sort"),
    totals: byId("totals"), measure: byId("measure"), filters: byId("filters"), cases: byId("cases"),
    count: byId("visible-count"), detail: byId("detail"), workspace: byId("workspace")
  };
  const defaultLeft = sole ? "vera" : "vera-astra-62";
  const defaultRight = sole ? "codex" : "codex-astra-62";
  const supplementalDirectories = {
    "codex-terra-61": "terra-codex",
    "vera-opus-55-zeta-mcp": "zeta-mcp",
    "vera-astra-62-alfa": "alfa"
  };
  const configs = sole ? data.configs.filter(({id}) => id !== "specialista-iota") : data.configs;
  const withoutOutcomes = new Set(configs.filter(({outcome}) => outcome === false).map(({id}) => id));
  const withoutOpinions = new Set(configs.filter(({opinion}) => opinion === false).map(({id}) => id));
  const selectorConfigs = configs.map(c => english && c.id === "codex-astra-63" ? {...c, label: c.label.replace("Solo fonti primarie", "Primary sources only")} : c);
  if (!sole) {
    selectorConfigs.sort((a, b) => a.label.localeCompare(b.label, "it", {numeric: true, sensitivity: "base"}));
  }
  const configNames = new Map(selectorConfigs.map(({id, label}) => [id, label]));
  const dataCases = new Map(data.cases.map((item) => [item.id, item]));
  const mobile = matchMedia("(max-width: 760px)");
  const validFilters = ["all", "left", "tie", "right", "different"];
  const metrics = [
    ["content", t("Contenuti", "Content")],
    ["outcome", t("Concordanza", "Agreement")],
    ["coverage", t("Copertura delle fonti", "Source coverage")]
  ];
  const coverage = window.fiscalSourceCoverage?.[sole ? "Sole I" : "Eutekne I"] || {};

  function coverageScore(item, id) {
    const score = coverage[id]?.[item.id];
    return score && score[1] === item.scores[id]?.content[0] ? score : undefined;
  }

  function coverageGap(item) {
    const a = coverageScore(item, state.left);
    const b = coverageScore(item, state.right);
    return a?.[1] && b?.[1] ? a[0] / a[1] - b[0] / b[1] : null;
  }

  function node(tag, text, className) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (className) element.className = className;
    return element;
  }

  function sourceText(tag, text, className) {
    const element = node(tag, text, className);
    if (english) element.lang = "it";
    return element;
  }

  function button(text, action, className) {
    const element = node("button", text, className);
    element.type = "button";
    element.addEventListener("click", action);
    return element;
  }

  function isAstra62Pair({ left, right }) {
    return (left === defaultLeft && right === defaultRight) ||
      (left === defaultRight && right === defaultLeft);
  }

  function readState() {
    const params = new URLSearchParams(location.search);
    const candidate = params.get("a");
    const left = configNames.has(candidate) ? candidate : defaultLeft;
    const requested = params.get("b");
    const right = configNames.has(requested) && requested !== left
      ? requested : left === defaultRight ? defaultLeft : defaultRight;
    const filter = params.get("esito");
    const selected = params.get("caso");
    return {
      left, right,
      measure: params.get("indicatore") === "copertura" ? "coverage" : params.get("indicatore") === "concordanza" ? "outcome" : "content",
      query: params.get("cerca") || "",
      sort: params.get("ordine") === "codice" ? "code" : "gap",
      filter: validFilters.includes(filter) ? filter : "all",
      selected: dataCases.has(selected) ? selected : null
    };
  }

  let state = readState();
  let scrollBeforeDetail = 0;

  function updateUrl(push) {
    const url = comparisonUrl();
    try {
      history[push ? "pushState" : "replaceState"](null, "", url);
      if (sole) window.dispatchEvent(new Event("benchmark-url-change"));
    } catch {
      // Some local HTML previews restrict history changes.
    }
  }

  function comparisonUrl() {
    const url = new URL(location.href);
    url.search = "";
    url.searchParams.set("a", state.left);
    url.searchParams.set("b", state.right);
    if (state.measure === "coverage") url.searchParams.set("indicatore", "copertura");
    if (state.measure === "outcome") url.searchParams.set("indicatore", "concordanza");
    if (state.query) url.searchParams.set("cerca", state.query);
    if (state.sort === "code") url.searchParams.set("ordine", "codice");
    if (state.filter !== "all") url.searchParams.set("esito", state.filter);
    if (state.selected) url.searchParams.set("caso", state.selected);
    if (english) url.searchParams.set("lang", "en");
    return url;
  }

  function formatScore(score, withPercent = false) {
    if (!score || score[1] === 0) return "—";
    const [n, d, minimum] = score;
    if (d === null) return n ? `${n.toLocaleString("it-IT")} pertinenti · totale aperto` : "Totale aperto";
    const percentage = withPercent ? ` (${Math.round(n * 100 / d)}%)` : "";
    return `${minimum ? "≥ " : ""}${n.toLocaleString("it-IT")}/${d.toLocaleString("it-IT")}${percentage}`;
  }

  function normalized(value) {
    return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("it");
  }

  function resultType(gap) {
    if (gap > 0) return "left";
    if (gap < 0) return "right";
    return "tie";
  }

  const outcomeLabels = [t("Non concorda", "Disagrees"), t("Esito variabile", "Mixed results"), t("Concorda", "Agrees"), t("Concordanza non accertata", "Agreement not established")];

  function caseScore(item, id, metric) {
    if (metric === "coverage") return coverageScore(item, id);
    if (metric !== "outcome") return item.scores[id]?.[metric];
    const records = outcomes[item.id].results[id];
    if (!records?.length) return undefined;
    return [records.filter(({result}) => result === "pass").length, records.length, false];
  }

  function outcomeRate(item, id) {
    const [passes, judgments] = caseScore(item, id, "outcome");
    return passes / judgments;
  }

  function outcomeLevel(item, id) {
    const records = outcomes[item.id].results[id];
    if (records.length === 1 && records[0].result === "not_established") return 3;
    const rate = outcomeRate(item, id);
    return rate === 0 ? 0 : rate === 1 ? 2 : 1;
  }

  function showsDifferentPoints() {
    return !sole && state.measure === "content" && isAstra62Pair(state);
  }

  function scoredCases() {
    return data.cases.filter((item) => item.scores[state.left] && item.scores[state.right]).map((item) => {
      const gap = state.measure === "coverage" ? coverageGap(item) : state.measure === "outcome"
        ? outcomeRate(item, state.left) - outcomeRate(item, state.right)
        : item.scores[state.left].content[0] - item.scores[state.right].content[0];
      const different = gap === 0 && showsDifferentPoints() && item.astra62.veraOnly > 0;
      return { item, gap, different };
    });
  }

  function updateSelectors() {
    for (const side of ["left", "right"]) {
      const other = side === "left" ? state.right : state.left;
      const options = selectorConfigs.map(({ id, label }) => {
        const option = new Option(label, id, false, state[side] === id);
        option.disabled = id === other;
        return option;
      });
      controls[side].replaceChildren(...options);
    }
    controls.query.value = state.query;
    controls.sort.value = state.sort;
  }

  function renderTotals(cases) {
    const cards = ["left", "right"].map((side) => {
      const id = state[side];
      const card = node("div", undefined, `total ${side}-card`);
      card.append(node("strong", configNames.get(id)));
      for (const [key, title] of metrics) {
        if (key === "coverage" && !cases.every(item => coverageScore(item, id))) {
          card.append(node("span", title + " · —"));
          continue;
        }
        const total = cases.reduce(([n, d, minimum], item) => {
          const score = caseScore(item, id, key);
          if (!score) return [n, d, minimum];
          const [caseNumerator, caseDenominator, caseMinimum] = score;
          return [
            n + caseNumerator,
            d === null || caseDenominator === null ? null : d + caseDenominator,
            minimum || caseMinimum
          ];
        }, [0, 0, false]);
        const line = node("span", `${title} · ${formatScore(total, true)}`);
        if (state.measure === key) line.classList.add("active-total");
        card.append(line);
      }
      return card;
    });
    controls.totals.replaceChildren(...cards);
    const note = byId("astra63-method");
    if (note) note.hidden = ![state.left, state.right].some(id => id === "codex-astra-63" || (sole && id === "studio-5ee71f26fbba"));
  }

  function renderFilters(cases) {
    const counts = {all: cases.length, left: 0, tie: 0, right: 0, different: 0};
    for (const {gap, different} of cases) {
      if (gap !== null) counts[resultType(gap)]++;
      if (different) counts.different++;
    }
    const labels = {
      all: t("Tutti", "All"), left: t(`${configNames.get(state.left)} avanti`, `${configNames.get(state.left)} leads`), tie: t("Pari", "Tied"),
      right: t(`${configNames.get(state.right)} avanti`, `${configNames.get(state.right)} leads`), different: "Pari, punti diversi"
    };
    const filters = validFilters.filter((filter) => filter !== "different" || showsDifferentPoints());
    controls.filters.replaceChildren(...filters.map((filter) => {
      const element = button(`${labels[filter]} · ${counts[filter]}`, () => {
        state.filter = filter;
        updateUrl(false);
        renderList();
        updatePressedFilters();
      });
      element.dataset.filter = filter;
      return element;
    }));
    updatePressedFilters();
  }

  function updatePressedFilters() {
    for (const control of controls.filters.children) {
      control.setAttribute("aria-pressed", String(control.dataset.filter === state.filter));
    }
  }

  function renderList(cases = scoredCases()) {
    const query = normalized(state.query.trim());
    const visible = cases.filter(({item, gap, different}) => {
      const match = state.filter === "all" ||
        (state.filter === "different" ? different : gap !== null && resultType(gap) === state.filter);
      const searchable = `${item.id} ${item.title} ${titleForCase(item)} ${examples[item.id]?.summary || ""} ${outcomes[item.id].question}`;
      return match && normalized(searchable).includes(query);
    });
    if (state.sort === "gap") visible.sort((a,b) =>
      Number(a.gap === null) - Number(b.gap === null) || Math.abs(b.gap) - Math.abs(a.gap) || Number(b.different) - Number(a.different));

    controls.count.textContent = t(`${visible.length} di ${cases.length} quesiti`, `${visible.length} of ${cases.length} questions`);
    controls.cases.replaceChildren(...visible.map(({item, gap, different}) => {
      const row = button(undefined, () => openCase(item.id), "case-row");
      row.dataset.case = item.id;
      row.setAttribute("aria-pressed", String(state.selected === item.id));
      const badges = node("span", undefined, "case-scores");
      for (const side of ["left", "right"]) {
        const id = state[side];
        const agreement = state.measure === "outcome";
        const outcome = agreement ? outcomeLevel(item, id) : null;
        const score = agreement ? ["No", t("Varia", "Mixed"), t("Sì", "Yes"), t("Non acc.", "Unclear")][outcome] : formatScore(caseScore(item, id, state.measure));
        const badge = node("span", score, `score ${side}${agreement ? " outcome-score" : ""}`);
        const label = agreement ? outcomeLabels[outcome] : score;
        badge.setAttribute("aria-label", `${configNames.get(id)} · ${label}`);
        if (agreement) badge.title = label;
        badges.append(badge);
      }
      const details = different ? `${item.id} · punti diversi` : item.id;
      row.append(node("span", titleForCase(item), "case-title"), node("span", details, "case-meta"), badges);
      if (state.measure === "content") {
        row.append(node("span", gap === 0 ? t("Pari", "Tied") : `Δ ${gap > 0 ? "+" : "−"}${Math.abs(gap)}`, "delta"));
      }
      return row;
    }));
    if (!visible.length) controls.cases.append(node("p", t("Nessun quesito corrisponde ai filtri.", "No questions match these filters."), "muted"));
  }

  function metricsTable(item, available, showReview) {
    const table = node("table", undefined, "metrics");
    const head = table.createTHead().insertRow();
    for (const title of [t("Indicatore", "Metric"), configNames.get(state.left), configNames.get(state.right)]) {
      const th = node("th", title);
      th.scope = "col";
      head.append(th);
    }
    const body = table.createTBody();
    for (const [key, title] of metrics) {
      const row = body.insertRow();
      const label = node("th", title);
      label.scope = "row";
      row.append(label, ...[state.left,state.right].map((id) => {
        const score = formatScore(caseScore(item, id, key), true);
        const cell = node("td");
        if (key === "content" && available.includes(id)) {
          const control = button(score, () => showReview(id), "point-score");
          control.setAttribute("aria-label", t(`${score} · Vedi i singoli punti di ${configNames.get(id)}`, `${score} · See the requirements for ${configNames.get(id)}`));
          control.setAttribute("aria-controls", "point-review");
          cell.append(control);
        } else {
          cell.textContent = score;
        }
        return cell;
      }));
    }
    return table;
  }

  const reviewsByCase = new Map();
  const fullOpinionRequests = new Map();
  const supplementalReviews = new Map();

  function getSupplementalReview(id, caseId) {
    const key = `${id}/${caseId}`;
    if (!supplementalReviews.has(key)) {
      const directory = supplementalDirectories[id];
      const request = fetch(`${directory}/${encodeURIComponent(caseId)}.json?v=29`)
        .then((response) => {
          if (!response.ok) throw new Error("Dettaglio non disponibile");
          return response.json();
        })
        .then((review) => {
          if (review.id !== caseId) throw new Error("Dettaglio non valido");
          return review;
        })
        .catch((error) => {
          supplementalReviews.delete(key);
          throw error;
        });
      supplementalReviews.set(key, request);
    }
    return supplementalReviews.get(key);
  }

  function getPointReview(caseId) {
    if (!reviewsByCase.has(caseId)) {
      const directory = sole ? "sole-24-ore-punti" : "dettagli-estesi";
      const version = "astra63-20261216";
      const detail = fetch(`${directory}/${encodeURIComponent(caseId)}.json?v=${version}`)
        .then((response) => {
          if (!response.ok) throw new Error("Dettaglio non disponibile");
          return response.json();
        });
      const request = detail
        .then((review) => {
          const scores = dataCases.get(caseId).scores;
          const active = new Set(Object.keys(scores["vera-astra-63"].points));
          review.points = review.points.filter(point => active.has(point.id));
          if (new Set(review.points.map(point => point.id)).size !== active.size) throw new Error("Griglia incompleta");
          for (const point of review.points) {
            for (const [id, entry] of Object.entries(scores)) {
              const score = entry.points[point.id];
              if (![0, 1].includes(score)) throw new Error("Requisito non disponibile");
              const evidence = hasOpinion(id, caseId) ? point.results[id]?.evidence || [] : [];
              point.results[id] = {score, evidence, scoresOnly: true};
            }
          }
          return review;
        })
        .catch((error) => {
          reviewsByCase.delete(caseId);
          throw error;
        });
      reviewsByCase.set(caseId, request);
    }
    return reviewsByCase.get(caseId);
  }

  function loadPointReview(item, container, tools, afterRender) {
    const render = (review) => {
      if (!container.isConnected) return;
      container.replaceChildren(pointsBreakdown(review, tools));
      if (afterRender) afterRender();
    };
    const status = node("p", t("Caricamento dei singoli punti…", "Loading rubric details…"), "muted");
    status.setAttribute("role", "status");
    container.replaceChildren(status);
    const supplemental = [];
    Promise.all([getPointReview(item.id), ...supplemental.map((id) => getSupplementalReview(id, item.id))])
      .then(([review, ...extras]) => {
        if (!extras.length) return review;
        return {
          ...review,
          points: review.points.map((point) => ({
            ...point,
            results: {
              ...point.results,
              ...Object.fromEntries(supplemental.map((id, index) => [id, extras[index].points[point.id]]))
            }
          }))
        };
      })
      .then(render)
      .catch(() => {
        if (!container.isConnected) return;
        status.textContent = t("Il dettaglio dei punti non è disponibile al momento.", "Rubric details are currently unavailable.");
        container.append(button(t("Riprova", "Try again"), () => loadPointReview(item, container, tools, afterRender), "detail-back"));
      });
  }

  function pointsBreakdown(review, tools) {
    const name = (id) => sole && id === defaultLeft ? "Vera" : sole && id === defaultRight ? "Codex" : configNames.get(id);
    const [left, right] = tools;
    const verification = verificationByCase[review.id];
    const showAll = Boolean(right);
    const ideas = right ? [
      ...(showAll ? [["all", t("Tutti i punti", "All requirements"), () => true]] : []),
      ["both", t("Entrambi", "Both"), (p) => p.results[left].score && p.results[right].score],
      ["left", t(`Solo ${name(left)}`, `${name(left)} only`), (p) => p.results[left].score && !p.results[right].score],
      ["right", t(`Solo ${name(right)}`, `${name(right)} only`), (p) => !p.results[left].score && p.results[right].score],
      ["neither", t("Nessuno dei due", "Neither"), (p) => !p.results[left].score && !p.results[right].score]
    ] : [
      ["zero", t("Punti non assegnati", "Requirements not met"), (p) => !p.results[left].score],
      ["one", t("Punti assegnati", "Requirements met"), (p) => p.results[left].score],
      ["all", t("Tutti i punti", "All requirements"), () => true]
    ];
    const groups = ideas.map(([group, label, test]) => [group, label, review.points.filter(test)]);
    const section = node("div", undefined, "detail-notes");
    section.append(node("h3", right ? t("Chi ha soddisfatto i punti", "Which tool met each requirement?") : t(`Dettaglio · ${configNames.get(left)}`, `Rubric details · ${configNames.get(left)}`)));
    const grid = node("div", undefined, "breakdown");
    const status = node("span");
    status.setAttribute("role", "status");
    status.className = "muted";
    const list = node("div", undefined, "point-list");
    list.id = "point-list";

    function show(group, label, points) {
      status.textContent = `${label} · ${points.length} ${points.length === 1 ? t("punto", "requirement") : t("punti", "requirements")}`;
      list.replaceChildren(...points.map((point) => renderPoint(point, review, tools)));
      for (const control of grid.children) {
        control.setAttribute("aria-pressed", String(control.dataset.group === group));
      }
    }

    for (const [group, label, points] of groups) {
      const control = button(`${label} · ${points.length}`, () => show(group, label, points));
      control.dataset.group = group;
      control.setAttribute("aria-controls", list.id);
      control.disabled = points.length === 0;
      grid.append(control);
    }
    section.append(grid, status, list);
    const order = showAll ? ["all"] : right
      ? (right === defaultLeft ? ["left", "right", "neither", "both"] : ["right", "left", "neither", "both"])
      : ["zero", "one", "all"];
    const first = order.map((key) => groups.find(([group]) => group === key)).find((group) => group[2].length);
    show(...first);
    return section;
  }

  function renderPoint(point, review, tools) {
    const article = node("article", undefined, "review-point");
    const requirement = tools.length === 1 ? point.results[tools[0]].requirement || point.requirement : point.requirement;
    const caseReference = review.verification?.points[point.id];
    article.append(node("p", point.central ? point.id + t(" · Requisito centrale", " · Central requirement") : point.id, "muted"),
      node("h3", t("Cosa doveva spiegare la risposta", "What the answer needed to explain")), sourceText("p", requirement));
    const savedVerification = verificationByCase[review.id]?.[point.id];
    const verification = tools.length === 2 && tools.every((id) => savedVerification?.passages[id]) ? savedVerification : null;
    if (verification) {
      article.append(node("h4", "Riferimento Eutekne"), node("p", verification.reference),
        node("p", verification.locator, "muted"));
    } else if (caseReference) {
      article.append(node("h4", "Riferimento Eutekne"),
        node("p", `${review.verification.date}. Il criterio sopra riassume il riferimento. ${caseReference.locator}`, "muted"));
    }
    const cards = node("div", undefined, tools.length === 2 ? "excerpts" : "point-excerpt");
    for (const id of tools) {
      const side = id === state.left ? "left" : "right";
      const result = point.results[id];
      const card = node("div", undefined, `excerpt ${side}-card`);
      const product = sole && id === defaultLeft ? "Vera" : sole && id === defaultRight ? "Codex" : configNames.get(id);
      if (result.requirement && tools.length === 2) {
        card.append(node("h4", "Requisito usato per questo strumento"), node("p", result.requirement));
      }
      if (sole || result.scoresOnly) {
        card.append(node("h4", product), node("p", result.score ? t("1 punto · Requisito soddisfatto", "1 point · Requirement met") : t("0 punti · Requisito non soddisfatto", "0 points · Requirement not met"), "review-verdict"));
        if (result.evidence.length) appendRegisteredPassages(card, result);
        if (canOpenOpinion(id, review.id)) card.append(opinionButton(id, review.id));
        cards.append(card);
        continue;
      }
      card.append(node("h4", `Cosa ha scritto ${product}`));
      if (verification) {
        const passages = node("div", undefined, "verification-passages");
        for (const {text, locator} of verification.passages[id]) {
          passages.append(node("blockquote", text), node("p", locator, "muted"));
        }
        card.append(passages);
      } else if (caseReference && !supplementalDirectories[id]) {
        appendVerifiedPassages(card, caseReference.passages[id] || []);
      } else {
        appendRegisteredPassages(card, result);
      }
      if (canOpenOpinion(id, review.id)) card.append(opinionButton(id, review.id, review.opinions?.[id]));
      const verdict = result.score ? "Perché il valutatore ha dato un punto" : "Perché il valutatore ha dato zero";
      card.append(node("h4", verdict, "review-verdict"), node("p", result.reason));
      if (result.unresolved) card.append(node("p", "Punto da riesaminare.", "muted"));
      cards.append(card);
    }
    article.append(cards);
    if (verification) {
      article.append(node("h4", "Cosa verificare"), node("p", verification.check));
    }
    return article;
  }

  function appendVerifiedPassages(card, passages) {
    if (!passages.length) {
      card.append(node("p", "Non è stato individuato un brano mirato. La motivazione qui sotto riporta ciò che ha rilevato il valutatore.", "muted"));
      return;
    }
    const section = node("div", undefined, "verification-passages");
    const labels = {
      register: "Brano del registro verificato nel parere",
      related: "Passaggio da confrontare · selezione automatica",
      manual: "Passaggio individuato nel parere"
    };
    for (const {text, kind} of passages) {
      section.append(node("p", labels[kind], "muted"), node("blockquote", text));
    }
    card.append(section);
  }

  function appendRegisteredPassages(card, result) {
    if (result.context) {
      card.append(sourceText("blockquote", result.context));
    }
    result.evidence.forEach(({line, paragraph, text}, i) => {
      const disclosure = node("details", undefined, "review-passage");
      const label = i === 0 && !result.context ? t("Brano della risposta", "Answer excerpt") : t("Altro brano della risposta", "Another answer excerpt");
      disclosure.open = i === 0 && !result.context;
      const locator = line ? t(` · riga ${line}`, ` · line ${line}`) : paragraph ? t(` · paragrafo ${paragraph}`, ` · paragraph ${paragraph}`) : "";
      disclosure.append(node("summary", label + locator),
        sourceText("blockquote", text.replace(/\*\*/g, "").replace(/\[([^\[\]\n]+)\]\(https?:\/\/[^\s)]+\)/g, "$1")));
      card.append(disclosure);
    });
    if (result.summary) card.append(node("p", t("Sintesi nel registro", "Summary in the grading record"), "muted"), sourceText("p", result.summary));
    if (!result.context && !result.summary && !result.evidence.length) {
      card.append(node("p", t("Il registro non indica un brano della risposta per questo punto.", "The grading record gives no answer excerpt for this requirement."), "muted"));
    }
  }

  function hasOpinion(id, caseId) {
    // The public Vera text for case 024 predates the revision graded by Astra.
    return !withoutOpinions.has(id) && !(sole && id === "vera" && caseId === "S24-2026-024");
  }

  function canOpenOpinion(id, caseId) {
    return !id.startsWith("specialista-") && hasOpinion(id, caseId);
  }

  function opinionButton(id, caseId, opinion) {
    const name = sole && id === defaultLeft ? "Vera" : sole && id === defaultRight ? "Codex" : configNames.get(id);
    const control = button(t("Apri il parere completo", "Open full answer"), () => openOpinion(id, caseId, opinion), "detail-back");
    control.setAttribute("aria-label", t(`Apri il parere completo di ${name}`, `Open the full answer from ${name}`));
    return control;
  }

  function openOpinion(id, caseId, opinion) {
    const dialog = node("dialog", undefined, "full-opinion");
    dialog.setAttribute("aria-labelledby", "opinion-title");
    const heading = node("h2", t(`Parere completo · ${configNames.get(id)}`, `Full answer · ${configNames.get(id)}`));
    heading.id = "opinion-title";
    const toolbar = node("div", undefined, "opinion-toolbar");
    toolbar.append(heading, button(t("Chiudi", "Close"), () => dialog.close(), "detail-back"));
    const body = node("div", undefined, "opinion-body");
    body.translate = false;
    if (english) body.lang = "it";
    if (opinion) body.innerHTML = opinion;
    dialog.append(toolbar, body);
    dialog.addEventListener("close", () => dialog.remove(), {once: true});
    document.body.append(dialog);
    dialog.showModal();
    if (!opinion) loadOpinion(id, caseId, body);
  }

  async function fetchOpinion(id, caseId) {
    if (supplementalDirectories[id]) {
      return (await getSupplementalReview(id, caseId)).opinion;
    }
    if (!sole && (id === defaultLeft || id === defaultRight)) {
      const review = await getPointReview(caseId);
      if (!review.opinions[id]) throw new Error("Parere non disponibile");
      return {html: review.opinions[id]};
    }
    const file = `${encodeURIComponent(caseId)}.json`;
    const path = sole ? `sole-24-ore-pareri/${encodeURIComponent(id)}/${file}?v=29` :
      `pareri-integrali/${encodeURIComponent(id)}/${file}?v=29`;
    const response = await fetch(path);
    if (!response.ok) throw new Error("Parere non disponibile");
    const answer = await response.json();
    if (answer.case !== caseId || answer.tool !== id) {
      throw new Error("Parere non valido");
    }
    const content = sole ? answer.text : answer.html;
    if (typeof content !== "string" || !content.trim()) throw new Error("Parere non valido");
    return answer;
  }

  async function loadOpinion(id, caseId, body) {
    const status = node("p", t("Caricamento del parere…", "Loading the answer…"), "muted");
    status.setAttribute("role", "status");
    body.replaceChildren(status);
    try {
      const key = `${id}/${caseId}`;
      if (!fullOpinionRequests.has(key)) {
        const request = fetchOpinion(id, caseId).catch((error) => {
          fullOpinionRequests.delete(key);
          throw error;
        });
        fullOpinionRequests.set(key, request);
      }
      const answer = await fullOpinionRequests.get(key);
      if (!body.isConnected) return;
      if (answer.html) {
        body.innerHTML = answer.html;
        if (answer.redacted) {
          body.prepend(node("p", t("Riferimenti interni o identificativi omessi nella versione pubblica.", "Internal or identifying references are omitted from the public version."), "muted"));
        }
      } else if (sole) {
        body.replaceChildren(node("div", answer.text, "opinion-transcript"));
      } else {
        body.replaceChildren(
          node("p", "La trascrizione omette l’intestazione e i link del servizio.", "muted"),
          node("div", answer.text, "opinion-transcript")
        );
      }
    } catch {
      if (!body.isConnected) return;
      status.textContent = t("Il parere non è disponibile al momento.", "The answer is currently unavailable.");
      body.append(button(t("Riprova", "Try again"), () => loadOpinion(id, caseId, body), "detail-back"));
    }
  }

  function shareCase() {
    const section = node("div", undefined, "link-share");
    const status = node("span");
    status.setAttribute("role", "status");
    const field = node("input");
    field.type = "url";
    field.readOnly = true;
    field.hidden = true;
    field.setAttribute("aria-label", t("Link al quesito", "Link to this question"));
    const copy = button(t("Copia il link al quesito", "Copy question link"), async () => {
      const url = comparisonUrl().href;
      try {
        await navigator.clipboard.writeText(url);
        field.hidden = true;
        status.textContent = t("Link copiato.", "Link copied.");
      } catch {
        field.value = url;
        field.hidden = false;
        field.focus();
        field.select();
        status.textContent = t("Copia il link selezionato.", "Copy the selected link.");
      }
    });
    section.append(copy, status, field);
    return section;
  }

  const judgmentLabels = {
    pass: t("Concorda", "Agrees"),
    fail: t("Non concorda", "Disagrees"),
    different: t("Conclusione diversa", "Different conclusion"),
    not_established: t("Concordanza non accertata", "Agreement not established")
  };

  function renderOutcome(item) {
    const outcome = outcomes[item.id];
    const section = node("section", undefined, "outcome-detail");
    const context = node("div", undefined, "outcome-reference");
    const question = sourceText("p", outcome.question);
    const reference = sourceText("p", outcome.reference);
    context.append(node("h3", t("Domanda centrale", "Central question")), question,
      node("h3", sole ? t("Requisiti centrali", "Central requirements") : "Conclusione canonica"), reference);
    section.append(context);

    const columns = node("div", undefined, "excerpts");
    for (const id of [state.left, state.right]) {
      const records = outcome.results[id] || [];
      const result = records.length ? outcomeLabels[outcomeLevel(item, id)] : t("Valutazione non disponibile", "Grade unavailable");
      const column = node("div", undefined, "excerpt");
      column.append(node("h3", configNames.get(id)), node("p", result, "outcome-result"));
      if (records.length && canOpenOpinion(id, item.id)) column.append(opinionButton(id, item.id));
      for (const [index, record] of records.entries()) {
        if (index > 0 && record.result === records[0].result &&
            record.evidence === records[0].evidence && record.reason === records[0].reason) continue;
        const check = node("details", undefined, "outcome-check");
        check.open = index === 0 || result === outcomeLabels[1];
        check.append(node("summary", judgmentLabels[record.result]));
        if (record.evidence) {
          const passage = sourceText("blockquote", record.evidence);
          passage.translate = false;
          check.append(node("p", t("Passaggio della risposta", "Answer excerpt"), "muted"), passage);
        }
        if (record.reason) {
          const reason = sourceText("p", record.reason);
          check.append(node("p", t("Perché questo esito", "Reason for this result"), "muted"), reason);
        }
        column.append(check);
      }
      columns.append(column);
    }
    section.append(columns);
    return section;
  }

  function renderDetail() {
    const item = dataCases.get(state.selected);
    controls.workspace.classList.toggle("has-case", Boolean(item));
    if (!item) {
      const title = node("h2", t("Apri un quesito", "Open a question"));
      title.id = "detail-title";
      const description = state.measure === "outcome"
        ? t("Scegli un quesito per confrontare la conclusione dei due strumenti con quella canonica.", "Choose a question to compare each tool’s conclusion with the reference conclusion.")
        : t("Scegli un quesito dalla lista per vedere i risultati.", "Choose a question from the list to see its results.");
      controls.detail.replaceChildren(title, node("p", description));
      const tie = showsDifferentPoints() && scoredCases().find(row => row.different);
      if (tie) controls.detail.append(button("Vedi un pareggio con punti diversi",
        () => openCase(tie.item.id), "suggestion"));
      return;
    }
    const example = isAstra62Pair(state) ? examples[item.id] : undefined;
    const title = node("h2", titleForCase(item), "case-heading");
    title.id = "detail-title";
    controls.detail.replaceChildren(button(t("← Torna ai quesiti", "← Back to questions"), closeCase, "detail-back"),
      node("p", item.id, "muted"), title);
    if (state.measure === "outcome") {
      controls.detail.append(renderOutcome(item), shareCase());
      return;
    }
    if (example) controls.detail.append(node("p", example.summary));
    if (example?.scoreNote) controls.detail.append(node("p", example.scoreNote));
    const ungraded = [state.left, state.right].filter((id) => !item.scores[id]);
    if (ungraded.length) {
      const names = ungraded.map((id) => configNames.get(id));
      controls.detail.append(node("p", t(
        `Valutazione non disponibile per ${names.join(" e ")} su questo quesito.`,
        `No grade is available for ${names.join(" and ")} on this question.`
      ), "muted"));
    }
    const available = [state.left, state.right].filter((id) => sole || item.scores[id]?.points || pointRegisters[item.id]?.includes(id));
    const review = node("div");
    review.id = "point-review";
    review.tabIndex = -1;
    let panel = node("div");
    review.append(panel);
    const show = (tools, focus = false) => {
      const nextPanel = node("div");
      panel.replaceWith(nextPanel);
      panel = nextPanel;
      loadPointReview(item, panel, tools, focus ? () => {
        review.scrollIntoView({block: "nearest"});
        review.focus({preventScroll: true});
      } : undefined);
    };
    const table = metricsTable(item, available, (id) => show([id], true));
    controls.detail.append(table);
    if (available.length === 2) {
      controls.detail.append(button(t("Confronta punto per punto", "Compare requirement by requirement"), () => show(available, true), "detail-back"));
    } else if (!ungraded.length) {
      const missing = [state.left, state.right].filter((id) => !available.includes(id)).map((id) => configNames.get(id));
      controls.detail.append(node("p", `Dettaglio dei singoli punti non disponibile per ${missing.join(" e ")} su questo quesito.`, "muted"));
    }
    controls.detail.append(review);
    if (sole || isAstra62Pair(state)) show(available);
    controls.detail.append(shareCase());
  }

  function openCase(id) {
    if (!state.selected) scrollBeforeDetail = window.scrollY;
    state.selected = id;
    updateUrl(true);
    for (const row of controls.cases.children) row.setAttribute("aria-pressed", String(row.dataset.case === id));
    renderDetail();
    controls.detail.focus({preventScroll: true});
    if (mobile.matches) controls.detail.scrollIntoView();
  }

  function closeCase() {
    const id = state.selected;
    state.selected = null;
    updateUrl(false);
    renderDetail();
    const row = Array.from(controls.cases.children).find((entry) => entry.dataset.case === id);
    if (row) {
      row.setAttribute("aria-pressed","false");
      row.focus({preventScroll: true});
    } else controls.query.focus({preventScroll: true});
    if (mobile.matches) window.scrollTo(0, scrollBeforeDetail);
  }

  function renderAll() {
    const missingOutcomes = [state.left, state.right].filter((id) => withoutOutcomes.has(id));
    if (missingOutcomes.length && state.measure === "outcome") {
      state.measure = "content";
      state.filter = "all";
    }
    if (state.filter === "different" && !showsDifferentPoints()) state.filter = "all";
    for (const control of controls.measure.children) {
      control.setAttribute("aria-pressed", String(control.dataset.measure === state.measure));
      control.disabled = control.dataset.measure === "outcome" && Boolean(missingOutcomes.length);
    }
    const cases = scoredCases();
    const cohort = byId("cohort-note");
    cohort.hidden = cases.length === data.cases.length && !missingOutcomes.length;
    const note = [t(`Confronto sugli stessi ${cases.length} di ${data.cases.length} quesiti valutati.`, `Both configurations were graded on these ${cases.length} of ${data.cases.length} questions.`)];
    if (missingOutcomes.length) {
      const names = missingOutcomes.map((id) => configNames.get(id));
      note.push(`Concordanza non disponibile per ${names.join(" e ")}.`);
    }
    cohort.textContent = note.join(" ");
    byId("coverage-note").hidden = state.measure !== "coverage";
    byId("outcome-note").hidden = state.measure !== "outcome";
    updateSelectors();
    renderTotals(cases.map(({item}) => item));
    renderFilters(cases);
    renderList(cases);
    renderDetail();
  }

  for (const control of controls.measure.children) {
    control.addEventListener("click", () => {
      if (control.dataset.measure === state.measure) return;
      state.measure = control.dataset.measure;
      renderAll();
      updateUrl(true);
    });
  }
  for (const side of ["left", "right"]) {
    controls[side].addEventListener("change", () => {
      state[side] = controls[side].value;
      renderAll();
      updateUrl(false);
    });
  }
  byId("swap").addEventListener("click", () => {
    [state.left,state.right] = [state.right,state.left];
    if (state.filter === "left") state.filter = "right";
    else if (state.filter === "right") state.filter = "left";
    renderAll();
    updateUrl(false);
  });
  controls.query.addEventListener("input", () => {
    state.query = controls.query.value;
    updateUrl(false);
    renderList();
  });
  controls.sort.addEventListener("change", () => {
    state.sort = controls.sort.value;
    updateUrl(false);
    renderList();
  });
  window.addEventListener("popstate", () => {
    state = readState();
    renderAll();
    if (!state.selected && mobile.matches) window.scrollTo(0, scrollBeforeDetail);
  });
  renderAll();
  updateUrl(false);
  if (state.selected && mobile.matches) controls.detail.scrollIntoView();
})();
