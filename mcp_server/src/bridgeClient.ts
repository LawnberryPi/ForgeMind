import { ChildProcessWithoutNullStreams, spawn } from "node:child_process";
import path from "node:path";

type JsonObject = Record<string, unknown>;

export type BridgeSuccess = {
  id: string;
  ok: true;
  result: JsonObject;
};

export type BridgeFailure = {
  id: string;
  ok: false;
  error: {
    code: string;
    message: string;
  };
};

type BridgeResponse = BridgeSuccess | BridgeFailure;

type Pending = {
  resolve: (value: JsonObject) => void;
  reject: (reason?: unknown) => void;
};

export class BridgeProcessError extends Error {
  public readonly code: string;

  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

export interface BridgeClient {
  invoke(tool: string, args: JsonObject): Promise<JsonObject>;
  close(): Promise<void>;
}

export class PythonBridgeClient implements BridgeClient {
  private process?: ChildProcessWithoutNullStreams;
  private readonly pending = new Map<string, Pending>();
  private readonly pythonExec: string;
  private readonly workspaceRoot: string;
  private requestCounter = 0;
  private stdoutBuffer = "";

  constructor(options?: { pythonExec?: string; workspaceRoot?: string }) {
    this.pythonExec = options?.pythonExec ?? process.env.FORGEMIND_PYTHON ?? "python";
    this.workspaceRoot = options?.workspaceRoot ?? path.resolve(__dirname, "..", "..", "..");
  }

  async invoke(tool: string, args: JsonObject): Promise<JsonObject> {
    this.ensureProcess();

    const id = `req-${++this.requestCounter}`;
    const payload = JSON.stringify({ id, tool, arguments: args });

    return new Promise<JsonObject>((resolve, reject) => {
      this.pending.set(id, { resolve, reject });

      try {
        this.process!.stdin.write(`${payload}\n`);
      } catch (error) {
        this.pending.delete(id);
        reject(error);
      }
    });
  }

  async close(): Promise<void> {
    const proc = this.process;
    if (!proc) {
      return;
    }

    this.process = undefined;

    await new Promise<void>((resolve) => {
      proc.once("close", () => resolve());
      proc.stdin.end();
    });
  }

  private ensureProcess(): void {
    if (this.process) {
      return;
    }

    const proc = spawn(
      this.pythonExec,
      ["-m", "forgemind_core.mcp_bridge", "--mode", "loop"],
      {
        cwd: this.workspaceRoot,
        stdio: ["pipe", "pipe", "pipe"],
      }
    );

    proc.stdout.setEncoding("utf-8");
    proc.stdout.on("data", (chunk: string) => this.handleStdout(chunk));

    proc.stderr.setEncoding("utf-8");
    proc.stderr.on("data", (chunk: string) => {
      // Keep bridge stderr visible without polluting protocol stream.
      process.stderr.write(`[forgemind-bridge] ${chunk}`);
    });

    proc.on("error", (error) => {
      this.rejectAllPending(new BridgeProcessError("PROCESS_ERROR", String(error)));
      this.process = undefined;
    });

    proc.on("close", (code) => {
      const message = `Python bridge exited with code ${code ?? "unknown"}`;
      this.rejectAllPending(new BridgeProcessError("PROCESS_EXIT", message));
      this.process = undefined;
    });

    this.process = proc;
  }

  private handleStdout(chunk: string): void {
    this.stdoutBuffer += chunk;

    while (true) {
      const newlineIndex = this.stdoutBuffer.indexOf("\n");
      if (newlineIndex < 0) {
        return;
      }

      const rawLine = this.stdoutBuffer.slice(0, newlineIndex).trim();
      this.stdoutBuffer = this.stdoutBuffer.slice(newlineIndex + 1);

      if (!rawLine) {
        continue;
      }

      let response: BridgeResponse;
      try {
        response = JSON.parse(rawLine) as BridgeResponse;
      } catch {
        this.rejectAllPending(new BridgeProcessError("INVALID_JSON", `Invalid bridge JSON: ${rawLine}`));
        continue;
      }

      const pending = this.pending.get(response.id);
      if (!pending) {
        continue;
      }

      this.pending.delete(response.id);

      if (response.ok) {
        pending.resolve(response.result);
      } else {
        pending.reject(new BridgeProcessError(response.error.code, response.error.message));
      }
    }
  }

  private rejectAllPending(error: Error): void {
    for (const [, pending] of this.pending.entries()) {
      pending.reject(error);
    }
    this.pending.clear();
  }
}
