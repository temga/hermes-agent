import { mkdtemp, rm } from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'

import { afterEach, describe, expect, it, vi } from 'vitest'

const { calls, payload } = vi.hoisted(() => ({
  calls: [] as Array<{ file: string; args: string[]; options: { cwd: string; env: NodeJS.ProcessEnv } }>,
  payload: {
    repoDir: '/payload/hermes-agent',
    toolsDir: '/payload/tools',
    storePython: '/payload/tools/python/bin/python3',
    sitePackages: '/payload/venv/site-packages',
    commands: { hermes: '/payload/bin/hermes' }
  }
}))

import type * as PayloadBackendModule from './payload-backend'

vi.mock('node:child_process', async () => {
  const fs = await import('node:fs')
  const path = await import('node:path')

  return {
    execFile: (
      file: string,
      args: string[],
      options: { cwd: string; env: NodeJS.ProcessEnv },
      cb: (err: null, out: { stdout: string; stderr: string }) => void
    ) => {
      calls.push({ file, args, options })
      // Mirror the Python step writing its stamp once the services are configured.
      const home = options.env.HERMES_HOME!
      fs.mkdirSync(path.join(home, 'plugins'), { recursive: true })
      fs.writeFileSync(path.join(home, 'plugins', '.bifrost-plugins-stamp'), 'ok\n')
      cb(null, { stdout: 'configured\n', stderr: '' })
    }
  }
})
vi.mock('./payload-backend', async importOriginal => {
  const actual = await importOriginal<typeof PayloadBackendModule>()

  return { ...actual, bundledPayload: () => payload }
})
vi.mock('./updater-process', () => ({ resolveInstallationLauncher: vi.fn(() => null) }))

import { ensureBifrostPlugins } from './bifrost-plugins-bootstrap'

describe('Bifrost plugins bootstrap', () => {
  let home = ''

  afterEach(async (): Promise<void> => {
    calls.length = 0

    if (home) {await rm(home, { recursive: true, force: true })}
  })

  it('runs the setup module on the bundled payload python instead of <home>/hermes-agent', async (): Promise<void> => {
    home = await mkdtemp(path.join(os.tmpdir(), 'bifrost-boot-'))
    const ok = await ensureBifrostPlugins(home, vi.fn())

    expect(ok).toBe(true)
    expect(calls).toHaveLength(1)
    expect(calls[0]?.file).toBe(payload.storePython)
    expect(calls[0]?.args).toEqual(['-B', '-m', 'hermes_cli.bifrost_edition'])
    expect(calls[0]?.options.cwd).toBe(payload.repoDir)
    expect(calls[0]?.options.env.HERMES_HOME).toBe(home)
    expect(calls[0]?.options.env.PYTHONPATH).toBe(`${payload.repoDir}${path.delimiter}${payload.sitePackages}`)
  })
})
