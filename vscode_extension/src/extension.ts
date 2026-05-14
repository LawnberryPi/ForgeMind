import * as vscode from 'vscode';
import { ContextPreviewPanel } from './panels/contextPreviewPanel';
import { MemoryTreeProvider } from './providers/memoryTreeProvider';
import { ForgeMindService, ForgeMindSettings } from './services/forgeMindService';

class VsCodeForgeMindSettings implements ForgeMindSettings {
  public getCliPath(): string {
    return vscode.workspace.getConfiguration('forgemind').get<string>('cliPath', 'forgemind');
  }

  public getDefaultTokenBudget(): number {
    return vscode.workspace.getConfiguration('forgemind').get<number>('defaultTokenBudget', 8000);
  }

  public getDefaultAgent(): string {
    return vscode.workspace.getConfiguration('forgemind').get<string>('defaultAgent', 'copilot');
  }
}

let lastContextBundle = '';

export async function activate(context: vscode.ExtensionContext): Promise<void> {
  const settings = new VsCodeForgeMindSettings();
  const service = new ForgeMindService(settings);
  const memoryProvider = new MemoryTreeProvider(service);

  const treeView = vscode.window.createTreeView('forgemind.memoryView', {
    treeDataProvider: memoryProvider,
    showCollapseAll: false
  });

  context.subscriptions.push(treeView);

  context.subscriptions.push(
    vscode.commands.registerCommand('forgemind.refreshMemoryView', async () => {
      await memoryProvider.refresh();

      if (memoryProvider.cliUnavailable) {
        const action = await vscode.window.showWarningMessage(
          service.getCliUnavailableMessage(),
          'Open Settings'
        );
        if (action === 'Open Settings') {
          await vscode.commands.executeCommand('workbench.action.openSettings', 'forgemind.cliPath');
        }
      }
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('forgemind.previewContextBundle', async () => {
      const task = await vscode.window.showInputBox({
        prompt: 'Task for context generation',
        placeHolder: 'Implement memory deduplication for session context',
        ignoreFocusOut: true
      });

      if (!task) {
        return;
      }

      const result = await service.generateContextBundle(task);
      lastContextBundle = JSON.stringify(result.bundle, null, 2);

      ContextPreviewPanel.render(context.extensionUri, lastContextBundle);

      if (result.status === 'cli_unavailable') {
        const action = await vscode.window.showWarningMessage(
          service.getCliUnavailableMessage(),
          'Open Settings'
        );
        if (action === 'Open Settings') {
          await vscode.commands.executeCommand('workbench.action.openSettings', 'forgemind.cliPath');
        }
      } else if (result.status === 'error') {
        await vscode.window.showErrorMessage('ForgeMind context generation failed. Preview shows the returned error payload.');
      }
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('forgemind.copyContextBundle', async () => {
      if (!lastContextBundle) {
        await vscode.window.showInformationMessage('No context bundle preview available to copy yet.');
        return;
      }

      await vscode.env.clipboard.writeText(lastContextBundle);
      await vscode.window.showInformationMessage('ForgeMind context bundle copied to clipboard.');
    })
  );

  await memoryProvider.refresh();
}

export function deactivate(): void {
  // No-op for minimal scaffold.
}
