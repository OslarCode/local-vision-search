export type UUID = string;
export type ISODateTime = string;

export type JsonPrimitive = string | number | boolean | null;

export type ErrorDetails = Readonly<Record<string, JsonPrimitive>>;

export const IMAGE_EXTENSIONS = [
  "jpg",
  "jpeg",
  "png",
  "webp",
  "gif",
  "bmp",
] as const;

export type ImageExtension = (typeof IMAGE_EXTENSIONS)[number];

export const IMAGE_FORMATS = ["jpeg", "png", "webp", "gif", "bmp"] as const;

export type ImageFormat = (typeof IMAGE_FORMATS)[number];

export type ImageStatus =
  | "discovered"
  | "valid"
  | "indexed"
  | "duplicate"
  | "corrupt"
  | "inaccessible"
  | "unsupported"
  | "deleted";

export type IndexingState =
  | "pending"
  | "scanning"
  | "hashing"
  | "extracting_metadata"
  | "embedding"
  | "persisting"
  | "completed"
  | "cancelled"
  | "failed";

export type SearchMode = "image" | "text";

export type SimilarityMetric = "cosine";

export type VectorIndexKind = "flat_ip" | "hnsw_ip";

export type ModelKind = "clip_vit_b32";

export type RuntimeProvider = "cpu" | "cuda" | "coreml";

export type JobState =
  "queued" | "running" | "completed" | "cancelled" | "failed";

export type SortDirection = "asc" | "desc";

export type SearchSort =
  "similarity" | "modified_at" | "file_size" | "width" | "height";

export type ErrorCode =
  | "validation_error"
  | "file_not_found"
  | "directory_not_found"
  | "permission_denied"
  | "unsupported_image"
  | "corrupt_image"
  | "file_too_large"
  | "model_unavailable"
  | "model_load_failed"
  | "embedding_failed"
  | "index_unavailable"
  | "index_corrupt"
  | "database_error"
  | "search_failed"
  | "indexing_failed"
  | "job_not_found"
  | "job_cancelled"
  | "internal_error";

export interface ImageDimensions {
  readonly width: number;
  readonly height: number;
}

export interface CropRegion {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}

export interface ImageMetadata {
  readonly id: UUID;
  readonly absolutePath: string;
  readonly fileName: string;
  readonly extension: ImageExtension;
  readonly format: ImageFormat;
  readonly mimeType: string;

  readonly dimensions: ImageDimensions;
  readonly fileSizeBytes: number;

  readonly modifiedAt: ISODateTime;
  readonly createdAt: ISODateTime | null;

  readonly sha256: string;
  readonly status: ImageStatus;

  readonly folderId: UUID;

  readonly indexedAt: ISODateTime | null;
  readonly embeddingVersion: string | null;
}

export interface IndexedFolder {
  readonly id: UUID;
  readonly absolutePath: string;

  readonly recursive: boolean;
  readonly followSymlinks: boolean;

  readonly createdAt: ISODateTime;
  readonly updatedAt: ISODateTime;

  readonly lastIndexedAt: ISODateTime | null;

  readonly imageCount: number;
  readonly active: boolean;
}

export interface EmbeddingDescriptor {
  readonly model: ModelKind;
  readonly modelVersion: string;
  readonly dimensions: number;
  readonly normalized: boolean;
  readonly runtimeProvider: RuntimeProvider;
}

export interface VectorIndexInfo {
  readonly kind: VectorIndexKind;
  readonly metric: SimilarityMetric;
  readonly dimensions: number;

  readonly totalVectors: number;

  readonly trained: boolean;
  readonly persisted: boolean;

  readonly indexPath: string;

  readonly createdAt: ISODateTime;
  readonly updatedAt: ISODateTime;
}

export interface SearchFilters {
  readonly folderIds?: readonly UUID[];

  readonly minSimilarity?: number;

  readonly minWidth?: number;
  readonly maxWidth?: number;

  readonly minHeight?: number;
  readonly maxHeight?: number;

  readonly minFileSizeBytes?: number;
  readonly maxFileSizeBytes?: number;

  readonly modifiedAfter?: ISODateTime;
  readonly modifiedBefore?: ISODateTime;

  readonly extensions?: readonly ImageExtension[];
}

export interface SearchQuery {
  readonly mode: SearchMode;

  readonly imagePath?: string;
  readonly text?: string;

  readonly crop?: CropRegion;

  readonly limit: number;

  readonly sortBy: SearchSort;
  readonly sortDirection: SortDirection;

  readonly filters?: SearchFilters;
}

export interface SimilarityExplanation {
  readonly metric: SimilarityMetric;

  readonly cosineSimilarity: number;

