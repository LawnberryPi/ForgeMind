import * as assert from 'assert';
import { ForgeMindService, ForgeMindSettings } from '../services/forgeMindService';

class MockSettings implements ForgeMindSettings {
  public getCliPath(): string {
    return 'forgemind';
  }

  public getDefaultTokenBudget(): number {
    return 4096;
  }

  public getDefaultAgent(): string {
    return 'copilot';
  }
}

describe('ForgeMindService', () => {
  it('buildContextArgs uses provided defaults', () => {
    const service = new ForgeMindService(new MockSettings());
    const args = service.buildContextArgs('Implement Phase 3 extension scaffold');

    assert.deepStrictEqual(args, [
      'context',
      '--task',
      'Implement Phase 3 extension scaffold',
      '--agent',
      'copilot',
      '--max-tokens',
      '4096'
    ]);
  });

  it('parseMemoryList trims blank lines and truncates long entries', () => {
    const veryLong = 'x'.repeat(120);
    const parsed = ForgeMindService.parseMemoryList(`\nFirst memory\n\n${veryLong}\n`);

    assert.strictEqual(parsed.length, 2);
    assert.strictEqual(parsed[0].label, 'First memory');
    assert.ok(parsed[1].label.endsWith('...'));
    assert.ok(parsed[1].label.length <= 90);
  });
});
