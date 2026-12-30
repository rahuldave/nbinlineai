/** Execution-bound notebook insertion for the Python insert_tools helper. */
import { INotebookCellExecutor, NotebookPanel, runCell as runStandardCell } from '@jupyterlab/notebook';
import { Kernel, KernelMessage } from '@jupyterlab/services';
import { INSERT_TOOLS_TARGET, EXECUTION_HANDOFF_TARGET, parseExecutionHandoffRequest, parseInsertRequest, insertionIndex, ExecutionHandoffRequest } from './insertToolsProtocol';
import { notebookExecutionOwner } from './executionQueue';
import { serializeKernelExecution } from './kernelExecution';
export type DirectHandoffHandler = (panel: NotebookPanel, sourceCellId: string, request: ExecutionHandoffRequest,
  chainId?: string) => Record<string, unknown>;
let directHandoffHandler: DirectHandoffHandler | null = null;
export function setDirectHandoffHandler(handler: DirectHandoffHandler): void { directHandoffHandler = handler; }
import { trackBrowserMediaCell } from './browserMediaComm';

interface Origin {
  panel: NotebookPanel;
  notebook: INotebookCellExecutor.IRunCellOptions['notebook'];
  cellId: string;
  kernel: Kernel.IKernelConnection;
  lastInsertedId?: string;
  seenCommIds: Set<string>;
  seenRequests: Map<string, { signature: string; receipt: Record<string, unknown> }>;
  chainId?: string;
  sessionId: string;
  queueOwner: object | null;
  handoffActive: boolean;
}

class KernelInsertToolsBridge {
  private readonly origins = new Map<string, Origin | null>();

  constructor(private readonly kernel: Kernel.IKernelConnection) {
    kernel.registerCommTarget(INSERT_TOOLS_TARGET, (comm, message) => {
      this.onOpen(comm, message);
    });
    kernel.registerCommTarget(EXECUTION_HANDOFF_TARGET, (comm, message) => {
      this.onHandoffOpen(comm, message);
    });
  }

  trackScheduled(options: INotebookCellExecutor.IRunCellOptions, panel: NotebookPanel, chainId?: string): () => void {
    let requestId = '';
    const sessionId = panel.sessionContext.session?.id || '';
    const queueOwner = notebookExecutionOwner(options.notebook);
    const onAnyMessage = (_: Kernel.IKernelConnection, args: Kernel.IAnyMessageArgs): void => {
      const message = args.msg;
      if (args.direction !== 'send' || message.header.msg_type !== 'execute_request' ||
          message.metadata.cellId !== options.cell.model.id) return;
      requestId = message.header.msg_id;
      const ambiguous = this.origins.has(requestId);
      this.origins.set(requestId, ambiguous ? null : {
        panel, notebook: options.notebook, cellId: options.cell.model.id, kernel: this.kernel,
        seenCommIds: new Set<string>(), seenRequests: new Map(), chainId, sessionId, queueOwner, handoffActive: true
      });
      this.kernel.anyMessage.disconnect(onAnyMessage);
    };
    this.kernel.anyMessage.connect(onAnyMessage);
    return () => {
      this.kernel.anyMessage.disconnect(onAnyMessage);
      const origin = this.origins.get(requestId);
      if (origin) origin.handoffActive = false;
      if (requestId) globalThis.setTimeout(() => this.origins.delete(requestId), 30_000);
    };
  }

  private onOpen(comm: Kernel.IComm, message: KernelMessage.ICommOpenMsg): void {
    const request = parseInsertRequest(message.content.data);
    const parentId = message.parent_header?.msg_id;
    const origin = typeof parentId === 'string' ? this.origins.get(parentId) : undefined;
    // Other Jupyter clients can receive the same IOPub comm. Only the client
    // that sent this exact execute_request may act or acknowledge it.
    if (!origin || origin.seenCommIds.has(comm.commId)) return;
    origin.seenCommIds.add(comm.commId);
    const fail = (text: string): void => {
      void comm.send({ ok: false, error: text }).done.catch(() => undefined);
    };
    if (!request || request.execute_request_id !== parentId ||
        request.source_cell_id !== origin.cellId) {
      fail('Invalid insert_tools request for the executing code cell.');
      return;
    }
    if (origin.panel.isDisposed || origin.panel.content.model !== origin.notebook ||
        origin.panel.sessionContext.session?.kernel !== origin.kernel) {
      fail('The originating notebook or kernel changed before insertion.');
      return;
    }
    const model = origin.notebook;
    const ids = Array.from({ length: model.cells.length }, (_, index) => model.cells.get(index).id);
    try {
      const index = insertionIndex(ids, origin.cellId, origin.lastInsertedId);
      model.sharedModel.insertCell(index, {
        cell_type: 'markdown', source: request.content, metadata: {}
      });
      const insertedId = model.cells.get(index).id;
      origin.lastInsertedId = insertedId;
      void comm.send({ ok: true, cell_id: insertedId }).done.catch(() => undefined);
    } catch (error) {
      fail(error instanceof Error ? error.message : 'Could not insert the Markdown cell.');
    }
  }

