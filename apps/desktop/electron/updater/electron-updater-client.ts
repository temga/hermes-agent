import type { ChannelTarget } from './channel'
import { createChannelMacStrategy, createMacStrategy, type MacClientDeps } from './mac-client'
import { createNsisStrategy } from './nsis-client'

import type { UpdaterStrategy } from './index'

/**
 * Bifrost edition: platform dispatch for `electron-updater` artifacts.
 * Windows NSIS uses NsisUpdater; macOS uses MacUpdater (Squirrel.Mac).
 */
export function createElectronUpdaterStrategy(
  deps: MacClientDeps,
  target?: ChannelTarget
): UpdaterStrategy {
  if (process.platform === 'win32' && !target) {
    return createNsisStrategy(deps)
  }

  return target ? createChannelMacStrategy(deps, target) : createMacStrategy(deps)
}
