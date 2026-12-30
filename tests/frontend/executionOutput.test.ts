import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ExecutionRequestIdentity, ExecutionTextCollector } from '../../src/executionOutput';

test('another same-cell request cannot replace an execution already being captured', () => {
  const request = new ExecutionRequestIdentity();
  request.capture('original', 'print(1)');
  request.capture('unrelated', 'print(2)');
  assert.equal(request.messageId, 'original');
  assert.equal(request.source, 'print(1)');
});

test('clear_output(wait) retains old text until next output, then replaces it', () => {
  const output = new ExecutionTextCollector();
  output.accept('stream', { text: 'before' });
  output.accept('clear_output', { wait: true });
  assert.equal(output.snapshot().text, 'before');
  output.accept('stream', { text: 'after' });
  assert.equal(output.snapshot().text, 'after');
});

test('display update replaces only its matching display, even with duplicate text', () => {
  const output = new ExecutionTextCollector();
  output.accept('display_data', { data: { 'text/plain': 'same' }, transient: { display_id: 'a' } });
  output.accept('display_data', { data: { 'text/plain': 'same' }, transient: { display_id: 'b' } });
  output.accept('update_display_data', { data: { 'text/plain': 'new' }, transient: { display_id: 'b' } });
  assert.equal(output.snapshot().text, 'same\nnew\n');
});

test('bounded output marks truncation and omitted rich-only output', () => {
  const output = new ExecutionTextCollector();
  output.accept('stream', { text: '123456' });
  output.accept('display_data', { data: { 'image/png': 'encoded' } });
  assert.deepEqual(output.snapshot(4), { text: '1234', truncated: true, rich_output_omitted: true });
});

test('a plain fallback does not imply that a rich image was transferred', () => {
  const output = new ExecutionTextCollector();
  output.accept('display_data', { data: { 'text/plain': '<image>', 'image/png': 'encoded' } });
  assert.deepEqual(output.snapshot(), { text: '<image>\n', truncated: false, rich_output_omitted: true });
});

test('a rich-only output after deferred clear removes old text and reports omission', () => {
  const output = new ExecutionTextCollector();
  output.accept('stream', { text: 'old' });
  output.accept('clear_output', { wait: true });
  output.accept('display_data', { data: { 'image/png': 'encoded' } });
  assert.deepEqual(output.snapshot(), { text: '', truncated: false, rich_output_omitted: true });
});

test('error text remains available for a failed step', () => {
  const output = new ExecutionTextCollector();
  output.accept('error', { ename: 'ValueError', evalue: 'bad value' });
  assert.match(output.snapshot().text, /ValueError: bad value/);
});

test('all occurrences of a display are updated, while an unrelated display update is ignored', () => {
  const output = new ExecutionTextCollector();
  output.accept('display_data', { data: { 'text/plain': 'old' }, transient: { display_id: 'same' } });
  output.accept('display_data', { data: { 'text/plain': 'old' }, transient: { display_id: 'same' } });
  output.accept('update_display_data', { data: { 'text/plain': 'new' }, transient: { display_id: 'same' } });
  output.accept('update_display_data', { data: { 'text/plain': 'unrelated' }, transient: { display_id: 'other-run' } });
  assert.equal(output.snapshot().text, 'new\nnew\n');
});

test('large streams stay bounded and clear_output resets the truncated state', () => {
  const output = new ExecutionTextCollector();
  for (let i = 0; i < 100; i++) output.accept('stream', { text: 'x'.repeat(10_000) });
  assert.equal(output.snapshot(100_000).text.length, 64_000);
  assert.equal(output.snapshot().truncated, true);
  output.accept('clear_output', { wait: false });
  output.accept('stream', { text: 'fresh' });
  assert.equal(output.snapshot().text, 'fresh');
  assert.equal(output.snapshot().truncated, false);
});

test('truncation keeps complete Unicode characters', () => {
  const output = new ExecutionTextCollector();
  output.accept('stream', { text: 'x😀y' });
  assert.equal(output.snapshot(2).text, 'x');
  assert.equal(output.snapshot(3).text, 'x😀');
});

test('a rich-only display update removes the previous text representation', () => {
  const output = new ExecutionTextCollector();
  output.accept('display_data', { data: { 'text/plain': 'old' }, transient: { display_id: 'same' } });
  output.accept('update_display_data', { data: { 'image/png': 'data' }, transient: { display_id: 'same' } });
  assert.deepEqual(output.snapshot(), { text: '', truncated: false, rich_output_omitted: true });
});

test('a rich-only display retains its identity for a later plain-text update', () => {
  const output = new ExecutionTextCollector();
  output.accept('display_data', { data: { 'image/png': 'data' }, transient: { display_id: 'same' } });
  output.accept('update_display_data', { data: { 'text/plain': 'updated' }, transient: { display_id: 'same' } });
  assert.deepEqual(output.snapshot(), { text: 'updated\n', truncated: false, rich_output_omitted: true });
});
