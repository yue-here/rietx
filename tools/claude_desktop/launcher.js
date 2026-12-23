#!/usr/bin/env node
/* The rietx add-on's launcher (WP-2404), run by the Node inside Claude Desktop.
 *
 * It speaks the Model Context Protocol over stdio, in both of its eras: the
 * `initialize` handshake of 2025-11-25 and earlier, and the stateless requests of
 * 2026-07-28.  It does no work of its own.  A tool call goes to the Python that
 * runs the open rietx window, started on `rietx.gui.addon`, one JSON object a line.
 *
 * How that Python is found: `rietx gui` keeps one record per window in the state
 * folder, and the record names its interpreter.  So nothing is asked at install.
 * `bundle.json` beside this file is written by build.py from rietx's own code.
 */
"use strict";
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const BUNDLE = JSON.parse(fs.readFileSync(path.join(__dirname, "bundle.json"), "utf8"));
const MODERN = ["2026-07-28"];
const LEGACY = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
const META = "io.modelcontextprotocol/";
const CACHE = { ttlMs: 3600000, cacheScope: "public" };

const log = (text) => process.stderr.write(`${text}\n`);
/** Each line of `stream`, split at \n alone: `readline` also splits at U+2028,
 * which JSON leaves as it is inside a string. */
function eachLine(stream, take) {
  let rest = "";
  stream.setEncoding("utf8");
  stream.on("data", (text) => {
    const lines = (rest + text).split("\n");
    rest = lines.pop();
    lines.forEach(take);
  });
}
const says = (text) => ({ content: [{ type: "text", text }], isError: true });

// ---- the open windows -----------------------------------------------------
const stateDir = () => process.env[BUNDLE.stateDirEnv] || path.join(os.homedir(), BUNDLE.stateDir);

function alive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch (e) {
    return e.code === "EPERM"; // somebody else's process, so a process
  }
}

/** The records of windows still running: this computer's first, then the newest.
 * A home folder can be shared, and a computer can change its name, so another
 * name's record counts only where its Python is here too. */
function windows() {
  const folder = path.join(stateDir(), BUNDLE.serversDir);
  let names = [];
  try {
    names = fs.readdirSync(folder).filter((n) => n.endsWith(".json"));
  } catch {
    return []; // no window was ever opened here
  }
  const found = [];
  for (const name of names) {
    try {
      const file = path.join(folder, name);
      const record = JSON.parse(fs.readFileSync(file, "utf8"));
      if (Number.isInteger(record.pid) && alive(record.pid)) {
        const here = record.host === undefined || record.host === os.hostname();
        if (here || (record.python && fs.existsSync(record.python))) {
          found.push({ here, python: record.python, at: fs.statSync(file).mtimeMs });
        }
      }
    } catch {
      // half-written, or gone since the listing: another call finds it
    }
  }
  return found.sort((a, b) => b.here - a.here || b.at - a.at);
}

// ---- rietx's own Python ---------------------------------------------------
let child = null; // { process, python, waiting: Map(id -> resolve), stderr }
let nextId = 1;

function start(python) {
  // -P: a file in the working folder cannot stand in for a module
  const proc = spawn(python, ["-P", "-m", BUNDLE.module], {
    stdio: ["pipe", "pipe", "pipe"],
    cwd: os.homedir(),
    windowsHide: true,
    env: { ...process.env, PYTHONUTF8: "1", [BUNDLE.stateDirEnv]: stateDir() },
  });
  const mine = { process: proc, python, waiting: new Map(), stderr: "" };
  const end = (why) => {
    if (child === mine) child = null;
    for (const done of mine.waiting.values()) done(says(why()));
    mine.waiting.clear();
  };
  proc.on("error", (e) => end(() => `The Python that runs rietx could not be started ` +
    `(${python}: ${e.code || e.message}). If rietx was moved or removed, install it again, ` +
    "then open the project again."));
  proc.stderr.setEncoding("utf8");
  proc.stderr.on("data", (text) => {
    mine.stderr = (mine.stderr + text).slice(-4000);
    process.stderr.write(text);
  });
  proc.on("close", (code) => end(() => (/No module named/.test(mine.stderr)
    ? BUNDLE.tooOld
    : `rietx's Python stopped before it answered (exit ${code}): ` +
      `${mine.stderr.trim().split("\n").pop() || "it said nothing"}. ` +
      "The person's project has not changed. Try once more.")));
  proc.stdin.on("error", () => {}); // `close` tells the caller
  eachLine(proc.stdout, (line) => {
    let id, answer;
    try {
      ({ id, ...answer } = JSON.parse(line));
    } catch {
      log(line); // printed while Python started, before the module took stdout
      return;
    }
    const done = mine.waiting.get(id);
    mine.waiting.delete(id);
    if (done) done(answer);
  });
  return mine;
}

