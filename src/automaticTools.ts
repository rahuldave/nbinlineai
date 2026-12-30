export type AutomaticToolProfile = 'core' | 'agent' | 'none';
export type ServerFileScope = 'notebook' | 'project';

export interface AutomaticToolDefaults {
  autoTools?: AutomaticToolProfile;
  autoMedia?: boolean;
  serverScope?: ServerFileScope;
}

export interface AutomaticToolRequest {
  auto_tools: AutomaticToolProfile;
  auto_media: boolean;
  server_scope: ServerFileScope;
}

export function automaticToolProfile(value: unknown): AutomaticToolProfile {
  return value === 'agent' || value === 'none' ? value : 'core';
}

export function serverFileScope(value: unknown): ServerFileScope {
  return value === 'project' ? 'project' : 'notebook';
}

/** Missing notebook choices inherit the user profile without changing notebook metadata. */
export function resolveAutomaticTools(notebook: AutomaticToolDefaults, userProfile: unknown): AutomaticToolRequest {
  const override = notebook.autoTools;
  const auto_tools = override === 'core' || override === 'agent' || override === 'none'
    ? override : automaticToolProfile(userProfile);
  return {
    auto_tools,
    auto_media: auto_tools !== 'none' && notebook.autoMedia === true,
    server_scope: serverFileScope(notebook.serverScope)
  };
}

export interface UnavailableTool { name: string; reason: string }

export function unavailableTools(value: unknown): UnavailableTool[] {
  if (Array.isArray(value)) {
    return value.length <= 128 && value.every(item => item && typeof item === 'object' &&
      typeof item.name === 'string' && typeof item.reason === 'string') ? value as UnavailableTool[] : [];
  }
  if (value && typeof value === 'object') {
    const entries = Object.entries(value);
    return entries.length <= 128 && entries.every(([name, reason]) => name && typeof reason === 'string')
      ? entries.map(([name, reason]) => ({ name, reason: reason as string })) : [];
  }
  return [];
}
