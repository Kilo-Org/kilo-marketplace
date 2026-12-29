import assert from "node:assert/strict"
import { mkdir, readFile, rmdir, symlink, unlink, writeFile } from "node:fs/promises"
import { join } from "node:path"
import test from "node:test"
import { Jobs } from "@primitivesystemsdev/sdk"
import plugin from "./server.js"
import { watchReport } from "./watch.ts"

test("one saved report, no model, no network", async t => {
  let now = Date.parse("2030-01-01T00:00:00Z")
  t.mock.method(Date, "now", () => now)
  const receipt = { id: "run_" + "a".repeat(32), job: "sample", versionId: "version-1" }
  const file = { id: "art_" + "b".repeat(32), expiresAt: new Date(now + 90_000).toISOString() }
  const run = {
    ...receipt, status: "succeeded", message: "PRIVATE", output: { artifactId: file.id, extra: "PRIVATE" },
    artifacts: [null, { id: "art_" + "c".repeat(32) }, file],
  }
  let result = run
  const requests = []
  t.mock.method(globalThis, "fetch", async (url, options) => {
    requests.push([url, options.method])
    if (!result) throw Error("PRIVATE")
    return Response.json(result)
  })
  const client = new Jobs({ baseUrl: "https://worker.invalid", apiKey: "fixture", retries: 0 })
  const watch = await watchReport(client, receipt)
  const old = process.env.KILO_REPORT_WATCH
  t.after(async () => {
    if (old === undefined) delete process.env.KILO_REPORT_WATCH
    else process.env.KILO_REPORT_WATCH = old
    await watch.close()
  })
  delete process.env.KILO_REPORT_WATCH
  const tool = async () => (await plugin.server()).tool.primitive_report_status
  assert.match(await (await tool()).execute(), /No report/)
  process.env.KILO_REPORT_WATCH = watch.directory
  const { execute, args } = await tool()
  assert.deepEqual(args, {})
  const path = join(watch.directory, "status.json")
  assert.match(await execute(), /refresh/)
  assert.deepEqual(await Promise.all([watch.refresh(), watch.refresh()]), [true, true])
  assert.equal(requests.length, 1)
  assert.match(await execute(), /verify the bytes/)
  assert.doesNotMatch(await readFile(path, "utf8"), /PRIVATE|run_|art_|sample|fixture/)
  // A failed replacement must retire the old success even if the lookup also failed.
  await writeFile(join(watch.directory, "status.tmp"), "incomplete")
  result = null
  await assert.rejects(watch.refresh(), { code: "EEXIST" })
  assert.match(await execute(), /refresh/)
  result = run
  assert.equal(await watch.refresh(), true)
  assert.match(await execute(), /verify the bytes/)
  now += 60_000
  assert.match(await execute(), /stale/)
  await watch.refresh()
  now += 30_000
  assert.match(await execute(), /expired/)
  for (const artifacts of [[], [file, file], [{ ...file, expiresAt: "invalid" }]]) {
    result = { ...run, artifacts }
    await watch.refresh()
    assert.match(await execute(), /could not be identified/)
  }
  for (const status of ["queued", "starting", "running", "retry_wait", "cancel_requested", "failed", "cancelled", "timed_out"]) {
    result = { ...run, status }
    await watch.refresh()
    const text = await execute()
    assert.match(text, status === "retry_wait" ? /waiting to retry/ :
      status === "cancel_requested" ? /pending/ : new RegExp(status))
  }
  for (const change of [{ id: "wrong" }, { job: "wrong" }, { versionId: "wrong" }, { status: "PRIVATE" }, null]) {
    result = change && { ...run, ...change }
    assert.equal(await watch.refresh(), false)
    assert.match(await execute(), /refresh/)
    assert.doesNotMatch(await readFile(path, "utf8"), /PRIVATE/)
  }
  for (const [url, method] of requests)
    assert.deepEqual([url, method], ["https://worker.invalid/v1/runs/" + receipt.id, "GET"])
  await writeFile(path, JSON.stringify({ observedAt: now + 100, status: "running" }))
  assert.match(await execute(), /stale/)
  await writeFile(path, "x".repeat(257))
  assert.match(await execute(), /refresh/)
  if (process.platform === "win32") return
  await unlink(path)
  const alternate = join(watch.directory, "other.json")
  await writeFile(alternate, JSON.stringify({ observedAt: now, status: "running" }))
  try {
    await symlink(alternate, path)
    assert.match(await execute(), /refresh/)
  } finally {
    await unlink(alternate)
  }
})

test("closing an active watch stops reads and removes its state", async t => {
  const client = new Jobs({ baseUrl: "https://worker.invalid", apiKey: "fixture", retries: 0 })
  t.mock.method(globalThis, "fetch", (_, { signal }) => new Promise((_, reject) => {
    signal.addEventListener("abort", () => reject(signal.reason), { once: true })
  }))
  const watch = await watchReport(client, {
    id: "run_" + "1".repeat(32), job: "sample", versionId: "version-1",
  })
  const started = watch.refresh()
  const closing = watch.close()
  assert.equal(watch.close(), closing)
  await closing
  await watch.close()
  assert.equal(await started, false)
  assert.throws(() => watch.refresh(), /closed/)
  await assert.rejects(readFile(join(watch.directory, "status.json")), { code: "ENOENT" })
})

test("a failed rename leaves the next refresh usable", async t => {
  const receipt = { id: "run_" + "d".repeat(32), job: "sample", versionId: "version-1" }
  const client = new Jobs({ baseUrl: "https://worker.invalid", apiKey: "fixture", retries: 0 })
  t.mock.method(globalThis, "fetch", async () => Response.json({ ...receipt, status: "running" }))
  const watch = await watchReport(client, receipt)
  t.after(() => watch.close())
  const current = join(watch.directory, "status.json")
  await mkdir(current)
  try {
    await assert.rejects(watch.refresh(), error => {
      assert.ok(error instanceof AggregateError)
      assert.equal(error.cause, error.errors[0])
      assert.equal(error.cause.syscall, "rename")
      assert.equal(error.errors[1].path, current)
      return true
    })
    await assert.rejects(readFile(join(watch.directory, "status.tmp")), { code: "ENOENT" })
  } finally {
    await rmdir(current)
  }
  assert.equal(await watch.refresh(), true)
  assert.equal(JSON.parse(await readFile(current, "utf8")).status, "running")
})
