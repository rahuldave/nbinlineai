import { test } from 'node:test';
import assert from 'node:assert/strict';
import { serializeKernelExecution } from '../../src/kernelExecution';

test('shared-kernel executions cannot overlap their request attribution', async () => {
  const kernel = {};
  const calls: string[] = [];
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  const first = serializeKernelExecution(kernel, async () => { calls.push('first'); await gate; return true; });
  const second = serializeKernelExecution(kernel, async () => { calls.push('second'); return true; });
  await Promise.resolve();
  assert.deepEqual(calls, ['first']);
  release();
  assert.deepEqual(await Promise.all([first, second]), [true, true]);
  assert.deepEqual(calls, ['first', 'second']);
});

test('a failed shared-kernel execution does not poison a later run or another kernel', async () => {
  const kernel = {};
  const failed = serializeKernelExecution(kernel, async () => { throw new Error('failed'); });
  const later = serializeKernelExecution(kernel, async () => true);
  const other = serializeKernelExecution({}, async () => true);
  await assert.rejects(failed, /failed/);
  assert.deepEqual(await Promise.all([later, other]), [true, true]);
});
