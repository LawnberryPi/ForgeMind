import * as vscode from 'vscode';
import { ForgeMindService, MemorySummary } from '../services/forgeMindService';

class MemoryTreeItem extends vscode.TreeItem {
  constructor(summary: MemorySummary) {
    super(summary.label, vscode.TreeItemCollapsibleState.None);
    this.tooltip = summary.label;
    this.description = summary.description;
    this.contextValue = 'memoryItem';
  }
}

export class MemoryTreeProvider implements vscode.TreeDataProvider<vscode.TreeItem> {
  private readonly onDidChangeTreeDataEmitter = new vscode.EventEmitter<vscode.TreeItem | undefined | void>();
  public readonly onDidChangeTreeData = this.onDidChangeTreeDataEmitter.event;

  private memoryItems: MemorySummary[] = [];
  public cliUnavailable = false;

  constructor(private readonly service: ForgeMindService) {}

  public async refresh(limit = 20): Promise<void> {
    const result = await this.service.executeCli(['memory', 'list', '--limit', String(limit)]);

    if (!result.ok) {
      this.memoryItems = [];
      this.cliUnavailable = Boolean(result.unavailable);
      this.onDidChangeTreeDataEmitter.fire();
      return;
    }

    this.cliUnavailable = false;
    this.memoryItems = ForgeMindService.parseMemoryList(result.stdout);
    this.onDidChangeTreeDataEmitter.fire();
  }

  public getTreeItem(element: vscode.TreeItem): vscode.TreeItem {
    return element;
  }

  public getChildren(): vscode.TreeItem[] {
    if (this.cliUnavailable) {
      const item = new vscode.TreeItem('ForgeMind CLI unavailable', vscode.TreeItemCollapsibleState.None);
      item.description = 'Set forgemind.cliPath';
      item.command = {
        command: 'workbench.action.openSettings',
        title: 'Open ForgeMind Settings',
        arguments: ['forgemind.cliPath']
      };
      return [item];
    }

    if (this.memoryItems.length === 0) {
      return [new vscode.TreeItem('No memories found', vscode.TreeItemCollapsibleState.None)];
    }

    return this.memoryItems.map((summary) => new MemoryTreeItem(summary));
  }
}
