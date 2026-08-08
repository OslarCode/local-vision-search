import { invoke } from "@tauri-apps/api/core";

import { normalizeEngineError } from "./errors";

export async function invokeEngine<T>(
  command: string,
  args?: Record<string, unknown>,
): Promise<T> {
  try {
    return await invoke<T>(command, args);
  } catch (error: unknown) {
    throw normalizeEngineError(error);
  }
}