function call(tool, args) {
  const open = windows();
  // the tries of every window are the child's, so it stays while one uses its Python
  if (child && !open.some((w) => w.python === child.python)) {
    child.process.kill();
    child = null;
  }
  if (!child) {
    if (!open.length) return Promise.resolve(says(BUNDLE.noWindow));
    const window = open.find((w) => typeof w.python === "string" && w.python);
    if (!window) return Promise.resolve(says(BUNDLE.tooOld));
    child = start(window.python);
  }
  const to = child;
  return new Promise((resolve) => {
    const id = nextId++;
    to.waiting.set(id, resolve);
    to.process.stdin.write(`${JSON.stringify({ id, tool, arguments: args })}\n`);
  });
}

// ---- the protocol ---------------------------------------------------------
const cancelled = new Set();
const refuse = (code, message, data) => Object.assign(new Error(message), { code, data });
const me = { name: BUNDLE.name, title: BUNDLE.title, version: BUNDLE.version };

async function answer(method, params) {
  const meta = params._meta ?? {};
  const version = meta[`${META}protocolVersion`];
  const modern = version !== undefined || method === "server/discover";
  if (modern) {
    if (version === undefined || typeof meta[`${META}clientCapabilities`] !== "object") {
      throw refuse(-32602, "_meta needs protocolVersion and clientCapabilities");
    }
    if (!MODERN.includes(version)) {
      throw refuse(-32022, "Unsupported protocol version",
        { supported: [...MODERN, ...LEGACY], requested: version });
    }
  }
  const complete = (result) => (modern
    ? { resultType: "complete", ...result, _meta: { [`${META}serverInfo`]: me } }
    : result);
  switch (method) {
    case "server/discover":
      return complete({ supportedVersions: MODERN, capabilities: { tools: {} },
        instructions: BUNDLE.instructions, ...CACHE });
    case "initialize":
      return { protocolVersion: LEGACY.includes(params.protocolVersion)
        ? params.protocolVersion : LEGACY[0],
      capabilities: { tools: {} }, serverInfo: me, instructions: BUNDLE.instructions };
    case "ping":
      return complete({});
    case "tools/list":
      return complete({ tools: BUNDLE.tools, ...(modern ? CACHE : {}) });
    case "tools/call":
      if (!BUNDLE.tools.some((t) => t.name === params.name)) {
        throw refuse(-32602, `Unknown tool: ${params.name}`);
      }
      return complete(await call(params.name, params.arguments ?? {}));
    default:
      throw refuse(-32601, `Method not found: ${method}`);
  }
}

const send = (message) => process.stdout.write(`${JSON.stringify({ jsonrpc: "2.0", ...message })}\n`);

eachLine(process.stdin, (line) => {
  if (!line.trim()) return;
  let message;
  try {
    message = JSON.parse(line);
  } catch {
    send({ id: null, error: { code: -32700, message: "Parse error" } });
    return;
  }
  const { id, method, params } = message ?? {};
  if (id === undefined || id === null) {
    if (method === "notifications/cancelled") cancelled.add(params?.requestId);
    return;
  }
  if (typeof method !== "string") {
    send({ id, error: { code: -32600, message: "Invalid request" } });
    return;
  }
  // a cancelled request gets no answer; a fit it started goes on in its copy
  const reply = (body) => (cancelled.delete(id) ? undefined : send({ id, ...body }));
  answer(method, params ?? {}).then((result) => reply({ result }), (e) => {
    if (e.code === undefined) log(e.stack);
    reply({ error: { code: Number.isInteger(e.code) ? e.code : -32603, message: e.message,
      ...(e.data ? { data: e.data } : {}) } });
  });
});
process.stdin.on("end", () => {
  if (child) child.process.kill();
  process.exit(0);
});
