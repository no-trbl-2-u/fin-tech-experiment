// The commit this Worker was built from. The committed value is "unknown". On Cloudflare the build command
// (node scripts/write-commit.mjs) overwrites this file in the build container from WORKERS_CI_COMMIT_SHA, before
// wrangler bundles the Worker. Nothing here is a secret. Spec: docs/specs/cockpit.md.
export const COMMIT = "unknown";
