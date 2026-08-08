export class EngineError extends Error {
  public constructor(message: string) {
    super(message);

    this.name = "EngineError";
  }
}

export function normalizeEngineError(error: unknown): EngineError {
  if (error instanceof EngineError) {
    return error;
  }

  if (error instanceof Error) {
    return new EngineError(error.message);
  }

  if (typeof error === "string") {
    return new EngineError(error);
  }

  return new EngineError(
    "Se produjo un error desconocido al comunicarse con el engine.",
  );
}
