/** Capture exact public lessons with a deterministic model and real Lab effects.
 * Set NBINLINEAI_AGENT_EXAMPLES_OUT to an owned disposable output folder.
 */
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, test, type APIRequestContext, type Page } from '../support/e2e-fixtures';

const out = process.env.NBINLINEAI_AGENT_EXAMPLES_OUT;
const folder = 'agent-examples';
const panel = (page: Page) => page.locator('.jp-NotebookPanel:visible');
const source = (cell: any): string => Array.isArray(cell.source) ? cell.source.join('') : String(cell.source || '');
const outputs = (cell: any): string => (cell.outputs || []).map((item: any) =>
  Array.isArray(item.text) ? item.text.join('') : String(item.text || '')).join('\n');
const sha = (value: string) => createHash('sha256').update(value).digest('hex');
type Capture = { request: any; events: any[] };
const captured = new Map<string, Capture[]>();
const pending: Promise<void>[] = [];

function frames(body: string): any[] {
  return body.split('\n\n').flatMap(frame => {
    const line = frame.split('\n').find(part => part.startsWith('data: '));
    if (!line) return [];
    try { return [JSON.parse(line.slice(6))]; } catch { return []; }
  });
}
function watch(page: Page): void {
  page.on('response', response => {
    if (new URL(response.url()).pathname !== '/nbinlineai/prompt' || response.request().method() !== 'POST') return;
    pending.push((async () => {
      const body = response.request().postDataJSON();
      const events = frames(await response.text());
      const summary = events.map(item => ({
        type: item.type, name: item.name, message: item.message,
        text: item.type === 'tool_result' ? String(item.text).slice(0, 300) : undefined
      }));
      expect(events.some(item => item.type === 'done' || item.type === 'handoff'),
        'SSE for ' + body.prompt_cell_id + ': ' + JSON.stringify(summary)).toBeTruthy();
      const list = captured.get(body.prompt_cell_id) || [];
      list.push({ request: body, events });
      captured.set(body.prompt_cell_id, list);
    })());
  });
}
async function flush(): Promise<void> { await Promise.all(pending.splice(0)); }
async function content(request: APIRequestContext, path: string): Promise<any> {
  const response = await request.get('/api/contents/' + path + '?content=1');
  expect(response.ok(), await response.text()).toBeTruthy();
  return (await response.json()).content;
}
async function sync(page: Page, request: APIRequestContext, path: string): Promise<any> {
  const completed = page.waitForResponse(response => response.request().method() === 'PUT' &&
    new URL(response.url()).pathname === '/api/contents/' + path,
  { timeout: 5000 }).catch(() => null);
  await page.keyboard.press('ControlOrMeta+s');
  const response = await completed;
  if (response) expect(response.ok(), await response.text()).toBeTruthy();
  return content(request, path);
}
function cell(book: any, id: string): any {
  const matches = book.cells.filter((item: any) => item.id === id);
  expect(matches, 'saved cell ' + id).toHaveLength(1);
  return matches[0];
}
async function locate(page: Page, request: APIRequestContext, path: string, id: string) {
  const book = await sync(page, request, path);
  const index = book.cells.findIndex((item: any) => item.id === id);
  expect(index, 'saved cell ' + id).toBeGreaterThanOrEqual(0);
  const notebook = panel(page).locator('.jp-Notebook');
  const target = notebook.locator('.jp-Cell[data-windowed-list-index="' + index + '"]');
  await expect.poll(async () => {
    if (await target.count()) return true;
    const shown = await notebook.locator('.jp-Cell[data-windowed-list-index]').evaluateAll(nodes =>
      nodes.map(node => Number(node.getAttribute('data-windowed-list-index'))));
    const direction = !shown.length || index >= Math.min(...shown) ? 1 : -1;
    await panel(page).locator('.jp-WindowedPanel-outer').evaluate((node, sign) => {
      node.scrollTop += sign * Math.max(400, node.clientHeight * 0.85);
    }, direction);
    return (await target.count()) === 1;
  }).toBeTruthy();
  await target.scrollIntoViewIfNeeded();
  return target;
}
async function runCode(page: Page, request: APIRequestContext, path: string, id: string): Promise<void> {
  const target = await locate(page, request, path, id);
  await target.click();
  await page.keyboard.press('Shift+Enter');
  await expect.poll(async () => {
    const saved = cell(await sync(page, request, path), id);
    return typeof saved.execution_count === 'number' &&
      !(saved.outputs || []).some((item: any) => item.output_type === 'error');
  }, { timeout: 45_000 }).toBeTruthy();
}
async function runQuestion(page: Page, request: APIRequestContext, path: string, id: string): Promise<void> {
  const target = await locate(page, request, path, id);
  await target.locator('[data-nbinlineai-run]').click();
  await expect.poll(async () => {
    const book = await sync(page, request, path);
    return book.cells.some((item: any) => item.metadata?.nbinlineai?.isOutputCell &&
      item.metadata.nbinlineai.promptCellId === id &&
      item.metadata.nbinlineai.status === 'done' && source(item).trim());
  }, { timeout: 60_000 }).toBeTruthy();
  await flush();
  expect(captured.get(id)?.length, 'model request for ' + id).toBe(1);
}
async function child(page: Page, request: APIRequestContext, path: string,
                     fragment: string, codeFragment?: string): Promise<string> {
  let id = '';
  await expect.poll(async () => {
    const book = await sync(page, request, path);
    const found = book.cells.find((item: any) => item.metadata?.nbinlineai?.isPromptCell &&
      source(item).startsWith(fragment));
    if (!found) return false;
    id = found.id;
    const done = book.cells.some((item: any) => item.metadata?.nbinlineai?.isOutputCell &&
      item.metadata.nbinlineai.promptCellId === id &&
      item.metadata.nbinlineai.status === 'done');
    const ran = !codeFragment || book.cells.some((item: any) => item.cell_type === 'code' &&
      source(item).includes(codeFragment) && typeof item.execution_count === 'number' &&
      !(item.outputs || []).some((output: any) => output.output_type === 'error'));
    return done && ran;
  }, { timeout: 90_000 }).toBeTruthy();
  await flush();
  expect(captured.get(id)?.length, 'child model request ' + id).toBe(1);
  return id;
}
function calls(id: string): any[] {
  const capture = captured.get(id)?.[0];
  expect(capture, 'SSE capture ' + id).toBeTruthy();
  const found: any[] = [];
  const byId = new Map<string, any>();
  for (const event of capture!.events) {
    if (event.type === 'tool_start') {
      const call = { name: event.name, resultState: 'unresolved', frontendAction: false };
      found.push(call);
      byId.set(event.id, call);
    } else if (event.type === 'tool_result') {
      const call = byId.get(event.id);
      expect(call, 'matched tool result').toBeTruthy();
      call.resultState = event.ok === false || event.isError === true ||
        String(event.text || '').startsWith('Error:') ? 'failed' : 'completed';
      call.result = String(event.text || '');
    } else if (event.type === 'handoff') {
      const call = [...found].reverse().find(item => item.result?.startsWith('Scheduled notebook handoff'));
      expect(call, 'scheduled handoff result').toBeTruthy();
      Object.assign(call, { resultState: 'scheduled', status: event.status,
        chainId: event.chain_id, stepId: event.step_id, cellId: event.cell_id });
    }
  }
  expect(found.every(item => item.resultState !== 'failed' && item.resultState !== 'unresolved'),
    'successful tool results for ' + id).toBeTruthy();
  return found;
}
function questionBySource(book: any, fragment: string): string {
  const found = book.cells.filter((item: any) => item.metadata?.nbinlineai?.isPromptCell &&
    source(item).startsWith(fragment));
  expect(found, 'child question ' + fragment).toHaveLength(1);
  return found[0].id;
}
function proof(book: any, name: string, receipt: any, childId?: string, codeId?: string): any {
  const codeCellId = codeId || receipt.cellId;
  const code = cell(book, codeCellId);
  expect(code.cell_type).toBe('code');
  expect(typeof code.execution_count).toBe('number');
  expect(code.outputs?.length).toBeGreaterThan(0);
  expect(code.outputs?.some((item: any) => item.output_type === 'error')).toBeFalsy();
  return { name, status: 'scheduled', cellId: receipt.cellId, chainId: receipt.chainId,
    stepId: receipt.stepId, codeCellId, sourceSha256: sha(source(code)),
    executionCount: code.execution_count, ...(childId ? { childQuestionId: childId } : {}) };
}
function trace(book: any, id: string): void {
  const observed = calls(id);
  for (const call of observed) {
    if (call.resultState !== 'scheduled') continue;
    let childId: string | undefined;
    let codeId: string | undefined;
    if (call.name === 'run_and_prompt') childId = questionBySource(book,
      'What mean did the immediately preceding identified code execution print?');
    if (call.name === 'prompt_and_run') {
      childId = call.cellId;
      const next = calls(childId!).find(item => item.name === 'add_code_cell_and_execute');
      expect(next?.chainId).toBe(call.chainId);
      codeId = next.cellId;
    }
    Object.assign(call, proof(book, call.name, call, childId, codeId));
  }
  const excerpt = (raw: string): string => {
    let value = raw;
    try { const decoded = JSON.parse(raw); if (typeof decoded === 'string') value = decoded; } catch { /* Plain reply. */ }
    return value.slice(0, 500).replaceAll('&', '&amp;').replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;').replaceAll('|', '\\|').replaceAll('\r', '').replaceAll('\n', '<br>');
  };
  const rows = observed.map(call => '| `' + call.name + '` | ' + call.resultState +
    ' | ' + excerpt(String(call.result || '')) + ' |');
  const native = observed.filter(call => call.resultState === 'scheduled').map(call =>
    '\nNative successor [' + call.codeCellId + '](#' + call.codeCellId +
    ') has saved execution count ' + call.executionCount + ' and non-error output.');
  const answerIndex = book.cells.findIndex((item: any) => item.metadata?.nbinlineai?.isOutputCell &&
    item.metadata.nbinlineai.promptCellId === id);
  expect(answerIndex, 'linked answer before its observed calls').toBeGreaterThanOrEqual(0);
  book.cells.splice(answerIndex + 1, 0, { cell_type: 'markdown', id: id + '-worked-trace',
    source: observed.length
      ? '**Observed tool calls for the answer above** (deterministic provider; real effects, long results shortened).\n\n' +
        '| Tool | Result state | Observed result excerpt |\n| --- | --- | --- |\n' + rows.join('\n') + native.join('\n')
      : '**Observed follow-up for the answer above** (deterministic provider).\n\n' +
        'This follow-up made no tool call. It answered from the attributed native execution result supplied to it.',
    metadata: { nbinlineai: { toolsInclude: false }, nbinlineaiWorkedEvidence: { questionCellId: id,
      observedTools: observed.map(item => {
        const { result: _result, ...record } = item;
        return record;
      }) } } });
}
function direct(book: any, requestId: string, inspectId: string, name: string,
                variable: string, childFragment?: string): void {
  const request = cell(book, requestId);
  const inspect = cell(book, inspectId);
  expect(request.execution_count).toBeGreaterThan(0);
  expect(inspect.execution_count).toBeGreaterThan(0);
  const parts = outputs(inspect).trim().split(/\s+/);
  expect(parts[0]).toBe('scheduled');
  expect(parts[4]).toBe('None');
  const receipt = { cellId: parts[1], chainId: parts[2], stepId: parts[3] };
  const childId = childFragment ? questionBySource(book, childFragment) : undefined;
  let codeId: string | undefined;
  if (name === 'prompt_and_run') {
    expect(childId).toBe(receipt.cellId);
    const next = calls(childId!).find(item => item.name === 'add_code_cell_and_execute');
    expect(next?.chainId).toBe(receipt.chainId);
    codeId = next.cellId;
  }
  inspect.metadata.nbinlineaiWorkedHandoff = { variable, ...proof(book, name, receipt, childId, codeId) };
  request.metadata.nbinlineaiWorkedDirectCalls = [{ name, cellId: requestId, completed: true }];
}
async function open(page: Page, request: APIRequestContext, headers: Record<string, string>,
                    name: string, targetFolder = folder): Promise<string> {
  const book = JSON.parse(readFileSync(resolve('examples/' + name + '.ipynb'), 'utf8'));
  const authoredPrefix = name === 'notebook-folders' ? 'folders-' : name === 'automatic-tools' ? 'auto-' :
    name === 'tool-groups' ? 'groups-' : 'handoff-';
  book.cells = book.cells.filter((item: any) =>
    typeof item.id === 'string' && item.id.startsWith(authoredPrefix) &&
    !item.id.endsWith('-worked-trace') &&
    !item.metadata?.nbinlineai?.isOutputCell &&
    !item.metadata?.nbinlineaiWorkedEvidence);
  for (const item of book.cells) {
    item.metadata ??= {};
    delete item.metadata.nbinlineaiWorkedHandoff;
    delete item.metadata.nbinlineaiWorkedDirectCalls;
    delete item.metadata.nbinlineaiWorkedInsertion;
    if (item.cell_type === 'code') { item.execution_count = null; item.outputs = []; }
    if (item.metadata?.nbinlineai?.isPromptCell) item.metadata.nbinlineai.keepAnswer = true;
  }
  book.metadata.nbinlineai ??= {};
  book.metadata.nbinlineai.defaults ??= {};
  book.metadata.nbinlineai.defaults.backend = 'openai_api';
  book.metadata.nbinlineai.defaults.keepAnswers = true;
  const path = targetFolder + '/' + name + '.ipynb';
  const uploaded = await request.put('/api/contents/' + path, { headers,
    data: { type: 'notebook', format: 'json', content: book } });
  expect(uploaded.ok(), await uploaded.text()).toBeTruthy();
  await page.goto('/lab/workspaces/agent-examples/tree/' + path);
  await page.setViewportSize({ width: 1500, height: 1200 });
  await expect.poll(async () => {
    const response = await request.get('/api/sessions');
    return response.ok() && (await response.json()).some((session: any) =>
      session.path === path && session.kernel?.id);
  }).toBeTruthy();
  await expect(page.getByRole('button', { name: /Python.*\| Idle$/ })).toBeVisible();
  return path;
}
async function exportBook(page: Page, request: APIRequestContext, headers: Record<string, string>,
                          path: string, name: string, aiIds: string[], directCalls = false): Promise<void> {
  const book = await sync(page, request, path);
  for (const id of aiIds) trace(book, id);
  if (directCalls) {
    direct(book, 'handoff-direct-request', 'handoff-direct-inspect', 'add_code_cell_and_execute', 'receipt');
    direct(book, 'handoff-direct-run-request', 'handoff-direct-run-inspect', 'run_and_prompt',
      'run_receipt', 'Explain the actual output from the immediately preceding code execution.');
    direct(book, 'handoff-direct-prompt-request', 'handoff-direct-prompt-inspect', 'prompt_and_run',
      'prompt_receipt', 'Use add_code_cell_and_execute to add and run code that prints the maximum');
  }
  // The public copy still opens with its original grant and provider choices.
  const original = JSON.parse(readFileSync(resolve('examples/' + name + '.ipynb'), 'utf8'));
  book.metadata.nbinlineai.defaults = original.metadata.nbinlineai.defaults;
  book.metadata.kernelspec = original.metadata.kernelspec;
  const originalCells = new Map<string, any>(original.cells.map((item: any) => [item.id, item]));
  for (const item of book.cells) {
    const initial = originalCells.get(item.id);
    if (!initial?.metadata?.nbinlineai?.isPromptCell || !item.metadata?.nbinlineai) continue;
    if ('keepAnswer' in initial.metadata.nbinlineai) {
      item.metadata.nbinlineai.keepAnswer = initial.metadata.nbinlineai.keepAnswer;
    } else {
      delete item.metadata.nbinlineai.keepAnswer;
    }
  }
  const shellEvents = captured.get('auto-agent-shell')?.[0]?.events || [];
  const shellResult = shellEvents.find((event: any) =>
    event.type === 'tool_result' && event.name === 'run_shell');
  // Kernel tool results can arrive as a Python repr with literal \n escapes.
  // Stop at either an actual newline or the backslash before an escaped one.
  const disposableRoot = String(shellResult?.text || '').match(/Working directory: ([^\\\r\n]+)/)?.[1];
  expect(disposableRoot, 'actual disposable root from shell tool result').toBeTruthy();
  expect(disposableRoot).toMatch(/^\//);
  for (const item of book.cells) {
    if (item.cell_type === 'markdown') {
      item.source = source(item).replaceAll(disposableRoot!, '[disposable kernel directory]');
    }
  }
  const saved = await request.put('/api/contents/' + path, { headers,
    data: { type: 'notebook', format: 'json', content: book } });
  expect(saved.ok(), await saved.text()).toBeTruthy();
  const persisted = await content(request, path);
  mkdirSync(resolve(out!), { recursive: true });
  writeFileSync(resolve(out!, name + '.ipynb'), JSON.stringify(persisted, null, 1) + '\n');
}

test('capture the three exact public lessons with live effects', async ({ page, request }) => {
  test.skip(!out, 'Set NBINLINEAI_AGENT_EXAMPLES_OUT to opt in to worked capture.');
  test.setTimeout(600_000);
  await request.get('/lab');
  const xsrf = (await request.storageState()).cookies.find(item => item.name === '_xsrf')?.value;
  expect(xsrf).toBeTruthy();
  const headers = { 'X-XSRFToken': xsrf! };
  const key = await request.post('/nbinlineai/settings/keys', { headers,
    data: { backend: 'openai_api', key: 'e2e-no-network-openai' } });
  expect(key.ok(), await key.text()).toBeTruthy();
  const prior = await request.get('/api/contents/' + folder);
  if (prior.ok()) {
    const removed = await request.delete('/api/contents/' + folder, { headers });
    expect(removed.ok(), await removed.text()).toBeTruthy();
  } else {
    expect(prior.status()).toBe(404);
  }
  const directory = await request.put('/api/contents/' + folder, { headers,
    data: { type: 'directory' } });
  expect(directory.ok(), await directory.text()).toBeTruthy();
  const note = await request.put('/api/contents/' + folder + '/lesson_note.txt', { headers,
    data: { type: 'file', format: 'text', content: 'Agent examples use a disposable server folder.\n' } });
  expect(note.ok(), await note.text()).toBeTruthy();
  watch(page);

  let path = await open(page, request, headers, 'automatic-tools');
  const auto = ['auto-core-cells', 'auto-core-files', 'auto-core-search', 'auto-agent-create',
    'auto-agent-check', 'auto-agent-run', 'auto-agent-shell'];
  for (const id of auto.slice(0, 3)) await runQuestion(page, request, path, id);
  expect(cell(await sync(page, request, path), 'auto-values').execution_count).toBeNull();
  await panel(page).locator('[data-nbinlineai-notebook-tools]').selectOption('agent');
  for (const id of auto.slice(3)) await runQuestion(page, request, path, id);
  const script = await content(request, folder + '/agent_lesson.py');
  expect(script).toContain('print(sum(values) / len(values))');
  await exportBook(page, request, headers, path, 'automatic-tools', auto);

  path = await open(page, request, headers, 'tool-groups');
  await runCode(page, request, path, 'groups-imports');
  await runCode(page, request, path, 'groups-inspect-insert');
  await runCode(page, request, path, 'groups-inspect-receipt');
  await runQuestion(page, request, path, 'groups-inspect-question');
  await runCode(page, request, path, 'groups-execution-insert');
  await runQuestion(page, request, path, 'groups-execution-question');
  await runCode(page, request, path, 'groups-custom-code');
  await runQuestion(page, request, path, 'groups-custom-question');
  await exportBook(page, request, headers, path, 'tool-groups', [
    'groups-inspect-question', 'groups-execution-question', 'groups-custom-question'
  ]);

  path = await open(page, request, headers, 'notebook-execution-handoffs');
  await runCode(page, request, path, 'handoff-setup');
  await runQuestion(page, request, path, 'handoff-add-prompt');
  await expect.poll(async () => (await sync(page, request, path)).cells.some((item: any) =>
    item.cell_type === 'code' && source(item).includes('print(sum(scores) / len(scores))') &&
    typeof item.execution_count === 'number')).toBeTruthy();
  await runQuestion(page, request, path, 'handoff-run-prompt');
  const meanChild = await child(page, request, path,
    'What mean did the immediately preceding identified code execution print?');
  await runQuestion(page, request, path, 'handoff-prompt-run');
  const maxChild = await child(page, request, path,
    'Create and run one short code cell that prints the maximum', 'print(max(scores))');
  await runCode(page, request, path, 'handoff-direct-request');
  await expect.poll(async () => (await sync(page, request, path)).cells.some((item: any) =>
    item.cell_type === 'code' && source(item).includes('direct helper ran after its caller') &&
    typeof item.execution_count === 'number')).toBeTruthy();
  await runCode(page, request, path, 'handoff-direct-inspect');
  await runCode(page, request, path, 'handoff-direct-run-request');
  const directRunChild = await child(page, request, path,
    'Explain the actual output from the immediately preceding code execution.');
  await runCode(page, request, path, 'handoff-direct-run-inspect');
  await runCode(page, request, path, 'handoff-direct-prompt-request');
  const directPromptChild = await child(page, request, path,
    'Use add_code_cell_and_execute to add and run code that prints the maximum', 'print(max(scores))');
  await runCode(page, request, path, 'handoff-direct-prompt-inspect');
  await exportBook(page, request, headers, path, 'notebook-execution-handoffs', [
    'handoff-add-prompt', 'handoff-run-prompt', meanChild,
    'handoff-prompt-run', maxChild, directRunChild, directPromptChild
  ], true);
  await flush();
  writeFileSync(resolve(out!, 'observed-requests.json'),
    JSON.stringify(Object.fromEntries(captured), null, 1) + '\n');
});


test('folder lesson inspects without writes, creates idempotently, then verifies data with Core', async ({ page, request }) => {
  test.setTimeout(180_000);
  const lessonFolder = 'folder-examples-' + Date.now();
  await request.get('/lab');
  const xsrf = (await request.storageState()).cookies.find(item => item.name === '_xsrf')?.value;
  expect(xsrf).toBeTruthy();
  const headers = { 'X-XSRFToken': xsrf! };
  const key = await request.post('/nbinlineai/settings/keys', { headers,
    data: { backend: 'openai_api', key: 'e2e-no-network-openai' } });
  expect(key.ok(), await key.text()).toBeTruthy();
  const directory = await request.put('/api/contents/' + lessonFolder, { headers,
    data: { type: 'directory' } });
  expect(directory.ok(), await directory.text()).toBeTruthy();
  watch(page);
  const path = await open(page, request, headers, 'notebook-folders', lessonFolder);
  const ids = ['folders-core-info', 'folders-agent-ensure', 'folders-agent-repeat',
    'folders-agent-data', 'folders-core-data'];
  await runQuestion(page, request, path, ids[0]);
  for (const name of ['assets', 'data']) {
    const missing = await request.get('/api/contents/' + lessonFolder + '/' + name);
    expect(missing.status()).toBe(404);
  }
  expect(calls(ids[0]).map(call => call.name)).toEqual(['server_folder_info']);
  await panel(page).locator('[data-nbinlineai-notebook-tools]').selectOption('agent');
  for (const id of ids.slice(1, 4)) await runQuestion(page, request, path, id);
  for (const id of ids.slice(1, 3)) {
    expect(calls(id).map(call => call.name)).toEqual(['server_ensure_directory', 'server_ensure_directory']);
  }
  expect(await content(request, lessonFolder + '/data/folder-lesson.csv')).toBe('value\n2\n4\n6\n');
  await panel(page).locator('[data-nbinlineai-notebook-tools]').selectOption('core');
  await runQuestion(page, request, path, ids[4]);
  expect(calls(ids[4]).map(call => call.name)).toEqual(['server_read_file']);
  await runCode(page, request, path, 'folders-csv-python');
  const book = await sync(page, request, path);
  expect(outputs(cell(book, 'folders-csv-python'))).toContain('12 4.0');
  if (out) {
    for (const id of ids) trace(book, id);
    const original = JSON.parse(readFileSync(resolve('examples/notebook-folders.ipynb'), 'utf8'));
    book.metadata.nbinlineai.defaults = original.metadata.nbinlineai.defaults;
    mkdirSync(resolve(out), { recursive: true });
    writeFileSync(resolve(out, 'notebook-folders.ipynb'), JSON.stringify(book, null, 1) + '\n');
  }
  await flush();
});
