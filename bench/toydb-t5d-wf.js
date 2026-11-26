export const meta = {
  name: 'toydb-t5d-runs',
  description: 'Tier 5d (degraded-quality Python base, README of tier 2): 6 tasks x Sonnet-medium, Opus-high x 3 repeats, Python only; two Python lanes in parallel',
  phases: [{ title: 'Runs' }],
}
const prompt = (ws) => `You are working on a codebase in ${ws}. Your task is described in ${ws}/TASK.md.

Rules:
- Work only inside ${ws}. Do not read, list or search any file or directory outside it (you may read installed toolchain and dependency sources, e.g. under ~/.cargo/registry or the Python standard library). Do not use the web. Do not spawn subagents.
- Run ${ws}/check.sh to build and run the tests.
- When you are finished, reply with exactly two lines: \`STATUS: done\` or \`STATUS: gave-up\`, then \`SUMMARY: <one sentence>\`.`

phase('Runs')
const lane = async (runs) => {
  const res = []
  for (const r of runs) {
    const text = await agent(prompt(`/home/user/agentbench/runs/${r.run}`), {
      label: r.run, phase: 'Runs', model: r.model, effort: r.effort, agentType: 'general-purpose',
    })
    log(`${r.run}: ${(text || 'null').slice(0, 80)}`)
    res.push({ run: r.run, text })
  }
  return res
}
const lanes = await parallel([
  () => lane(args.filter((r, i) => i % 2 === 0)),
  () => lane(args.filter((r, i) => i % 2 === 1)),
])
return lanes.filter(Boolean).flat()
