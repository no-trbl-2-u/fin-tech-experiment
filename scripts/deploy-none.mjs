#!/usr/bin/env node
// scripts/deploy-none.mjs: nothing is deployed, so the deploy gate
// runs scripts/deploy-check.mjs with DEPLOY_PROVIDER=none unless the
// environment already names a provider. Kept as a wrapper so the
// kit's deploy-check.mjs stays unedited and upgrades cleanly.
process.env.DEPLOY_PROVIDER ??= 'none'
await import('./deploy-check.mjs')
