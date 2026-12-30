import { expect, test, type APIRequestContext, type Page } from '../support/e2e-fixtures';

test.use({ defaultToolProfile: 'core' });

type Cell = { id: string; cell_type: 'code' | 'markdown'; source: string; metadata: object; outputs?: object[]; execution_count?: number | null };
const code = (id: string, source: string): Cell => ({ id, cell_type: 'code', source, metadata: {}, outputs: [], execution_count: null });
const question = (source: string): Cell => ({ id: 'question', cell_type: 'markdown', source,
  metadata: { nbinlineai: { isPromptCell: true } } });
const panel = (page: Page) => page.locator('.jp-NotebookPanel:visible');

async function open(page: Page, request: APIRequestContext, profile?: string, cells?: Cell[]) {
  await request.get('/lab');
  const xsrf = (await request.storageState()).cookies.find(cookie => cookie.name === '_xsrf')!.value;
  const headers = { 'X-XSRFToken': xsrf };
  const key = await request.post('/nbinlineai/settings/keys', { headers,
    data: { backend: 'openai_api', key: 'e2e-no-network-openai' } });
  expect(key.ok(), await key.text()).toBeTruthy();
  const folder = `auto-${Date.now()}-${Math.floor(Math.random() * 1e6)}`;
  const directory = await request.put(`/api/contents/${folder}`, { headers, data: { type: 'directory' } });
  expect(directory.ok(), await directory.text()).toBeTruthy();
  const text = await request.put(`/api/contents/${folder}/fixture.txt`, { headers,
    data: { type: 'file', format: 'text', content: 'AUTO_FILE_MARKER inside notebook folder' } });
  expect(text.ok(), await text.text()).toBeTruthy();
  const path = `${folder}/lesson.ipynb`;
  const fixture = cells || [code('core-target', 'SAVED_CORE_VALUE = 1'),
    question(profile === 'agent' ? `E2E_AUTO_AGENT folder=${folder}` : 'E2E_AUTO_CORE')];
  const created = await request.put(`/api/contents/${path}`, { headers, data: {
    type: 'notebook', format: 'json', content: { cells: fixture, nbformat: 4, nbformat_minor: 5,
      metadata: { kernelspec: { name: 'python3', language: 'python', display_name: 'Python 3 (ipykernel)' },
        ...(profile ? { nbinlineai: { defaults: { autoTools: profile } } } : {}) } }
  } });
  expect(created.ok(), await created.text()).toBeTruthy();
  await page.goto(`/lab/workspaces/${folder}/tree/${path}`);
  await expect(panel(page).locator('.jp-Cell')).toHaveCount(fixture.length);
  await expect.poll(async () => {
    const sessions = await request.get('/api/sessions');
    return sessions.ok() && (await sessions.json()).some((s: any) => s.path === path && s.kernel?.id);
  }).toBeTruthy();
  await expect(page.getByRole('button', { name: /Python.*\| Idle$/ })).toBeVisible();
  return { path, folder, headers };
}

async function preview(page: Page) {
  await panel(page).locator('.nbinlineai-prompt-cell').click();
  const details = panel(page).locator('[data-nbinlineai-context-details]');
  if (!(await details.getAttribute('open'))) {
    if (!(await details.evaluate(node => (node as HTMLDetailsElement).open))) await details.locator('summary').click();
  }
  const response = page.waitForResponse(r => r.url().endsWith('/nbinlineai/context-preview') && r.request().method() === 'POST');
  await panel(page).getByRole('button', { name: 'Check context', exact: true }).click();
  const result = await response;
  expect(result.ok(), await result.text()).toBeTruthy();
  return result.json();
}

const run = async (page: Page) => {
  await panel(page).locator('.nbinlineai-prompt-cell [data-nbinlineai-run]').click();
  await expect(panel(page).locator('.nbinlineai-response-cell')).toContainText('AUTO_COMPLETE');
};

test('default Core previews without saving settings and reads unsaved source plus scoped files without imports', async ({ page, request }) => {
  const { path } = await open(page, request);
  await expect(panel(page).locator('[data-nbinlineai-notebook-tools]')).toHaveValue('');
  await page.keyboard.press('ControlOrMeta+s');
  await expect(page.locator('.lm-TabBar-tab.jp-mod-dirty')).toHaveCount(0);
  const before = (await (await request.get(`/api/contents/${path}?content=1`)).json()).content;
  const checked = await preview(page);
  expect(checked.tools).toEqual(expect.arrayContaining(['list_cells', 'read_cell', 'server_list_files', 'server_search_files', 'server_read_file']));
  expect(checked.tools).not.toContain('run_shell');
  await expect(page.locator('.lm-TabBar-tab.jp-mod-dirty')).toHaveCount(0);
  const after = (await (await request.get(`/api/contents/${path}?content=1`)).json()).content;
  expect(after.metadata).toEqual(before.metadata);
  await panel(page).locator('.jp-CodeCell .cm-content').fill('UNSAVED_CORE_VALUE = 74');
  await run(page);
  const answer = panel(page).locator('.nbinlineai-response-cell');
  await expect(answer).toContainText('UNSAVED_CORE_VALUE = 74');
  await expect(answer).toContainText('AUTO_FILE_MARKER inside notebook folder');
  await expect(panel(page).locator('.jp-CodeCell .jp-InputPrompt')).toHaveText(/\[\s*\]/);
});

