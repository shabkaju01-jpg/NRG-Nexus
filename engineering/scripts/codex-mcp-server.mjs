#!/usr/bin/env node
/**
 * codex-mcp-server.mjs
 * A minimal stdio MCP server exposing Codex CLI as tools for Kiro.
 *
 * Tools:
 *   codex_exec    — run `codex exec` with a prompt in the NRG-Nexus repo
 *   codex_review  — run `codex review` against the repo
 *   codex_status  — report CLI version and login state
 *
 * Protocol: Model Context Protocol over stdio (JSON-RPC 2.0).
 */
import { spawn } from "node:child_process";

const REPO_ROOT = "J:\\Android\\GenAI\\ShabKaju\\NRG-Nexus";

const TOOLS = [
  {
    name: "codex_exec",
    description:
      "Delegate an implementation task to Codex. Runs `codex exec` non-interactively in the NRG-Nexus repo with workspace-write sandbox. Returns Codex's final message. Codex does not commit or push.",
    inputSchema: {
      type: "object",
      properties: {
        prompt: { type: "string", description: "Full task prompt for Codex, including spec content and rules." },
        sandbox: { type: "string", enum: ["read-only", "workspace-write", "danger-full-access"], description: "Codex sandbox mode. Default workspace-write." }
      },
      required: ["prompt"]
    }
  },
  {
    name: "codex_review",
    description: "Run a Codex code review against the current repository working tree.",
    inputSchema: {
      type: "object",
      properties: {
        base: { type: "string", description: "Optional base ref to review against." }
      }
    }
  },
  {
    name: "codex_status",
    description: "Report Codex CLI version and login status.",
    inputSchema: { type: "object", properties: {} }
  }
];

function runCodex(args, opts = {}) {
  return new Promise((resolve) => {
    const child = spawn("codex", args, {
      cwd: REPO_ROOT,
      shell: true,
      windowsHide: true,
      env: { ...process.env }
    });
    let out = "";
    let err = "";
    const timeoutMs = opts.timeoutMs ?? 30 * 60 * 1000; // 30 min
    const timer = setTimeout(() => {
      child.kill();
      resolve({ code: 124, out, err: err + "\n[codex-mcp] timed out" });
    }, timeoutMs);

    if (opts.stdin) {
      child.stdin.write(opts.stdin);
      child.stdin.end();
    } else {
      child.stdin.end();
    }
    child.stdout.on("data", (d) => (out += d.toString()));
    child.stderr.on("data", (d) => (err += d.toString()));
    child.on("close", (code) => {
      clearTimeout(timer);
      resolve({ code, out, err });
    });
  });
}

function mkResult(text) {
  return { content: [{ type: "text", text }] };
}

async function handleToolCall(name, args) {
  switch (name) {
    case "codex_exec": {
      const sandbox = args.sandbox ?? "workspace-write";
      const { code, out, err } = await runCodex(
        ["exec", "--cd", REPO_ROOT, "--sandbox", sandbox, "--approve-for-me", "-"],
        { stdin: args.prompt, timeoutMs: 30 * 60 * 1000 }
      );
      const text =
        `exit_code: ${code}\n\n--- codex output (tail) ---\n` +
        out.split(/\r?\n/).slice(-60).join("\n") +
        (err ? `\n--- stderr ---\n${err.slice(-2000)}` : "");
      return mkResult(text);
    }
    case "codex_review": {
      const reviewArgs = ["review", "--cd", REPO_ROOT];
      if (args.base) reviewArgs.push("--base", args.base);
      const { code, out, err } = await runCodex(reviewArgs, { timeoutMs: 15 * 60 * 1000 });
      return mkResult(`exit_code: ${code}\n\n${out}${err ? "\n" + err : ""}`);
    }
    case "codex_status": {
      const v = await runCodex(["--version"], { timeoutMs: 30000 });
      const l = await runCodex(["login", "status"], { timeoutMs: 30000 });
      return mkResult(`${v.out.trim()}\n${l.out.trim()}`);
    }
    default:
      return { content: [{ type: "text", text: `Unknown tool: ${name}` }], isError: true };
  }
}

// ── stdio JSON-RPC loop ─────────────────────────────────────────────────────
let buffer = "";
process.stdin.setEncoding("utf8");

process.stdin.on("data", (chunk) => {
  buffer += chunk;
  let idx;
  while ((idx = buffer.indexOf("\n")) !== -1) {
    const line = buffer.slice(0, idx).trim();
    buffer = buffer.slice(idx + 1);
    if (!line) continue;
    let msg;
    try {
      msg = JSON.parse(line);
    } catch {
      continue;
    }
    handleMessage(msg);
  }
});

async function handleMessage(msg) {
  const { id, method, params } = msg;
  if (method === "initialize") {
    reply(id, {
      protocolVersion: "2024-11-05",
      capabilities: { tools: {} },
      serverInfo: { name: "codex-mcp-server", version: "0.1.0" }
    });
  } else if (method === "notifications/initialized" || method === "initialized") {
    // no response needed
  } else if (method === "ping") {
    reply(id, {});
  } else if (method === "tools/list") {
    reply(id, { tools: TOOLS });
  } else if (method === "tools/call") {
    try {
      const result = await handleToolCall(params.name, params.arguments ?? {});
      reply(id, result);
    } catch (e) {
      reply(id, { content: [{ type: "text", text: `Error: ${e.message}` }], isError: true });
    }
  } else if (method && method.startsWith("resources") || method === "prompts/list") {
    reply(id, { resources: [], prompts: [] });
  } else if (id !== undefined) {
    reply(id, null, { code: -32601, message: `Method not found: ${method}` });
  }
}

function reply(id, result, error) {
  const resp = { jsonrpc: "2.0", id, result, error };
  process.stdout.write(JSON.stringify(resp) + "\n");
}

process.on("uncaughtException", (e) => {
  process.stderr.write(`[codex-mcp] uncaught: ${e.message}\n`);
});
