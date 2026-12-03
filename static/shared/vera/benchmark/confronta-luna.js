(() => {
  const id = "codex-luna-6";
  const comparison = window.fiscalBenchmarkComparison;
  const outcomes = window.fiscalBenchmarkOutcomes;
  const cases = {
    "E26-01": {"scores":{"content":[4,10,false],"coverage":[3,4,false],"citations":[14,15,false]},"outcome":{"result":"not_established"}},
    "E26-02": {"scores":{"content":[6,13,false],"coverage":[4,6,false],"citations":[9,9,false]},"outcome":{"result":"not_established"}},
    "E26-03": {"scores":{"content":[3,6,false],"coverage":[3,3,false],"citations":[11,11,false]},"outcome":{"result":"not_established"}},
    "E26-04": {"scores":{"content":[10,12,false],"coverage":[9,10,false],"citations":[21,21,false]},"outcome":{"result":"pass"}},
    "E26-05": {"scores":{"content":[6,7,false],"coverage":[5,6,false],"citations":[10,11,false]},"outcome":{"result":"pass"}},
    "E26-06": {"scores":{"content":[4,7,false],"coverage":[2,4,false],"citations":[9,10,false]},"outcome":{"result":"not_established"}},
    "E26-07": {"scores":{"content":[3,9,false],"coverage":[2,3,false],"citations":[6,7,false]},"outcome":{"result":"not_established"}},
    "E26-08": {"scores":{"content":[8,10,false],"coverage":[7,8,false],"citations":[10,10,false]},"outcome":{"result":"not_established"}},
    "E26-09": {"scores":{"content":[8,15,false],"coverage":[3,8,false],"citations":[10,10,false]},"outcome":{"result":"not_established"}},
    "E26-10": {"scores":{"content":[7,12,false],"coverage":[6,7,false],"citations":[11,11,false]},"outcome":{"result":"pass"}},
    "E26-B02-01": {"scores":{"content":[7,10,false],"coverage":[7,7,false],"citations":[19,19,false]},"outcome":{"result":"pass"}},
    "E26-B02-02": {"scores":{"content":[6,8,false],"coverage":[4,6,false],"citations":[15,15,false]},"outcome":{"result":"pass"}},
    "E26-B02-03": {"scores":{"content":[5,6,false],"coverage":[5,5,false],"citations":[11,12,false]},"outcome":{"result":"pass"}},
    "E26-B02-04": {"scores":{"content":[5,7,false],"coverage":[5,5,false],"citations":[16,16,false]},"outcome":{"result":"pass"}},
    "E26-B02-05": {"scores":{"content":[5,7,false],"coverage":[4,5,false],"citations":[13,13,false]},"outcome":{"result":"pass"}},
    "E26-B02-06": {"scores":{"content":[4,7,false],"coverage":[4,4,false],"citations":[13,13,false]},"outcome":{"result":"different"}},
    "E26-B02-07": {"scores":{"content":[5,6,false],"coverage":[5,5,false],"citations":[13,13,false]},"outcome":{"result":"pass"}},
    "E26-B02-08": {"scores":{"content":[3,6,false],"coverage":[3,3,false],"citations":[8,8,false]},"outcome":{"result":"pass"}},
    "E26-B02-09": {"scores":{"content":[2,5,false],"coverage":[2,2,false],"citations":[6,6,false]},"outcome":{"result":"not_established"}},
    "E26-B02-10": {"scores":{"content":[7,7,false],"coverage":[3,7,false],"citations":[3,6,false]},"outcome":{"result":"pass"}},
    "E26-B02-11": {"scores":{"content":[12,13,false],"coverage":[8,12,false],"citations":[22,23,false]},"outcome":{"result":"pass"}},
    "E26-B02-12": {"scores":{"content":[7,7,false],"coverage":[6,7,false],"citations":[15,15,false]},"outcome":{"result":"pass"}},
    "E26-B02-13": {"scores":{"content":[4,5,false],"coverage":[4,4,false],"citations":[13,13,false]},"outcome":{"result":"pass"}},
    "E26-B02-14": {"scores":{"content":[4,4,false],"coverage":[3,4,false],"citations":[6,6,false]},"outcome":{"result":"pass"}},
    "E26-B02-15": {"scores":{"content":[6,8,false],"coverage":[6,6,false],"citations":[12,12,false]},"outcome":{"result":"pass"}},
    "E26-B03-01": {"scores":{"content":[5,8,false],"coverage":[5,5,false],"citations":[7,7,false]},"outcome":{"result":"different"}},
    "E26-B03-02": {"scores":{"content":[7,14,false],"coverage":[6,7,false],"citations":[9,9,false]},"outcome":{"result":"pass"}},
    "E26-B03-03": {"scores":{"content":[7,17,false],"coverage":[6,7,false],"citations":[11,11,false]},"outcome":{"result":"pass"}},
    "E26-B03-04": {"scores":{"content":[4,9,false],"coverage":[2,4,false],"citations":[11,11,false]},"outcome":{"result":"pass"}},
    "E26-B03-05": {"scores":{"content":[4,8,false],"coverage":[4,4,false],"citations":[9,9,false]},"outcome":{"result":"not_established"}},
    "E26-B03-06": {"scores":{"content":[2,9,false],"coverage":[2,2,false],"citations":[3,3,false]},"outcome":{"result":"not_established"}},
    "E26-B03-07": {"scores":{"content":[3,10,false],"coverage":[3,3,false],"citations":[8,8,false]},"outcome":{"result":"not_established"}},
    "E26-B03-08": {"scores":{"content":[7,9,false],"coverage":[4,7,false],"citations":[7,7,false]},"outcome":{"result":"not_established"}},
    "E26-B03-09": {"scores":{"content":[6,12,false],"coverage":[4,6,false],"citations":[14,14,false]},"outcome":{"result":"pass"}},
    "E26-B03-10": {"scores":{"content":[5,8,false],"coverage":[2,5,false],"citations":[5,5,false]},"outcome":{"result":"pass"}},
    "E26-B03-11": {"scores":{"content":[4,7,false],"coverage":[3,4,false],"citations":[10,10,false]},"outcome":{"result":"pass"}},
    "E26-B03-12": {"scores":{"content":[6,12,false],"coverage":[4,6,false],"citations":[7,7,false]},"outcome":{"result":"pass"}},
    "E26-B03-13": {"scores":{"content":[4,12,false],"coverage":[2,4,false],"citations":[4,4,false]},"outcome":{"result":"different"}},
    "E26-B03-14": {"scores":{"content":[5,6,false],"coverage":[4,5,false],"citations":[9,9,false]},"outcome":{"result":"pass"}},
    "E26-B03-15": {"scores":{"content":[4,9,false],"coverage":[3,4,false],"citations":[6,6,false]},"outcome":{"result":"different"}},
    "E26-B03-16": {"scores":{"content":[6,8,false],"coverage":[4,6,false],"citations":[4,4,false]},"outcome":{"result":"pass"}},
    "E26-B03-17": {"scores":{"content":[4,6,false],"coverage":[4,4,false],"citations":[6,6,false]},"outcome":{"result":"pass"}},
    "E26-B03-18": {"scores":{"content":[5,12,false],"coverage":[5,5,false],"citations":[11,11,false]},"outcome":{"result":"not_established"}},
    "E26-B03-19": {"scores":{"content":[3,8,false],"coverage":[2,3,false],"citations":[4,5,false]},"outcome":{"result":"pass"}},
    "E26-B03-20": {"scores":{"content":[8,9,false],"coverage":[3,8,false],"citations":[3,3,false]},"outcome":{"result":"pass"}},
    "E26-B03-21": {"scores":{"content":[8,9,false],"coverage":[8,8,false],"citations":[7,7,false]},"outcome":{"result":"pass"}},
    "E26-B03-22": {"scores":{"content":[0,6,false],"coverage":[0,0,false],"citations":[1,1,false]},"outcome":{"result":"not_established"}},
    "E26-B03-23": {"scores":{"content":[5,7,false],"coverage":[4,5,false],"citations":[6,6,false]},"outcome":{"result":"different"}},
    "E26-B03-24": {"scores":{"content":[5,7,false],"coverage":[4,5,false],"citations":[8,8,false]},"outcome":{"result":"different"}},
    "E26-B03-25": {"scores":{"content":[3,15,false],"coverage":[2,3,false],"citations":[11,12,false]},"outcome":{"result":"not_established"}},
    "E26-B03-26": {"scores":{"content":[4,7,false],"coverage":[4,4,false],"citations":[7,7,false]},"outcome":{"result":"pass"}},
    "E26-B03-27": {"scores":{"content":[5,8,false],"coverage":[5,5,false],"citations":[3,3,false]},"outcome":{"result":"pass"}},
    "E26-B03-28": {"scores":{"content":[7,11,false],"coverage":[4,7,false],"citations":[6,7,false]},"outcome":{"result":"pass"}},
    "E26-B03-29": {"scores":{"content":[7,9,false],"coverage":[5,7,false],"citations":[6,6,false]},"outcome":{"result":"pass"}},
    "E26-B03-30": {"scores":{"content":[3,12,false],"coverage":[1,3,false],"citations":[5,5,false]},"outcome":{"result":"different"}}
  };

  comparison.configs.push({id, label: "Luna 6 — Codex", opinion: false});
  for (const item of comparison.cases) {
    const {scores, outcome} = cases[item.id];
    item.scores[id] = scores;
    outcomes[item.id].results[id] = [outcome];
  }
})();