  private onHandoffOpen(comm: Kernel.IComm, message: KernelMessage.ICommOpenMsg): void {
    const request = parseExecutionHandoffRequest(message.content.data);
    const parentId = message.parent_header?.msg_id;
    const origin = typeof parentId === 'string' ? this.origins.get(parentId) : undefined;
    if (!origin || origin.seenCommIds.has(comm.commId)) return;
    origin.seenCommIds.add(comm.commId);
    const send = (receipt: Record<string, unknown>): void => { void comm.send(receipt as KernelMessage.ICommMsgMsg['content']['data']).done.catch(() => undefined); };
    if (!request || request.execute_request_id !== parentId || request.source_cell_id !== origin.cellId) {
      send({ ok: false, request_id: request?.request_id, error: 'Invalid execution handoff request for this code cell.' });
      return;
    }
    if (origin.panel.isDisposed || origin.panel.content.model !== origin.notebook ||
        origin.panel.sessionContext.session?.kernel !== origin.kernel) {
      send({ ok: false, request_id: request.request_id, error: 'Originating notebook or kernel changed.' });
      return;
    }
    if (!origin.handoffActive || !origin.queueOwner ||
        notebookExecutionOwner(origin.notebook) !== origin.queueOwner ||
        origin.panel.sessionContext.session?.id !== origin.sessionId) {
      send({ ok: false, request_id: request.request_id, error: 'The originating execution or session is no longer active.' });
      return;
    }
    const signature = JSON.stringify([request.operation, request.arguments]);
    const previous = origin.seenRequests.get(request.request_id);
    if (previous) {
      send(previous.signature === signature ? previous.receipt : { ok: false, request_id: request.request_id,
        error: 'Request ID was reused with different arguments.' });
      return;
    }
    const receipt = directHandoffHandler
      ? directHandoffHandler(origin.panel, origin.cellId, request, origin.chainId)
      : { ok: false, error: 'Execution handoff is unavailable.' };
    const full = { request_id: request.request_id, ...receipt };
    origin.seenRequests.set(request.request_id, { signature, receipt: full });
    send(full);
  }
}

const bridges = new WeakMap<Kernel.IKernelConnection, KernelInsertToolsBridge>();

/** Delegate normal execution after binding its outgoing request to a notebook. */
export function runTrackedStandardCell(
  options: INotebookCellExecutor.IRunCellOptions,
  panel: NotebookPanel | undefined,
  chainId?: string
): Promise<boolean> {
  const kernel = panel?.sessionContext.session?.kernel;
  const sessionId = panel?.sessionContext.session?.id;
  if (options.cell.model.type === 'code' && panel && kernel) {
    return serializeKernelExecution(kernel, () => {
      if (panel.isDisposed || panel.content.model !== options.notebook ||
          panel.sessionContext.session?.id !== sessionId ||
          panel.sessionContext.session?.kernel !== kernel) {
        throw new Error('Originating notebook or kernel changed before native execution.');
      }
      return runBoundStandardCell(options, panel, chainId);
    });
  }
  return runBoundStandardCell(options, panel, chainId);
}

function runBoundStandardCell(
  options: INotebookCellExecutor.IRunCellOptions,
  panel: NotebookPanel | undefined,
  chainId?: string
): Promise<boolean> {
  if (options.cell.model.type !== 'code' || !panel || panel.isDisposed) {
    return runStandardCell(options);
  }
  let cleanup: (() => void) | undefined;
  return runStandardCell({
    ...options,
    onCellExecutionScheduled: args => {
      options.onCellExecutionScheduled(args);
      // Native execution may have started a kernel just before this callback.
      const kernel = options.sessionContext?.session?.kernel;
      if (!kernel) return;
      let bridge = bridges.get(kernel);
      if (!bridge) {
        bridge = new KernelInsertToolsBridge(kernel);
        bridges.set(kernel, bridge);
      }
      cleanup = bridge.trackScheduled(options, panel, chainId);
      const mediaCleanup = trackBrowserMediaCell(options, panel, kernel);
      const insertionCleanup = cleanup;
      cleanup = () => { insertionCleanup?.(); mediaCleanup(); };
    }
  }).finally(() => cleanup?.());
}
