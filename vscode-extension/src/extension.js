// The Azurath VS Code extension: the game in a side panel, next to your code.
"use strict";

const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const vscode = require("vscode");
const { GameClient } = require("./client");
const { problemsFrom } = require("./diagnostics");

/** @type {GameProvider | undefined} */
let provider;

function activate(context) {
  provider = new GameProvider(context);
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider("azurath.game", provider, {
      webviewOptions: { retainContextWhenHidden: true },
    }),
    vscode.commands.registerCommand("azurath.check", () => provider.run("check")),
    vscode.commands.registerCommand("azurath.hint", () => provider.run("hint")),
    vscode.commands.registerCommand("azurath.run", async () => {
      const line = await vscode.window.showInputBox({ prompt: "Game command", placeHolder: "look" });
      if (line) provider.run(line);
    }),
    vscode.commands.registerCommand("azurath.restart", () => provider.restart()),
    vscode.workspace.onDidSaveTextDocument((doc) => provider.onSave(doc)),
    provider
  );
}

function deactivate() {
  provider?.dispose();
}

class GameProvider {
  constructor(context) {
    this.context = context;
    this.view = undefined;
    this.client = undefined;
    this.starting = undefined; // the start in progress, shared by everyone who waits for it
    this.generation = 0; // bumped by Restart, so replies from the old game are ignored
    this.busy = false;
    this.checkAfter = false; // a save asked for a check while a command was running
    this.diagnostics = vscode.languages.createDiagnosticCollection("azurath");
    this.status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 50);
    this.status.command = "azurath.check";
    this.status.text = "$(shield) Azurath";
    this.status.tooltip = "Check your quest (Ctrl+Alt+C)";
    this.status.show();
    this.saveTimer = undefined;
  }

  // --- the panel -------------------------------------------------------------------

  resolveWebviewView(view) {
    this.view = view;
    const media = vscode.Uri.joinPath(this.context.extensionUri, "media");
    view.webview.options = { enableScripts: true, localResourceRoots: [media] };
    view.webview.html = this.html(view.webview, media);
    view.webview.onDidReceiveMessage((msg) => {
      if (msg.type === "run") this.run(msg.line);
      else if (msg.type === "ready") this.ensureStarted();
    });
  }

  html(webview, media) {
    const nonce = crypto.randomBytes(16).toString("base64");
    const css = webview.asWebviewUri(vscode.Uri.joinPath(media, "panel.css"));
    const js = webview.asWebviewUri(vscode.Uri.joinPath(media, "panel.js"));
    return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource} 'unsafe-inline'; script-src 'nonce-${nonce}';">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="stylesheet" href="${css}">
<title>Azurath</title>
</head>
<body>
  <header id="status">Starting the game…</header>
  <section id="room"></section>
  <section id="quest"></section>
  <nav id="exits"></nav>
  <nav id="actions">
    <button data-run="look">Look</button><button data-run="read">Read</button>
    <button data-run="talk">Talk</button><button data-run="hint">Hint</button>
    <button data-run="scaffold">Scaffold</button><button data-run="check" class="primary">Check</button>
  </nav>
  <details id="map-box"><summary>Map</summary><ol id="map"></ol></details>
  <section id="log" aria-live="polite"></section>
  <form id="prompt"><input id="line" placeholder="Type a command (help, look, read…)" autocomplete="off"></form>
  <script nonce="${nonce}" src="${js}"></script>
