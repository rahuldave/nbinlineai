/** Textual view of one execute_request's IOPub stream. Rich output stays in the cell. */
export class ExecutionRequestIdentity {
  messageId = '';
  source: string | null = null;

  capture(messageId: string, source: unknown): void {
    if (this.messageId) return;
    this.messageId = messageId;
    this.source = typeof source === 'string' ? source : null;
  }
}

export class ExecutionTextCollector {
  private fragments: Array<{ id?: string; text: string }> = [];
  private pendingClear = false;
  private clipped = false;
  private readonly maxStoredChars = 64_000;
  richOutputOmitted = false;

  accept(kind: string, content: Record<string, unknown>): void {
    if (kind === 'clear_output') {
      if (content.wait === true) this.pendingClear = true;
      else { this.fragments = []; this.pendingClear = false; this.richOutputOmitted = false; this.clipped = false; }
      return;
    }
    if (this.pendingClear && ['stream', 'error', 'execute_result', 'display_data', 'update_display_data'].includes(kind)) {
      this.fragments = []; this.pendingClear = false; this.richOutputOmitted = false; this.clipped = false;
    }
    let fragment = '';
    if (kind === 'stream' && typeof content.text === 'string') fragment = content.text;
    else if (kind === 'error') fragment = `${String(content.ename || 'Error')}: ${String(content.evalue || '')}\n`;
    else if (['execute_result', 'display_data', 'update_display_data'].includes(kind)) {
      const data = content.data as Record<string, unknown> | undefined;
      const plain = data?.['text/plain'];
      fragment = typeof plain === 'string' ? `${plain}\n` : '';
      if (data && Object.keys(data).some(mime => mime !== 'text/plain')) this.richOutputOmitted = true;
    }
    const transient = content.transient as Record<string, unknown> | undefined;
    const displayId = transient?.display_id;
    if (kind === 'update_display_data' && typeof displayId === 'string') {
      const matches = this.fragments.filter(item => item.id === displayId);
      if (matches.length) {
        for (const item of matches) item.text = '';
        for (const item of matches) item.text = this.bounded(fragment);
        return;
      }
      return; // An update to a display from another execution is not a new output.
    }
    const identifiedDisplay = ['display_data', 'execute_result'].includes(kind) && typeof displayId === 'string';
    if (!fragment && !identifiedDisplay) return;
    const text = this.bounded(fragment);
    const previous = this.fragments[this.fragments.length - 1];
    if (kind === 'stream' && previous && previous.id === undefined) previous.text += text;
    else if (this.fragments.length < 256) {
      this.fragments.push({ id: typeof displayId === 'string' ? displayId : undefined, text });
    } else this.clipped = true;
  }

  private bounded(text: string): string {
    const remaining = Math.max(0, this.maxStoredChars - this.fragments.reduce((sum, item) => sum + item.text.length, 0));
    this.clipped ||= text.length > remaining;
    const result = text.slice(0, remaining);
    return /[\uD800-\uDBFF]$/.test(result) ? result.slice(0, -1) : result;
  }

  snapshot(limit = 8000): { text: string; truncated: boolean; rich_output_omitted: boolean } {
    const joined = this.fragments.map(item => item.text).join('');
    const excerpt = joined.slice(0, limit);
    return { text: /[\uD800-\uDBFF]$/.test(excerpt) ? excerpt.slice(0, -1) : excerpt,
      truncated: this.clipped || joined.length > limit,
      rich_output_omitted: this.richOutputOmitted };
  }
}
