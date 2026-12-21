// A model can select a name. Only the profile supplies repositories and executable arguments.
import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'

function tool() {
  const cache = resolve(import.meta.dirname, '../../before-after')
  const tools = process.env.USER_REPORT_BEFORE_AFTER ? [process.env.USER_REPORT_BEFORE_AFTER] :
    (existsSync(cache) ? readdirSync(cache) : []).map(dir => join(cache, dir, 'skills/before-after/scripts/before-after'))
  const installed = tools.filter(path => existsSync(path))
  if (installed.length !== 1) throw Error('Install before-after or set USER_REPORT_BEFORE_AFTER to its executable.')
  return installed[0]
}

export function scenarios(dir) {
  const file = join(dir, 'captures.json')
  if (!existsSync(file)) return {}
  const entries = JSON.parse(readFileSync(file, 'utf8'))[process.cwd()] ?? {}
  return Object.fromEntries(Object.entries(entries).filter(([name, args]) =>
    /^[\w-]+$/.test(name) && Array.isArray(args) && ['terminal', 'browser'].includes(args[0]) &&
    args.every(a => typeof a === 'string') && args.includes('--')))
}

export function capture(args, base) {
  const executable = tool()
  writeFileSync(base + '.capture', '', { flag: 'wx', mode: 0o600 })
  const out = execFileSync(executable, args, { encoding: 'utf8', timeout: 120000 })
  const pair = /^Before: (.+\/before\.png)\nAfter: (.+\/after\.png)(?:\nExit: (.+))?$/m.exec(out)
  if (!pair) throw Error('before-after did not return a PNG pair')
  writeFileSync(base + '-before.png', readFileSync(pair[1]), { mode: 0o600, flag: 'wx' })
  writeFileSync(base + '-after.png', readFileSync(pair[2]), { mode: 0o600, flag: 'wx' })
  return pair[3] ? 'Exit codes: ' + pair[3] : 'Browser capture'
}
