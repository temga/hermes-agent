import electronUpdater from 'electron-updater'

import { MacStrategy, type MacStrategyDeps } from './mac'

export type NsisClientDeps = Omit<MacStrategyDeps, 'updater' | 'prepareInstall' | 'platformLabel'> & {
  /** Empty when the baked GitHub provider in app-update.yml owns the feed. */
  feedBaseUrl: string
  log: (message: string) => void
}

/**
 * Bifrost edition: Windows NSIS updates via NsisUpdater (signed .exe + blockmap).
 * Squirrel's MacUpdater/nativeUpdater cannot apply an NSIS feed. NsisUpdater
 * verifies the package signature during downloadUpdate, so no second native
 * verification pass (prepareMacInstall) is needed before the handoff.
 */
export function createNsisStrategy(deps: NsisClientDeps): MacStrategy {
  const updater = new electronUpdater.NsisUpdater()

  updater.autoDownload = false
  updater.autoInstallOnAppQuit = false
  updater.autoRunAppAfterInstall = true
  updater.allowDowngrade = false
  updater.on('error', error => deps.log(`Windows updater: ${error.message}`))

  if (deps.feedBaseUrl) {
    const base = deps.feedBaseUrl.replace(/\/+$/, '')
    updater.channel = deps.channel
    updater.setFeedURL({ provider: 'generic', url: base, channel: deps.channel })
  }

  return new MacStrategy({ ...deps, updater, prepareInstall: async () => {}, platformLabel: 'Windows' })
}
