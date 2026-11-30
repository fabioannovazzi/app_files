(() => {
  const id = "vera-astra-62-massimaria";
  const comparison = window.fiscalBenchmarkComparison;
  const registers = window.fiscalBenchmarkPointRegisters;
  const scores = {
    "E26-01": {"content":[8,10,false],"coverage":[2,8,true],"citations":[4,null,true]},
    "E26-02": {"content":[10,13,false],"coverage":[3,10,true],"citations":[4,null,true]},
    "E26-03": {"content":[5,6,false],"coverage":[1,5,true],"citations":[3,null,true]},
    "E26-04": {"content":[12,12,false],"coverage":[5,12,true],"citations":[5,null,true]},
    "E26-05": {"content":[6,7,false],"coverage":[4,6,true],"citations":[3,null,true]},
    "E26-06": {"content":[7,7,false],"coverage":[6,7,true],"citations":[10,null,true]},
    "E26-07": {"content":[5,9,false],"coverage":[3,5,true],"citations":[3,null,true]},
    "E26-08": {"content":[10,10,false],"coverage":[3,10,true],"citations":[3,null,true]},
    "E26-09": {"content":[14,15,false],"coverage":[4,14,true],"citations":[3,null,true]},
    "E26-10": {"content":[10,12,false],"coverage":[2,10,true],"citations":[3,null,true]},
    "E26-B02-01": {"content":[10,10,false],"coverage":[4,10,true],"citations":[6,null,true]},
    "E26-B02-02": {"content":[7,8,false],"coverage":[6,7,true],"citations":[8,null,true]},
    "E26-B02-03": {"content":[6,6,false],"coverage":[2,6,true],"citations":[2,null,true]},
    "E26-B02-04": {"content":[6,7,false],"coverage":[1,6,true],"citations":[3,null,true]},
    "E26-B02-05": {"content":[5,7,false],"coverage":[2,5,true],"citations":[2,null,true]},
    "E26-B02-06": {"content":[4,7,false],"coverage":[2,4,true],"citations":[5,null,true]},
    "E26-B02-07": {"content":[6,6,false],"coverage":[2,6,true],"citations":[2,null,true]},
    "E26-B02-08": {"content":[6,6,false],"coverage":[5,6,true],"citations":[5,null,true]},
    "E26-B02-09": {"content":[4,5,false],"coverage":[2,4,true],"citations":[2,null,true]},
    "E26-B02-10": {"content":[7,7,false],"coverage":[2,7,true],"citations":[2,null,true]},
    "E26-B02-11": {"content":[13,13,false],"coverage":[1,13,true],"citations":[1,null,true]},
    "E26-B02-12": {"content":[7,7,false],"coverage":[4,7,true],"citations":[5,null,true]},
    "E26-B02-13": {"content":[5,5,false],"coverage":[2,5,true],"citations":[2,null,true]},
    "E26-B02-14": {"content":[4,4,false],"coverage":[2,4,true],"citations":[3,null,true]},
    "E26-B02-15": {"content":[8,8,false],"coverage":[6,8,true],"citations":[3,null,true]}
  };

  comparison.configs.push({id, label: "Vera · Astra 6.2 + MassimarIA", outcome: false});
  for (const item of comparison.cases) {
    if (!scores[item.id]) continue;
    item.scores[id] = scores[item.id];
    registers[item.id].push(id);
  }
})();
