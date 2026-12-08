"use strict";
// Starts the real game (`python -m azurath.session`) and plays a few commands.
// AZURATH_SESSION_CMD is a JSON array; the default suits a checkout of this repo.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { GameClient } = require("../src/client");

const repo = path.resolve(__dirname, "..", "..");
const command = JSON.parse(
  process.env.AZURATH_SESSION_CMD || '["uv", "run", "--project", ' + JSON.stringify(repo) + ', "python", "-m", "azurath.session"]'
);

test("the client plays the game over JSON lines", { timeout: 120000 }, async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "azurath-vscode-"));
  const gitconfig = path.join(tmp, "gitconfig");
  fs.writeFileSync(gitconfig, "[user]\n\tname = Ada Lovelace\n\temail = ada@example.com\n");
  const client = new GameClient(command, {
    cwd: tmp,
    args: ["--workspace", path.join(tmp, "proj"), "--dungeon", "pythonwood", "--width", "60"],
    env: { GIT_CONFIG_GLOBAL: gitconfig, GIT_CONFIG_NOSYSTEM: "1" },
  });
  try {
    const ready = await client.ready;
    assert.equal(ready.protocol, 1);

    const start = await client.request({ type: "start", answers_for: { "Create it now?": "y" } });
    assert.equal(start.snapshot.dungeon, "pythonwood");
    assert.ok(start.result.html.includes(start.snapshot.room_name));

    await client.run("scaffold");
    const quest = start.snapshot.quest;
    assert.ok(quest);

    const check = await client.run("check");
    assert.equal(check.snapshot.check_passed, false);
    assert.ok(check.snapshot.last_check.length > 0);

    const edit = await client.run("edit " + Object.keys({ "hello.py": 1 })[0]);
    assert.deepEqual(edit.result.opened, ["hello.py"]);

    await assert.rejects(client.request({ type: "nonsense" }), /unknown message type/);
  } finally {
    client.dispose();
  }
});

test("the game won't take over a folder with files in it unless asked", { timeout: 120000 }, async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "azurath-vscode-"));
  const gitconfig = path.join(tmp, "gitconfig");
  fs.writeFileSync(gitconfig, "[user]\n\tname = Ada Lovelace\n\temail = ada@example.com\n");
  const proj = path.join(tmp, "proj");
  fs.mkdirSync(proj);
  fs.writeFileSync(path.join(proj, "homework.txt"), "not a game file\n");
  const client = new GameClient(command, {
    cwd: tmp,
    args: ["--workspace", proj, "--dungeon", "pythonwood"],
    env: { GIT_CONFIG_GLOBAL: gitconfig, GIT_CONFIG_NOSYSTEM: "1" },
  });
  try {
    const reply = await client.start(); // no answers: the default for a non-empty folder is no
    assert.equal(reply.result.quit, true);
    assert.ok(!fs.existsSync(path.join(proj, ".git")));
  } finally {
    client.dispose();
  }
});

test("a game that stops listening is an error, not a crash", { timeout: 20000 }, async () => {
  // A stand-in game: says it's ready, closes its input, and keeps running a while.
  const fake = [
    process.execPath,
    "-e",
    'console.log(JSON.stringify({type:"ready",protocol:1}));process.stdin.destroy();setTimeout(()=>{},3000)',
  ];
  const client = new GameClient(fake);
  try {
    await client.ready;
    await new Promise((resolve) => setTimeout(resolve, 200));
    const big = "x".repeat(1 << 20); // more than the pipe holds, so the write really fails
    await assert.rejects(client.run(big));
  } finally {
    client.dispose();
  }
});

test("dispose stops what the game started", { timeout: 20000, skip: process.platform === "win32" }, async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "azurath-dispose-"));
  const late = path.join(tmp, "late.txt");
  // A stand-in for `uv run python -m azurath.session`: a wrapper with a child of its own.
  const child = `setTimeout(()=>require("fs").writeFileSync(${JSON.stringify(late)},"x"),2000)`;
  const wrapper = `require("child_process").spawn(process.execPath,["-e",${JSON.stringify(child)}],{stdio:"ignore"});console.log(JSON.stringify({type:"ready",protocol:1}));setInterval(()=>{},1000)`;
  const client = new GameClient([process.execPath, "-e", wrapper]);
  await client.ready;
  client.dispose();
  await new Promise((resolve) => setTimeout(resolve, 3500));
  assert.equal(fs.existsSync(late), false);
});
