import { constants } from "node:fs"
import { lstat, open } from "node:fs/promises"
import { isAbsolute, join } from "node:path"

const refresh = "Ask the owning app to refresh this receipt. Do not submit another job."

// All text is local. Never pass file contents, service messages or paths to the model.
function nextStep({ observedAt, status, expiresAt }, now) {
  if (!Number.isSafeInteger(observedAt) || observedAt > now || now - observedAt >= 60_000)
    return "Status is stale or the clocks disagree. " + refresh
  switch (status) {
    case "queued":
    case "starting":
    case "running":
      return "The last check found the report " + status + ". Wait for the app's next update."
    case "retry_wait":
      return "The service is waiting to retry this run. Do not start another job."
    case "cancel_requested":
      return "Cancellation is pending. Ask the app to confirm the final state before acting."
    case "failed":
    case "cancelled":
    case "timed_out":
      return "The report ended (" + status + "). Have the owner review the run before any new submission."
    case "succeeded":
      if (!Number.isSafeInteger(expiresAt))
        return "The run succeeded but its expected file could not be identified. " + refresh
      if (expiresAt <= now)
        return "The run succeeded but its file has expired. Ask the owner about a retained copy before rerunning."
      return "The run succeeded and listed an unexpired file. Ask the app to recheck access and verify the bytes."
    default:
      return refresh
  }
}

async function check(directory) {
  if (!directory || !isAbsolute(directory))
    return "No report connected. Ask the app owner to enable a local report watch."
  try {
    if (!(await lstat(directory)).isDirectory()) return refresh
    const path = join(directory, "status.json")
    if (!(await lstat(path)).isFile()) return refresh
    const file = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
    try {
      const stats = await file.stat()
      if (!stats.isFile() || stats.size < 1 || stats.size > 256) return refresh
      const buffer = Buffer.alloc(stats.size)
      const { bytesRead } = await file.read(buffer)
      if (bytesRead !== stats.size) return refresh
      return nextStep(JSON.parse(buffer.toString("utf8")), Date.now())
    } finally {
      await file.close()
    }
  } catch {
    return refresh
  }
}

export default {
  id: "primitive-report-watch",
  async server() {
    const directory = process.env.KILO_REPORT_WATCH
    return {
      tool: {
        primitive_report_status: {
          description: "Check the one connected report using local status only. Cannot start or retry jobs, verify delivery or grant access.",
          args: {},
          execute: async () => check(directory),
        },
      },
    }
  },
}
