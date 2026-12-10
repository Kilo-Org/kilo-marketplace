import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import { test } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";
import matter from "gray-matter";

test("applies local.patch with inherited Git context and preserves the skill when a hunk fails", (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "marketplace update "));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const marketplace = path.join(root, "marketplace");
  const caller = path.join(root, "caller");
  const callerGitDir = path.join(caller, ".git");
  const callerConfigFile = path.join(callerGitDir, "config");
  const callerIndex = path.join(callerGitDir, "caller-index");
  const repository = path.join(root, "upstream");
  const upstream = `${repository}.git`;
  const sourceUrl = pathToFileURL(path.join(root, "upstream-alias")).href;
  const globalConfig = path.join(root, "gitconfig");
  fs.writeFileSync(globalConfig, `[url "${pathToFileURL(repository).href}"]\n\tinsteadOf = ${sourceUrl}\n`);
  const env = {
    ...Object.fromEntries(
      Object.entries(process.env).filter(([name]) => !name.toUpperCase().startsWith("GIT_")),
    ),
    GIT_CONFIG_GLOBAL: globalConfig,
    GIT_CONFIG_NOSYSTEM: "1",
    GIT_ALLOW_PROTOCOL: "file",
  };
  const git = (cwd: string, args: string[]) =>
    execFileSync("git", args, { cwd, env, encoding: "utf-8" }).trim();

  git(root, ["init", "-q", marketplace]);
  git(root, ["init", "-q", caller]);
  git(root, ["init", "-q", upstream]);
  const callerConfig = fs.readFileSync(callerConfigFile, "utf-8");
  const upstreamSkill = path.join(upstream, "skills", "example");
  fs.mkdirSync(upstreamSkill, { recursive: true });
  const body = "\n# Example\n\nUse the current guide.\n";
  const frontmatter = { name: "example", description: "An example workflow." };
  fs.writeFileSync(path.join(upstreamSkill, "SKILL.md"), matter.stringify(body, frontmatter));
  git(upstream, ["add", "skills/example/SKILL.md"]);
  git(upstream, [
    "-c", "user.name=Fixture", "-c", "user.email=fixture@example.com",
    "commit", "-qm", "Add example skill",
  ]);
  const commit = git(upstream, ["rev-parse", "HEAD"]);

  const bin = path.join(marketplace, "bin");
  const localSkill = path.join(marketplace, "skills", "example");
  fs.mkdirSync(bin);
  fs.mkdirSync(localSkill, { recursive: true });
  const updater = path.join(bin, "update-skills.ts");
  fs.copyFileSync(new URL("./update-skills.ts", import.meta.url), updater);
  fs.writeFileSync(path.join(bin, "package.json"), '{"type":"module"}\n');
  const deps = fileURLToPath(new URL("./node_modules/", import.meta.url));
  fs.symlinkSync(deps, path.join(bin, "node_modules"), "junction");

  const skill = path.join(localSkill, "SKILL.md");
  fs.writeFileSync(skill, matter.stringify(body, {
    ...frontmatter,
    metadata: {
      source: {
        repository: sourceUrl,
        path: "skills/example",
        commit,
      },
    },
  }));
  const patch = path.join(localSkill, "local.patch");
  const localPatch = [
    "diff --git a/example/SKILL.md b/example/SKILL.md",
    "--- a/example/SKILL.md",
    "+++ b/example/SKILL.md",
    "@@ -9 +9 @@",
    "-Use the current guide.",
    "+Use the revised guide.",
    "",
  ].join("\n");
  const tsx = path.join(deps, "tsx", "dist", "cli.mjs");
  const update = () =>
    spawnSync(process.execPath, [tsx, updater, "example"], {
      cwd: marketplace,
      env: {
        ...env,
        GIT_DIR: callerGitDir,
        GIT_WORK_TREE: caller,
        GIT_INDEX_FILE: callerIndex,
        GIT_PREFIX: "nested/",
      },
      encoding: "utf-8",
    });

  fs.writeFileSync(patch, localPatch);
  const applied = update();
  assert.equal(fs.readFileSync(callerConfigFile, "utf-8"), callerConfig);
  assert.equal(applied.status, 0, applied.stderr);
  assert.match(applied.stdout, /example \(patch applied\)/);
  const updated = fs.readFileSync(skill, "utf-8");
  assert.equal(matter(updated).content, body.replace("current", "revised"));
  assert.equal(fs.readFileSync(patch, "utf-8"), localPatch);

  const incompatible = localPatch.replace("current", "missing");
  fs.writeFileSync(patch, incompatible);
  const rejected = update();
  assert.equal(rejected.status, 1, rejected.stdout);
  assert.match(rejected.stderr, /local\.patch failed to apply cleanly/);
  assert.equal(fs.readFileSync(skill, "utf-8"), updated);
  assert.equal(fs.readFileSync(patch, "utf-8"), incompatible);
  assert.deepEqual(fs.readdirSync(path.dirname(localSkill)), ["example"]);
  assert.equal(fs.readFileSync(callerConfigFile, "utf-8"), callerConfig);
  assert.equal(fs.existsSync(path.join(callerGitDir, "FETCH_HEAD")), false);
  assert.equal(fs.existsSync(callerIndex), false);
});
