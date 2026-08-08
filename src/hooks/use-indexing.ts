import { useCallback, useEffect, useRef, useState } from "react";

import {
  cancelIndexingJob,
  getIndexingJob,
  startFolderIndexing,
  type IndexingJobResponse,
} from "../api/engine";

import type { IndexFolderRequest } from "../contracts/types";

const POLL_INTERVAL_MS = 700;

export interface UseIndexingResult {
  readonly job: IndexingJobResponse | null;

  readonly running: boolean;

  readonly error: string | null;

  readonly start: (request: IndexFolderRequest) => Promise<void>;

  readonly cancel: () => Promise<void>;

  readonly reset: () => void;
}

export function useIndexing(
  onCompleted: () => Promise<void>,
): UseIndexingResult {
  const [job, setJob] = useState<IndexingJobResponse | null>(null);

  const [error, setError] = useState<string | null>(null);

  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const activeJobIdRef = useRef<string | null>(null);

  const clearPolling = useCallback((): void => {
    if (timeoutRef.current !== null) {
      clearTimeout(timeoutRef.current);

      timeoutRef.current = null;
    }
  }, []);

  const pollJob = useCallback(
    async (jobId: string): Promise<void> => {
      try {
        const nextJob = await getIndexingJob(jobId);

        if (activeJobIdRef.current !== jobId) {
          return;
        }

        setJob(nextJob);

        if (nextJob.state === "completed") {
          activeJobIdRef.current = null;

          clearPolling();

          await onCompleted();

          return;
        }

        if (nextJob.state === "cancelled" || nextJob.state === "failed") {
          activeJobIdRef.current = null;

          clearPolling();

          if (nextJob.state === "failed") {
            setError(nextJob.error ?? "La indexación " + "ha fallado.");
          }

          await onCompleted();

          return;
        }

        timeoutRef.current = setTimeout(() => {
          void pollJob(jobId);
        }, POLL_INTERVAL_MS);
      } catch (caught: unknown) {
        activeJobIdRef.current = null;

        clearPolling();

        const message =
          caught instanceof Error
            ? caught.message
            : "No se pudo " + "consultar el " + "trabajo de " + "indexación.";

        setError(message);
      }
    },
    [clearPolling, onCompleted],
  );

  const start = useCallback(
    async (request: IndexFolderRequest): Promise<void> => {
      clearPolling();

      setError(null);
      setJob(null);

      try {
        const createdJob = await startFolderIndexing(request);

        setJob(createdJob);

        activeJobIdRef.current = createdJob.jobId;

        timeoutRef.current = setTimeout(() => {
          void pollJob(createdJob.jobId);
        }, POLL_INTERVAL_MS);
      } catch (caught: unknown) {
        activeJobIdRef.current = null;

        const message =
          caught instanceof Error
            ? caught.message
            : "No se pudo " + "iniciar la " + "indexación.";

        setError(message);
      }
    },
    [clearPolling, pollJob],
  );

  const cancel = useCallback(async (): Promise<void> => {
    const jobId = activeJobIdRef.current;

    if (jobId === null) {
      return;
    }

    try {
      await cancelIndexingJob(jobId);

      clearPolling();

      const finalJob = await getIndexingJob(jobId);

      setJob(finalJob);

      activeJobIdRef.current = null;

      await onCompleted();
    } catch (caught: unknown) {
      const message =
        caught instanceof Error
          ? caught.message
          : "No se pudo " + "cancelar la " + "indexación.";

      setError(message);
    }
  }, [clearPolling, onCompleted]);

  const reset = useCallback((): void => {
    clearPolling();

    activeJobIdRef.current = null;

    setJob(null);
    setError(null);
  }, [clearPolling]);

  useEffect(() => {
    return () => {
      clearPolling();

      activeJobIdRef.current = null;
    };
  }, [clearPolling]);

  const running =
    job !== null && (job.state === "queued" || job.state === "running");

  return {
    job,
    running,
    error,
    start,
    cancel,
    reset,
  };
}
