/** Keep native execution attribution unambiguous when notebook panels share a kernel. */
const executions = new WeakMap<object, Promise<void>>();

export function serializeKernelExecution(kernel: object, task: () => Promise<boolean>): Promise<boolean> {
  const previous = executions.get(kernel) || Promise.resolve();
  const result = previous.then(task);
  const tail = result.then(() => undefined, () => undefined);
  executions.set(kernel, tail);
  void tail.then(() => { if (executions.get(kernel) === tail) executions.delete(kernel); });
  return result;
}