  readonly normalizedScore: number;

  readonly cropApplied: boolean;

  readonly model: ModelKind;
  readonly modelVersion: string;
}

export interface SearchResult {
  readonly rank: number;

  readonly image: ImageMetadata;

  readonly similarity: number;
  readonly distance: number;

  readonly explanation: SimilarityExplanation;
}

export interface SearchResponse {
  readonly queryId: UUID;

  readonly mode: SearchMode;

  readonly results: readonly SearchResult[];

  readonly totalCandidates: number;
  readonly returnedResults: number;

  readonly executionTimeMs: number;

  readonly embedding: EmbeddingDescriptor;
}

export interface IndexFolderRequest {
  readonly folderPath: string;

  readonly recursive: boolean;
  readonly followSymlinks: boolean;

  readonly forceReindex: boolean;
}

export interface RemoveFolderRequest {
  readonly folderId: UUID;
  readonly removeIndexedImages: boolean;
}

export interface IndexingJob {
  readonly jobId: UUID;

  readonly folderId: UUID;

  readonly state: JobState;

  readonly createdAt: ISODateTime;
  readonly startedAt: ISODateTime | null;
  readonly finishedAt: ISODateTime | null;
}

export interface IndexingProgress {
  readonly jobId: UUID;

  readonly folderId: UUID;

  readonly state: IndexingState;

  readonly progress: number;

  readonly discoveredFiles: number;
  readonly processedFiles: number;

  readonly indexedImages: number;
  readonly duplicateImages: number;

  readonly skippedImages: number;
  readonly failedImages: number;

  readonly currentPath: string | null;

  readonly startedAt: ISODateTime;

  readonly elapsedSeconds: number;
}

export interface IndexingFailure {
  readonly path: string;

  readonly code: ErrorCode;

  readonly message: string;
}

export interface IndexingSummary {
  readonly jobId: UUID;

  readonly folderId: UUID;

  readonly state: IndexingState;

  readonly discoveredFiles: number;

  readonly indexedImages: number;
  readonly updatedImages: number;
  readonly duplicateImages: number;

  readonly skippedImages: number;
  readonly failedImages: number;

  readonly failures: readonly IndexingFailure[];

  readonly startedAt: ISODateTime;
  readonly finishedAt: ISODateTime;

  readonly elapsedSeconds: number;
}

export interface DuplicateImage {
  readonly imageId: UUID;
  readonly absolutePath: string;
}

export interface DuplicateGroup {
  readonly sha256: string;

  readonly canonicalImageId: UUID;

  readonly duplicates: readonly DuplicateImage[];
}

export interface ModelStatus {
  readonly kind: ModelKind;

  readonly version: string;

  readonly loaded: boolean;

  readonly dimensions: number;

  readonly provider: RuntimeProvider;

  readonly quantized: boolean;

  readonly modelPath: string;

  readonly memoryUsageBytes: number | null;
}

export interface RuntimeCapabilities {
  readonly availableProviders: readonly RuntimeProvider[];

  readonly selectedProvider: RuntimeProvider;

  readonly logicalCpuCount: number;

  readonly totalMemoryBytes: number | null;

  readonly availableMemoryBytes: number | null;
}

export interface DatabaseStatistics {
  readonly indexedFolders: number;

  readonly indexedImages: number;

  readonly duplicateImages: number;

  readonly corruptImages: number;

  readonly vectors: number;

  readonly databaseSizeBytes: number;

  readonly vectorIndexSizeBytes: number;
}

export interface ApplicationStatus {
  readonly version: string;

  readonly ready: boolean;

  readonly databaseReady: boolean;
  readonly vectorIndexReady: boolean;
  readonly modelReady: boolean;

  readonly model: ModelStatus | null;

  readonly runtime: RuntimeCapabilities;

  readonly statistics: DatabaseStatistics;
}

export interface HealthResponse {
  readonly status: "ok" | "degraded" | "error";

  readonly version: string;

  readonly timestamp: ISODateTime;
}

export interface PublicConfiguration {
  readonly embeddingDimensions: number;

  readonly similarityMetric: SimilarityMetric;

  readonly vectorIndexKind: VectorIndexKind;

  readonly batchSize: number;

  readonly workerCount: number;

  readonly maxImageSizeBytes: number;

  readonly allowedExtensions: readonly ImageExtension[];

  readonly thumbnailsEnabled: boolean;

  readonly thumbnailMaxDimension: number;
}

export interface ApiError {
  readonly code: ErrorCode;

  readonly message: string;

  readonly details: ErrorDetails | null;

  readonly requestId: UUID | null;
}

export interface ApiErrorResponse {
  readonly error: ApiError;
}
