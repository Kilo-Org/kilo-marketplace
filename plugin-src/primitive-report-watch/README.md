# Primitive Report Watch

Ask Kilo “Should I wait for the existing report or check the file now?” while a TypeScript export runs. The `primitive_report_status` tool takes no arguments. It tells you whether the service is waiting to retry. It has no retry schedule. Once the job succeeds, it checks whether the expected file is listed and still within its retention period.

The server plugin reads one local snapshot. It cannot submit, cancel, retry, download or verify a report. A result is advisory. The application remains responsible for authorization and verifying the downloaded bytes.

## Connect one approved report

For development, load the server plugin from this directory. After publication you can also install it from Kilo Marketplace. On the same machine, in the trusted application that owns the report, use Node 24.20+ and `@primitivesystemsdev/sdk@0.2.0`. Copy [watch.ts](watch.ts) into that app. It takes an existing read-only SDK client and the saved receipt for one authorized run. The report must return `output.artifactId` for its file.

```ts
import { watchReport } from "./watch.ts"

// After the app checks the operator's access to this receipt
const watch = await watchReport(jobs, receipt)
if (!(await watch.refresh())) {
  await watch.close()
  throw new Error("Could not match the saved report")
}
```

Give the authorized operator `watch.directory` locally. Launch a dedicated Kilo session with only that directory in the watch setting, for example in a separate terminal without the application's environment or keys.

```sh
KILO_REPORT_WATCH="/absolute/path/from/the/app" kilo
```

Use one session per report. Call `await watch.refresh()` on the app's normal polling schedule while access remains authorized. A refresh reads only the saved run and returns false on a failed or mismatched lookup. File errors throw. Call `await watch.close()` when access ends, polling fails or the session ends. This aborts a pending lookup and removes the snapshot.

- Snapshots age out after 60 seconds. Ask the app to refresh if a snapshot is stale or missing. Kilo does no background polling.
- The app matches the run, job and version. It exports only the observation time, a known status and, on success, the expiry of the one matching file. No inputs, IDs, names, service messages or report contents are included.
- A successful run with missing, ambiguous or expired file metadata requires an application check. Verify current access and file integrity before reporting delivery. Never resubmit based on this tool alone.

The private temporary directory is for local use by one operator. Anyone controlling the same OS account could change its contents. A process crash can leave a stale snapshot. Keep the watch setting out of shared shell profiles.

## Offline check

From this directory, install the test dependency and run the synthetic SDK test. It replaces HTTP with fixtures. No model, account or service key is needed.

```sh
npm install --ignore-scripts --no-package-lock --no-audit --no-fund
node --test watch.test.mjs
```

The Kilo server entry point itself uses only built-in modules. It needs no dependency installation.
