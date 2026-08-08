import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";

import {
  getEngineHealth,
  listIndexedFolders,
  type EngineHealth,
} from "../api/engine";

import type { IndexedFolder } from "../contracts/types";

interface AppStateContextValue {
  readonly health: EngineHealth | null;

  readonly folders: readonly IndexedFolder[];

  readonly loading: boolean;

  readonly error: string | null;

  readonly refresh: () => Promise<void>;
}

const AppStateContext = createContext<AppStateContextValue | null>(null);

export function AppStateProvider({ children }: PropsWithChildren) {
  const [health, setHealth] = useState<EngineHealth | null>(null);

  const [folders, setFolders] = useState<readonly IndexedFolder[]>([]);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);

    try {
      const [nextHealth, nextFolders] = await Promise.all([
        getEngineHealth(),
        listIndexedFolders(),
      ]);

      setHealth(nextHealth);

      setFolders(nextFolders.folders);
    } catch (caught: unknown) {
      const message =
        caught instanceof Error
          ? caught.message
          : "No se pudo conectar con el engine.";

      setError(message);

      setHealth(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const value = useMemo<AppStateContextValue>(
    () => ({
      health,
      folders,
      loading,
      error,
      refresh,
    }),
    [health, folders, loading, error, refresh],
  );

  return (
    <AppStateContext.Provider value={value}>
      {children}
    </AppStateContext.Provider>
  );
}

export function useAppState(): AppStateContextValue {
  const context = useContext(AppStateContext);

  if (context === null) {
    throw new Error("useAppState debe utilizarse dentro de AppStateProvider.");
  }

  return context;
}
