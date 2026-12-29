// Application side only. The Kilo entry point has no SDK dependency or credentials.
import { mkdtemp, rename, rm, rmdir, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import type { Jobs, Receipt, Run } from "@primitivesystemsdev/sdk"

type Approved = Pick<Receipt, "id" | "job" | "versionId">
const states = new Set([
  "queued", "starting", "running", "retry_wait", "cancel_requested",
  "failed", "cancelled", "timed_out", "succeeded",
])

function expectedExpiry(run: Run) {
  if (run.status !== "succeeded" || !Array.isArray(run.artifacts)) return
  const id = (run.output as { artifactId?: unknown } | null)?.artifactId
  if (typeof id !== "string" || !/^art_[a-f0-9]{32}$/.test(id)) return
  const matches = run.artifacts.filter(file => file?.id === id)
  if (matches.length !== 1 || typeof matches[0].expiresAt !== "string") return
  return Date.parse(matches[0].expiresAt)
}

export async function watchReport(jobs: Jobs, { id, job, versionId }: Approved) {
  if (!/^run_[a-f0-9]{32}$/.test(id) || !job || !versionId) throw Error("Expected a saved receipt")
  const directory = await mkdtemp(join(tmpdir(), "kilo-report-"))
  const current = join(directory, "status.json")
  const next = join(directory, "status.tmp")
  let closing: Promise<void> | undefined
  let pending: Promise<boolean> | undefined
  const controller = new AbortController()

  async function discardSnapshot() {
    // A staging error must not leave the previous success visible to Kilo.
    try {
      await rm(current, { force: true })
    } finally {
      await rm(next, { force: true })
    }
  }

  async function update() {
    const observedAt = Date.now()
    let status = "unavailable"
    let expiresAt: number | undefined
    try {
      const run = await jobs.runs.get(id, controller.signal)
      if (run.id === id && run.job === job && run.versionId === versionId && states.has(run.status)) {
        expiresAt = expectedExpiry(run)
        status = run.status
      }
    } catch {
      // Replace an older success after a failed read. Never export the error text.
    }
    if (controller.signal.aborted) return false
    try {
      await writeFile(next, JSON.stringify({ observedAt, status, expiresAt }), { flag: "wx", mode: 0o600 })
      await rename(next, current)
    } catch (error) {
      try {
        await discardSnapshot()
      } catch (cleanupError) {
        throw new AggregateError([error, cleanupError], "Could not update or clear report status", { cause: error })
      }
      throw error
    }
    return status !== "unavailable"
  }

  async function cleanup() {
    controller.abort()
    try {
      await pending
    } finally {
      await discardSnapshot()
      await rmdir(directory)
    }
  }

  return {
    directory,
    refresh() {
      if (controller.signal.aborted) throw Error("Watch closed")
      // Coalesce overlaps so a slower response cannot overwrite newer state.
      return pending ??= update().finally(() => {
        pending = undefined
      })
    },
    close() {
      return closing ??= cleanup()
    },
  }
}