test('Agent checked-edits scoped files and live cells then runs both subprocess tools without imports', async ({ page, request }) => {
  const { path, folder, headers } = await open(page, request, 'agent', [
    code('agent-target', 'agent_value = 1'), question('E2E_AUTO_AGENT folder=placeholder')
  ]);
  // The folder is an isolated fixture identifier, not a path accepted by a server tool.
  const prompt = panel(page).locator('.nbinlineai-prompt-cell');
  await prompt.dblclick();
  await prompt.locator('.cm-content').fill(`E2E_AUTO_AGENT folder=${folder}`);
  await run(page);
  const answer = panel(page).locator('.nbinlineai-response-cell');
  await expect(answer).toContainText('AUTO_SCRIPT_RESULT 42');
  await expect(answer).toContainText('AUTO_SHELL_RESULT');
  await expect(panel(page).locator('.jp-MarkdownCell:not(.nbinlineai-response-cell):not(.nbinlineai-prompt-cell)')
    .filter({ hasText: 'AUTO_INSERTED_NOTE' })).toHaveCount(1);
  await expect(panel(page).locator('.jp-CodeCell .cm-content')).toContainText('agent_value = 2');
  await expect(panel(page).locator('.jp-CodeCell .jp-InputPrompt')).toHaveText(/\[\s*\]/);
  const script = await request.get(`/api/contents/${folder}/agent-script.py?content=1`);
  expect(script.ok(), await script.text()).toBeTruthy();
  expect((await script.json()).content).toBe("print('AUTO_SCRIPT_RESULT', 42)\n");
  const notebook = (await (await request.get(`/api/contents/${path}?content=1`)).json()).content;
  expect(JSON.stringify(notebook.cells)).toContain('agent_value = 1'); // Tool acknowledgement changed the live model, not the saved file.
  expect(headers['X-XSRFToken']).toBeTruthy();
});

test('None offers no automatic tools, while the Media checkbox remains disabled', async ({ page, request }) => {
  await open(page, request, 'none', [question('E2E_AUTO_NONE')]);
  await expect(panel(page).locator('[data-nbinlineai-notebook-media]')).toBeDisabled();
  const checked = await preview(page);
  expect(checked.tools).toEqual([]);
  await panel(page).locator('[data-nbinlineai-run]').click();
  await expect(panel(page).locator('.nbinlineai-response-cell')).toContainText('AUTO_NONE_NO_TOOLS');
});

test('None retains explicit imported subprocess tools', async ({ page, request }) => {
  await open(page, request, 'none', [code('setup', 'from nbinlineai.tools import run_python'),
    question('E2E_AUTO_EXPLICIT &`run_python`')]);
  await panel(page).locator('.jp-CodeCell').click();
  await page.keyboard.press('Shift+Enter');
  await expect(panel(page).locator('.jp-CodeCell .jp-InputPrompt')).toContainText('[1]');
  await run(page);
  await expect(panel(page).locator('.nbinlineai-response-cell')).toContainText('EXPLICIT_RESULT 42');
});

test('Core coexists with an explicitly imported alias of its live-cell reader', async ({ page, request }) => {
  await open(page, request, undefined, [code('setup', 'from nbinlineai.tools import read_cell as notebook_reader'),
    code('core-target', 'SAVED_CORE_VALUE = 1'), question('E2E_AUTO_CORE_ALIAS &`notebook_reader`')]);
  await panel(page).locator('.jp-CodeCell').first().click();
  await page.keyboard.press('Shift+Enter');
  await expect(panel(page).locator('.jp-CodeCell').first().locator('.jp-InputPrompt')).toContainText('[1]');
  await panel(page).locator('.jp-CodeCell').nth(1).locator('.cm-content').fill('UNSAVED_CORE_ALIAS = 74');
  const checked = await preview(page);
  expect(checked.tools).toEqual(expect.arrayContaining(['read_cell', 'notebook_reader', 'server_read_file']));
  await run(page);
  await expect(panel(page).locator('.nbinlineai-response-cell')).toContainText('UNSAVED_CORE_ALIAS = 74');
});

test('Media adds only its selected recording schemas and profile changes refresh preview', async ({ page, request }) => {
  await open(page, request, 'core');
  const core = await preview(page);
  expect(core.tools).not.toContain('record_camera');
  await panel(page).locator('[data-nbinlineai-notebook-media]').check();
  const media = await preview(page);
  expect(media.tools).toEqual(expect.arrayContaining(['record_camera', 'record_microphone']));
  await panel(page).locator('[data-nbinlineai-notebook-tools]').selectOption('none');
  const none = await preview(page);
  expect(none.tools).toEqual([]);
});

test('ChatGPT uses the same automatic Agent tools through its host-owned plan path', async ({ page, request }) => {
  test.skip(process.env.NBINLINEAI_E2E_SUBSCRIPTION !== '1', 'Run with the isolated deterministic subscription fixture');
  const { folder } = await open(page, request, 'agent', [
    code('agent-target', 'agent_value = 1'), question('E2E_AUTO_AGENT folder=placeholder')
  ]);
  await panel(page).locator('[data-nbinlineai-notebook-provider]').selectOption('openai_codex_subscription');
  const prompt = panel(page).locator('.nbinlineai-prompt-cell');
  await prompt.dblclick();
  await prompt.locator('.cm-content').fill(`E2E_AUTO_AGENT folder=${folder}`);
  await run(page);
  await expect(panel(page).locator('.nbinlineai-response-cell')).toContainText('AUTO_SCRIPT_RESULT 42');
  await expect(panel(page).locator('.nbinlineai-response-cell')).toContainText('AUTO_SHELL_RESULT');
});
