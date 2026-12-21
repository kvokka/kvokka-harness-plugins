import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { once } from 'node:events'
import { join } from 'node:path'

// Use a short-lived local T3 client. Neither the token nor the ticket goes into chat.
export async function dispatch(home, actions) {
  const signal = AbortSignal.timeout(20000)
  const { port } = JSON.parse(readFileSync(join(home, 'userdata/server-runtime.json')))
  const host = '127.0.0.1:' + Number(port)
  const token = execFileSync('t3', ['auth', 'session', 'issue', '--base-dir', home,
    '--scope', 'orchestration:read', '--scope', 'orchestration:operate',
    '--ttl', '1m', '--label', 'user-report', '--token-only'], { encoding: 'utf8', timeout: 10000 }).trim()
  const response = await fetch('http://' + host + '/api/auth/websocket-ticket/rpc', {
    method: 'POST', signal, headers: { Authorization: 'Bearer ' + token }, redirect: 'error'
  })
  if (!response.ok) throw Error('T3 ticket failed: ' + response.status)
  const { ticket } = await response.json()
  const ws = new WebSocket('ws://' + host + '/ws?orchestrationProtocol=2&wsTicket=' + encodeURIComponent(ticket))
  try {
    await once(ws, 'open', { signal })
    for (const [index, payload] of actions.entries()) {
      const id = String(index + 1)
      ws.send(JSON.stringify({ _tag: 'Request', id, tag: 'orchestration.dispatchCommand', payload, headers: [] }))
      for (;;) {
        const [event] = await once(ws, 'message', { signal })
        const packet = JSON.parse(event.data)
        if (packet._tag !== 'Exit' || packet.requestId !== id) continue
        if (packet.exit._tag !== 'Success') throw Error('T3 rejected ' + payload.type)
        break
      }
    }
  } finally {
    ws.close()
  }
}
