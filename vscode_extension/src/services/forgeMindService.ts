import { execFile, ExecFileException } from 'child_process';

export interface ForgeMindSettings {
  getCliPath(): string;
  getDefaultTokenBudget(): number;
  getDefaultAgent(): string;
}

export interface CliResult {
  ok: boolean;
  stdout: string;
  stderr: string;
  unavailable?: boolean;
  errorMessage?: string;
  exitCode?: number;
}

export interface MemorySummary {
  id: string;
  label: string;
  description?: string;
}

export type ContextBundleStatus = 'ok' | 'cli_unavailable' | 'error';

export interface ContextBundleResult {
  status: ContextBundleStatus;
  bundle: Record<string, unknown>;
}

export class ForgeMindService {
  constructor(private readonly settings: ForgeMindSettings) {}

  public getCliPath(): string {
    const configured = this.settings.getCliPath().trim();
    return configured.length > 0 ? configured : 'forgemind';
  }

  public getCliUnavailableMessage(): string {
    return `ForgeMind CLI was not found at "${this.getCliPath()}". Install ForgeMind or set forgemind.cliPath to the correct executable path.`;
  }

  public executeCli(args: string[]): Promise<CliResult> {
    return new Promise((resolve) => {
      execFile(
        this.getCliPath(),
        args,
        { windowsHide: true, maxBuffer: 1024 * 1024 },
        (error: ExecFileException | null, stdout: string | Buffer, stderr: string | Buffer) => {
          const textStdout = typeof stdout === 'string' ? stdout : stdout.toString('utf8');
          const textStderr = typeof stderr === 'string' ? stderr : stderr.toString('utf8');

          if (!error) {
            resolve({ ok: true, stdout: textStdout, stderr: textStderr });
            return;
          }

          const errCode = (error as NodeJS.ErrnoException).code;
          const unavailable = errCode === 'ENOENT';
          const exitCode = typeof errCode === 'number' ? errCode : undefined;

          resolve({
            ok: false,
            stdout: textStdout,
            stderr: textStderr,
            unavailable,
            errorMessage: error.message,
            exitCode
          });
        }
      );
    });
  }

  public static parseMemoryList(rawOutput: string): MemorySummary[] {
    const lines = rawOutput
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => line.length > 0);

    return lines.map((line, index) => ({
      id: `memory-${index}`,
      label: line.length > 90 ? `${line.slice(0, 87)}...` : line
    }));
  }

  public buildContextArgs(task: string, agent?: string, tokenBudget?: number): string[] {
    const selectedAgent = agent ?? this.settings.getDefaultAgent();
    const selectedBudget = tokenBudget ?? this.settings.getDefaultTokenBudget();

    return [
      'context',
      '--task',
      task,
      '--agent',
      selectedAgent,
      '--max-tokens',
      String(selectedBudget)
    ];
  }

  public async generateContextBundle(task: string, agent?: string, tokenBudget?: number): Promise<ContextBundleResult> {
    const selectedAgent = agent ?? this.settings.getDefaultAgent();
    const selectedBudget = tokenBudget ?? this.settings.getDefaultTokenBudget();
    const cliResult = await this.executeCli(this.buildContextArgs(task, selectedAgent, selectedBudget));

    if (!cliResult.ok) {
      if (cliResult.unavailable) {
        return {
          status: 'cli_unavailable',
          bundle: {
            status: 'cli_unavailable',
            message: this.getCliUnavailableMessage(),
            task,
            agent: selectedAgent,
            maxTokens: selectedBudget,
            generatedAt: new Date().toISOString()
          }
        };
      }

      return {
        status: 'error',
        bundle: {
          status: 'cli_error',
          message: 'ForgeMind CLI returned an error while generating context.',
          stderr: cliResult.stderr,
          task,
          agent: selectedAgent,
          maxTokens: selectedBudget,
          generatedAt: new Date().toISOString()
        }
      };
    }

    let payload: unknown;
    try {
      payload = JSON.parse(cliResult.stdout);
    } catch {
      payload = { raw: cliResult.stdout.trim() };
    }

    return {
      status: 'ok',
      bundle: {
        task,
        agent: selectedAgent,
        maxTokens: selectedBudget,
        generatedAt: new Date().toISOString(),
        payload
      }
    };
  }
}
