'use strict'
// DEPRECATED: replay() copies the Python router for the static page. It will be
// removed in the next major version. Add new features to the Python version only.
const byId = id => document.getElementById(id)
const examples = results.adaptive.tasks
let mode = 'static'
const prices = {economy: 500, premium: 3000}
const fees = n => '$' + (n / 1e6).toFixed(4)

function replay(index, policy, budget) {
  const task = results[policy].tasks[index]
  let cost = 0
  const trace = task.trace.map(step => {
    const tier = step.split(':')[0]
    if (cost + prices[tier] > budget) return tier + ':budget'
    cost += prices[tier]
    return step
  })
  const passed = trace.some(step => step.endsWith(':pass'))
  return {trace, passed, answer: passed ? task.expected : null, attempts: [], nominal_micro_usd: cost}
}

function render(data) {
  byId('status').textContent = data.passed ? 'Accepted · ' + data.answer : 'No accepted answer'
  const steps = byId('steps')
  steps.replaceChildren()
  for (const step of data.trace) {
    const [tier, outcome] = step.split(':')
    const node = document.createElement('div')
    const reason = {pass:'Accepted', reject:'Rejected', budget:'Over budget', unavailable:'Unavailable'}
    node.className = outcome === 'pass' ? 'step' : 'step warn'
    node.textContent = tier[0].toUpperCase() + tier.slice(1) + ' · ' + reason[outcome]
    const detail = document.createElement('span')
    const a = data.attempts.find(item => item.tier === tier)
    detail.textContent = outcome === 'budget' ? 'Skipped · $0' : fees(prices[tier])
    if (a) detail.textContent += ' · ' + a.elapsed_ms + ' ms'
    if (a && mode === 'live') detail.textContent += ' · ' + (a.prompt_tokens ?? '?') +
      ' in / ' + (a.completion_tokens ?? '?') + ' out · ' + a.model
    node.append(detail)
    steps.append(node)
  }
  byId('summary').textContent = 'Nominal cost  ' + fees(data.nominal_micro_usd) + ' · ' +
    data.trace.filter(s => !s.endsWith(':budget')).length + ' calls'
}

async function run(event) {
  event?.preventDefault()
  const index = +byId('example').value
  const policy = byId('policy').value
  const budget = +byId('limit').value
  if (mode === 'static') return render(replay(index, policy, budget))
  const payload = {mode, policy, budget, prompt: examples[index].prompt}
  if (mode === 'live') Object.assign(payload, {prompt: byId('prompt').value, expected: byId('expected').value})
  const controls = Array.from(byId('form').elements)
  controls.forEach(c => c.disabled = true)
  byId('steps').replaceChildren()
  byId('summary').textContent = ''
  byId('status').textContent = 'Routing…'
  try {
    const response = await fetch('/v1/route', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)})
    const data = await response.json()
    if (!response.ok) throw Error(data.error)
    render(data)
  } catch (error) {
    byId('status').textContent = error.message
  } finally {
    controls.forEach(c => c.disabled = false)
  }
}

function syncExample() {
  const task = examples[byId('example').value]
  byId('prompt').value = task.prompt + '. Reply with the answer only.'
  byId('expected').value = task.expected
}
async function init() {
  examples.forEach((task, i) => byId('example').add(new Option(task.prompt, i)))
  byId('example').value = '8'
  byId('example').onchange = syncExample
  syncExample()
  byId('form').onsubmit = run
  render(replay(8, 'cascade', 3500))
  if (location.hostname !== '127.0.0.1') return
  try {
    const info = await (await fetch('/v1/info')).json()
    if (!['demo','live'].includes(info.mode)) return
    mode = info.mode
  } catch { return }
  if (mode === 'live') {
    byId('custom').hidden = false
    byId('mode').textContent = 'Live · paid calls'
    byId('run').textContent = 'Send to paid providers →'
    byId('note').textContent = 'Prompts may go to Groq and OpenAI. Fees are simulated and do not cap real charges. Only send approved data.'
    byId('steps').replaceChildren()
    byId('summary').textContent = ''
    byId('status').textContent = 'Ready for a live request'
  } else {
    byId('mode').textContent = 'Local API · demo'
    byId('note').textContent += ' Timing measures local replay only.'
  }
}
if (typeof document !== 'undefined') init()
