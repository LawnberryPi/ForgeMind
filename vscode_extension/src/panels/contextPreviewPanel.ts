import * as vscode from 'vscode';

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export class ContextPreviewPanel {
  private static currentPanel: ContextPreviewPanel | undefined;

  public static render(extensionUri: vscode.Uri, bundleText: string): void {
    const existing = ContextPreviewPanel.currentPanel;
    if (existing) {
      existing.update(bundleText);
      existing.panel.reveal(vscode.ViewColumn.Beside);
      return;
    }

    const panel = vscode.window.createWebviewPanel(
      'forgemind.contextPreview',
      'ForgeMind Context Preview',
      vscode.ViewColumn.Beside,
      { enableScripts: true }
    );

    ContextPreviewPanel.currentPanel = new ContextPreviewPanel(panel, extensionUri, bundleText);
  }

  private constructor(
    private readonly panel: vscode.WebviewPanel,
    private readonly extensionUri: vscode.Uri,
    bundleText: string
  ) {
    this.update(bundleText);

    this.panel.onDidDispose(() => {
      ContextPreviewPanel.currentPanel = undefined;
    });

    this.panel.webview.onDidReceiveMessage(async (message: { type?: string }) => {
      if (message.type === 'copy') {
        await vscode.commands.executeCommand('forgemind.copyContextBundle');
      }
    });
  }

  private update(bundleText: string): void {
    const safe = escapeHtml(bundleText);

    this.panel.webview.html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ForgeMind Context Preview</title>
  <style>
    body {
      font-family: var(--vscode-font-family);
      color: var(--vscode-foreground);
      background: var(--vscode-editor-background);
      margin: 12px;
    }
    button {
      border: none;
      padding: 6px 10px;
      cursor: pointer;
      color: var(--vscode-button-foreground);
      background: var(--vscode-button-background);
    }
    pre {
      margin-top: 12px;
      padding: 12px;
      white-space: pre-wrap;
      word-break: break-word;
      background: var(--vscode-editor-inactiveSelectionBackground);
      border-radius: 6px;
    }
  </style>
</head>
<body>
  <button id="copy-button">Copy JSON</button>
  <pre>${safe}</pre>
  <script>
    const vscode = acquireVsCodeApi();
    const copyButton = document.getElementById('copy-button');
    copyButton?.addEventListener('click', () => {
      vscode.postMessage({ type: 'copy' });
    });
  </script>
</body>
</html>`;
  }
}
