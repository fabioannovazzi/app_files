(() => {
  const id = "vera-opus-55-rigo-mcp";
  const comparison = window.fiscalBenchmarkComparison;
  const registers = window.fiscalBenchmarkPointRegisters;
  const scores = {
    "E26-01": {"content":[4,10,false],"coverage":[3,4,false],"citations":[39,39,false]},
    "E26-02": {"content":[10,13,false],"coverage":[6,10,false],"citations":[41,43,false]},
    "E26-03": {"content":[4,6,false],"coverage":[4,4,false],"citations":[29,29,false]},
    "E26-04": {"content":[9,12,false],"coverage":[8,9,false],"citations":[51,51,false]},
    "E26-05": {"content":[6,7,false],"coverage":[6,6,false],"citations":[39,39,false]},
    "E26-06": {"content":[5,7,false],"coverage":[4,5,false],"citations":[31,32,false]},
    "E26-07": {"content":[6,9,false],"coverage":[5,6,false],"citations":[35,36,false]},
    "E26-08": {"content":[9,10,false],"coverage":[7,9,false],"citations":[34,34,false]},
    "E26-09": {"content":[10,15,false],"coverage":[8,10,false],"citations":[50,50,false]},
    "E26-10": {"content":[10,12,false],"coverage":[8,10,false],"citations":[31,34,false]},
    "E26-B02-01": {"content":[9,10,false],"coverage":[9,9,false],"citations":[52,53,false]},
    "E26-B02-02": {"content":[8,8,false],"coverage":[8,8,false],"citations":[29,30,false]},
    "E26-B02-03": {"content":[6,6,false],"coverage":[6,6,false],"citations":[54,54,false]},
    "E26-B02-04": {"content":[6,7,false],"coverage":[5,6,false],"citations":[39,40,false]},
    "E26-B02-05": {"content":[4,7,false],"coverage":[4,4,false],"citations":[41,41,false]},
    "E26-B02-06": {"content":[6,7,false],"coverage":[6,6,false],"citations":[41,44,true]},
    "E26-B02-07": {"content":[6,6,false],"coverage":[6,6,false],"citations":[26,28,true]},
    "E26-B02-08": {"content":[6,6,false],"coverage":[6,6,false],"citations":[62,62,false]},
    "E26-B02-09": {"content":[4,5,false],"coverage":[4,4,false],"citations":[35,35,false]},
    "E26-B02-10": {"content":[7,7,false],"coverage":[7,7,false],"citations":[48,50,true]},
    "E26-B02-11": {"content":[13,13,false],"coverage":[12,13,false],"citations":[62,62,false]},
    "E26-B02-12": {"content":[7,7,false],"coverage":[7,7,false],"citations":[53,55,true]},
    "E26-B02-13": {"content":[5,5,false],"coverage":[5,5,false],"citations":[48,52,false]},
    "E26-B02-14": {"content":[4,4,false],"coverage":[4,4,false],"citations":[29,31,false]},
    "E26-B02-15": {"content":[6,8,false],"coverage":[6,6,false],"citations":[34,36,false]},
    "E26-B03-01": {"content":[4,8,false],"coverage":[4,4,false],"citations":[45,46,false]},
    "E26-B03-02": {"content":[7,14,false],"coverage":[7,7,false],"citations":[44,46,false]},
    "E26-B03-03": {"content":[12,17,false],"coverage":[11,12,false],"citations":[72,73,true]},
    "E26-B03-04": {"content":[5,9,false],"coverage":[5,5,false],"citations":[37,39,false]},
    "E26-B03-05": {"content":[7,8,false],"coverage":[7,7,false],"citations":[31,32,false]},
    "E26-B03-06": {"content":[6,9,false],"coverage":[5,6,false],"citations":[35,36,false]},
    "E26-B03-07": {"content":[5,10,false],"coverage":[5,5,false],"citations":[34,35,false]},
    "E26-B03-08": {"content":[9,9,false],"coverage":[9,9,false],"citations":[53,56,false]},
    "E26-B03-09": {"content":[10,12,false],"coverage":[9,10,false],"citations":[45,47,false]},
    "E26-B03-10": {"content":[6,8,false],"coverage":[6,6,false],"citations":[30,30,false]},
    "E26-B03-11": {"content":[4,7,false],"coverage":[4,4,false],"citations":[22,23,false]}
  };

  comparison.configs.push({id, label: "Vera · Opus 5.5 + Rigo MCP", outcome: false});
  for (const item of comparison.cases) {
    if (!scores[item.id]) continue;
    item.scores[id] = scores[item.id];
    registers[item.id].push(id);
  }
})();
