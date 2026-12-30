import { test } from 'node:test';
import assert from 'node:assert/strict';
import { resolveAutomaticTools, unavailableTools } from '../../src/automaticTools';

test('opening an inherited notebook resolves Core without writing notebook defaults', () => {
  const defaults = { keepAnswers: false };
  const before = JSON.stringify(defaults);
  assert.deepEqual(resolveAutomaticTools(defaults, undefined), {
    auto_tools: 'core', auto_media: false, server_scope: 'notebook'
  });
  assert.deepEqual(resolveAutomaticTools(defaults, 'none'), {
    auto_tools: 'none', auto_media: false, server_scope: 'notebook'
  });
  assert.equal(JSON.stringify(defaults), before);
});

test('notebook profile overrides the user setting and None suppresses saved Media', () => {
  assert.deepEqual(resolveAutomaticTools({ autoTools: 'agent', autoMedia: true, serverScope: 'project' }, 'none'), {
    auto_tools: 'agent', auto_media: true, server_scope: 'project'
  });
  assert.deepEqual(resolveAutomaticTools({ autoTools: 'none', autoMedia: true, serverScope: 'project' }, 'agent'), {
    auto_tools: 'none', auto_media: false, server_scope: 'project'
  });
  assert.deepEqual(resolveAutomaticTools({ autoTools: 'core', autoMedia: true, serverScope: 'project' }, 'agent'), {
    auto_tools: 'core', auto_media: true, server_scope: 'project'
  });
});

test('preview reports unavailable tools with reasons', () => {
  assert.deepEqual(unavailableTools([{ name: 'run_shell', reason: 'Python kernel required' }]),
    [{ name: 'run_shell', reason: 'Python kernel required' }]);
  assert.deepEqual(unavailableTools({ run_python: 'Kernel unavailable' }),
    [{ name: 'run_python', reason: 'Kernel unavailable' }]);
  assert.deepEqual(unavailableTools([{ name: 42, reason: 'bad' }]), []);
});

test('malformed notebook profile cannot widen a user default of None', () => {
  assert.deepEqual(resolveAutomaticTools({ autoTools: 'typo' as any }, 'none'), {
    auto_tools: 'none', auto_media: false, server_scope: 'notebook'
  });
});
