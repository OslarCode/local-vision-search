import type {
  HealthResponse,
  ImageDimensions,
  IndexedFolder,
  IndexFolderRequest,
  IndexingProgress,
  IndexingSummary,
  JobState,
  SearchQuery,
  SearchResponse,
  UUID,
} from "../contracts/types";

import { invokeEngine } from "./client";

export interface EngineHealth {
  readonly status: "ok" | "degraded" | "error";

  readonly version: string;

  readonly modelLoaded: boolean;

  readonly vectorCount: number;

  readonly databaseReady: boolean;
}

export interface FolderListResponse {
  readonly folders: readonly IndexedFolder[];
}

export interface IndexingJobResponse {
  readonly jobId: UUID;

  readonly state: JobState;

  readonly createdAt: string;

  readonly progress: IndexingProgress | null;

  readonly summary: IndexingSummary | null;

  readonly error: string | null;
}

export interface QueryImagePreview {
  readonly dataUrl: string;

  readonly dimensions: ImageDimensions;
}

export async function getEngineHealth(): Promise<EngineHealth> {
  return invokeEngine<EngineHealth>("engine_health");
}

export async function listIndexedFolders(): Promise<FolderListResponse> {
  return invokeEngine<FolderListResponse>("list_folders");
}

export async function startFolderIndexing(
  request: IndexFolderRequest,
): Promise<IndexingJobResponse> {
  return invokeEngine<IndexingJobResponse>("start_indexing", {
    request,
  });
}

export async function getIndexingJob(
  jobId: UUID,
): Promise<IndexingJobResponse> {
  return invokeEngine<IndexingJobResponse>("get_indexing_job", {
    jobId,
  });
}

export async function cancelIndexingJob(jobId: UUID): Promise<void> {
  await invokeEngine("cancel_indexing_job", {
    jobId,
  });
}

export async function search(query: SearchQuery): Promise<SearchResponse> {
  return invokeEngine<SearchResponse>("search_images", {
    query,
  });
}

export async function removeIndexedFolder(folderId: UUID): Promise<void> {
  await invokeEngine("delete_folder", {
    folderId,
  });
}

export async function getImagePreview(imageId: UUID): Promise<string> {
  return invokeEngine<string>("image_preview", {
    imageId,
  });
}

export async function getQueryImagePreview(
  imagePath: string,
): Promise<QueryImagePreview> {
  return invokeEngine<QueryImagePreview>("query_image_preview", {
    imagePath,
  });
}

export type { HealthResponse };
