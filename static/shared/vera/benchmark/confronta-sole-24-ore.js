(() => {
  const names = {vera: "Astra 6.2 — Vera", codex: "Astra 6.2 — Codex", rigo: "Astra 6.2 — Vera + Rigo MCP", massimaria: "Astra 6.2 — Vera + MassimarIA"};
  const get = id => document.getElementById(id);
  const left = get("left"), right = get("right");
  for (const select of [left, right]) {
    for (const [id, name] of Object.entries(names)) select.add(new Option(name, id));
  }
  right.value = "codex";

  function row(label, values, code) {
    const tr = document.createElement("tr");
    const heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = label;
    if (code) {
      const small = document.createElement("small");
      small.textContent = code;
      heading.append(small);
    }
    tr.append(heading);
    for (const value of values) tr.insertCell().textContent = value;
    return tr;
  }

  function render() {
    const ids = [left.value, right.value];
    for (const [select, other] of [[left, right], [right, left]]) {
      for (const option of select.options) option.disabled = option.value === other.value;
    }
    get("first").textContent = names[left.value];
    get("second").textContent = names[right.value];
    const metric = Number(get("metric").value);
    const query = get("search").value.trim().toLocaleLowerCase("it");
    const shown = soleCases.filter(item => (item.code + " " + item.title).toLocaleLowerCase("it").includes(query));
    get("caption").textContent = get("metric").selectedOptions[0].text + " · " + shown.length + " quesiti visualizzati";
    const denominator = metric ? soleCases.length : soleCases.reduce((sum, item) => sum + item.points, 0);
    const totals = ids.map(id => {
      const score = soleCases.reduce((sum, item) => sum + item.scores[id][metric], 0);
      return score + "/" + denominator + " (" + Math.round(100 * score / denominator) + "%)";
    });
    get("rows").replaceChildren(row("Totale sui 111 quesiti", totals), ...shown.map(item =>
      row(item.title, ids.map(id => metric ? (item.scores[id][1] ? "Concorde" : "Discorde") : item.scores[id][0] + "/" + item.points), item.code)
    ));
  }
  get("swap").onclick = () => {
    [left.value, right.value] = [right.value, left.value];
    render();
  };
  for (const control of [left, right, get("metric"), get("search")]) control.addEventListener("input", render);
  render();
})();
