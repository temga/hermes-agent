import { describe, expect, it, vi } from 'vitest'

const { client, NsisUpdater } = vi.hoisted(() => ({
  client: {
    autoDownload: true,
    autoInstallOnAppQuit: true,
    autoRunAppAfterInstall: false,
    channel: '',
    allowDowngrade: true,
    on: vi.fn(),
    setFeedURL: vi.fn(),
    checkForUpdates: vi.fn(async () => null),
    downloadUpdate: vi.fn(async () => []),
    quitAndInstall: vi.fn()
  },
  NsisUpdater: vi.fn()
}))

vi.mock('electron', () => ({ autoUpdater: {} }))
vi.mock('electron-updater', () => ({
  default: {
    MacUpdater: class {
      constructor() {
        throw new Error('MacUpdater must not be used on Windows')
      }
    },
    NsisUpdater: class {
      constructor() {
        NsisUpdater()

        return client
      }
    }
  }
}))

import { createNsisStrategy } from './nsis-client'

describe('Windows NSIS client wiring', () => {
  it('leaves the baked GitHub provider channel untouched and uses NsisUpdater', async (): Promise<void> => {
    const strategy = createNsisStrategy({
      channel: 'stable',
      feedBaseUrl: '',
      appVersion: '0.22.5-bifrost.9',
      log: vi.fn(),
      emitProgress: vi.fn(),
      beforeInstall: vi.fn(),
      onInstallFailure: vi.fn()
    })

    expect(NsisUpdater).toHaveBeenCalledTimes(1)
    expect(client.setFeedURL).not.toHaveBeenCalled()
    expect(client.channel).toBe('')
    expect(client.autoDownload).toBe(false)
    expect(client.autoInstallOnAppQuit).toBe(false)
    expect(client.autoRunAppAfterInstall).toBe(true)
    expect(client.allowDowngrade).toBe(false)
    await expect(strategy.check()).rejects.toThrow('Windows updater is not active')
  })

  it('applies an explicit feed authority when one is configured', (): void => {
    createNsisStrategy({
      channel: 'stable',
      feedBaseUrl: 'https://updates.example/win32/stable/',
      appVersion: '0.22.5-bifrost.9',
      log: vi.fn(),
      emitProgress: vi.fn(),
      beforeInstall: vi.fn(),
      onInstallFailure: vi.fn()
    })

    expect(client.channel).toBe('stable')
    expect(client.setFeedURL).toHaveBeenCalledWith({
      provider: 'generic',
      url: 'https://updates.example/win32/stable',
      channel: 'stable'
    })
  })
})