</body>
</html>`;
  }

  post(message) {
    this.view?.webview.postMessage(message);
  }

  // --- the game ----------------------------------------------------------------------

  folder() {
    return vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  }

  /** Start the game once; anyone calling while it starts waits for the same start. */
  ensureStarted() {
    if (!this.starting) {
      const generation = this.generation;
      this.starting = this.startGame(generation).then((ok) => {
        if (!ok && generation === this.generation) this.starting = undefined; // can try again
        return ok;
      });
    }
    return this.starting;
  }

  async startGame(generation) {
    const folder = this.folder();
    if (!folder) {
      this.post({ type: "fatal", text: "Open your project folder first (File → Open Folder)." });
      return false;
    }
    // A folder without a saved game: the game would create its files here and commit
    // EVERYTHING in the folder, so ask first (the game itself defaults to "no" when the
    // folder isn't empty).
    const answersFor = {};
    if (!fs.existsSync(path.join(folder, ".azurath", "save.json"))) {
      const existing = fs.readdirSync(folder).filter((name) => name !== ".azurath");
      const detail = existing.length
        ? `This folder already has ${existing.length} thing(s) in it (${existing.slice(0, 3).join(", ")}${existing.length > 3 ? "…" : ""}). ` +
          "Azurath will add its own files and save everything in the folder in a git commit. " +
          "If you're not sure, open an empty folder instead (File → Open Folder)."
        : "Azurath will create its files in this empty folder and start a git repository.";
      const start = "Start a game here";
      const choice = await vscode.window.showWarningMessage(
        `Start a new Azurath game in "${path.basename(folder)}"?`,
        { modal: true, detail },
        start
      );
      if (choice !== start) {
        this.post({
          type: "fatal",
          text: "No game started. Open an empty folder for a new game, or a folder with a saved game, then press Restart.",
        });
        return false;
      }
      answersFor["Create it now?"] = "y";
    }
    const config = vscode.workspace.getConfiguration("azurath");
    const args = ["--workspace", folder];
    if (config.get("dungeon")) args.push("--dungeon", config.get("dungeon"));
    args.push("--width", "56"); // Rich draws panels this wide; the log scrolls sideways if needed
    if (generation !== this.generation) return false; // restarted while the dialog was open
    const client = new GameClient(config.get("command"), { cwd: folder, args });
    this.client = client;
    try {
      await client.ready;
    } catch (err) {
      if (this.client === client) this.client = undefined;
      this.post({
        type: "fatal",
        text:
          `Couldn't start the game: ${err.message}\n` +
          "Check the azurath.command setting (it must run `python -m azurath.session`).",
      });
      return false;
    }
    if (generation !== this.generation) return false;
    return this.send({ type: "start", answers_for: answersFor }, "start");
  }

  async run(line) {
    if (!(await this.ensureStarted())) return;
    if (!this.client || this.busy) return;
    await this.send({ type: "run", line }, line);
  }

  /** Send one request to the current game; false if it failed or the game was replaced. */
  async send(request, label) {
    const client = this.client;
    const generation = this.generation;
    this.busy = true;
    this.post({ type: "busy", line: label });
    try {
      const reply = await client.request(request);
      if (generation !== this.generation) return false; // a reply from before Restart
      this.show(reply);
      return !reply.result.quit;
    } catch (err) {
      if (generation !== this.generation) return false; // the old game, stopped by Restart
      this.post({ type: "fatal", text: err.message });
      client.dispose();
      if (this.client === client) this.client = undefined;
      this.starting = undefined;
      return false;
    } finally {
      if (generation === this.generation) {
        this.busy = false;
        if (this.checkAfter) {
          this.checkAfter = false;
          setTimeout(() => this.run("check"), 0);
        }
      }
    }
  }

  show(reply) {
    const { result, snapshot } = reply;
    this.post({ type: "result", result, snapshot });
    for (const rel of result.opened || []) this.open(snapshot.workspace, rel);
    if (snapshot.last_check) this.markProblems(snapshot);
    const done = snapshot.map.filter((r) => r.status === "complete").length;
    this.status.text = `$(shield) ${snapshot.quest_done ? "$(pass-filled)" : "$(circle-large-outline)"} ${snapshot.room_name} · ${done}/${snapshot.map.length}`;
    if (result.quit) {
      this.client?.dispose();
      this.client = undefined;
      this.starting = undefined;
    }
  }

  async open(workspace, rel) {
    const uri = rel ? vscode.Uri.file(path.join(workspace, rel)) : vscode.Uri.file(workspace);
    if (!rel) {
      vscode.commands.executeCommand("revealInExplorer", uri);
      return;
    }
    const doc = await vscode.workspace.openTextDocument(uri);
    await vscode.window.showTextDocument(doc, { viewColumn: vscode.ViewColumn.One, preview: false });
  }

  markProblems(snapshot) {
    this.diagnostics.clear();
    const byFile = new Map();
    for (const p of problemsFrom(snapshot.last_check)) {
      const uri = vscode.Uri.file(path.join(snapshot.workspace, p.file));
      const line = Math.max(0, p.line - 1);
      const diag = new vscode.Diagnostic(
        new vscode.Range(line, 0, line, Number.MAX_SAFE_INTEGER),
        p.message,
        p.severity === "error" ? vscode.DiagnosticSeverity.Error : vscode.DiagnosticSeverity.Warning
      );
      diag.source = "Azurath";
      const list = byFile.get(uri.toString()) || [uri, []];
      list[1].push(diag);
      byFile.set(uri.toString(), list);
    }
    for (const [uri, diags] of byFile.values()) this.diagnostics.set(uri, diags);
  }

  onSave(doc) {
    const folder = this.folder();
    const config = vscode.workspace.getConfiguration("azurath");
    if (!this.client || !folder || !config.get("checkOnSave")) return;
    if (!doc.uri.fsPath.startsWith(folder)) return;
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => {
      // One check for "Save All". If a command is running, check when it's done.
      if (this.busy) this.checkAfter = true;
      else this.run("check");
    }, 400);
  }

  restart() {
    this.generation += 1;
    this.client?.dispose();
    this.client = undefined;
    this.starting = undefined;
    this.busy = false;
    this.checkAfter = false;
    this.diagnostics.clear();
    this.post({ type: "clear" });
    this.ensureStarted();
  }

  dispose() {
    this.client?.dispose();
    this.diagnostics.dispose();
    this.status.dispose();
  }
}

module.exports = { activate, deactivate };
