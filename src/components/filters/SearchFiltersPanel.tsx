import type { IndexedFolder } from "../../contracts/types";

import "./filters.css";

export interface SearchFilterValues {
  readonly minSimilarity: number;

  readonly folderIds: readonly string[];

  readonly minWidth: string;

  readonly maxWidth: string;

  readonly minHeight: string;

  readonly maxHeight: string;

  readonly modifiedAfter: string;

  readonly modifiedBefore: string;
}

interface SearchFiltersPanelProps {
  readonly folders: readonly IndexedFolder[];

  readonly value: SearchFilterValues;

  readonly disabled: boolean;

  readonly onChange: (value: SearchFilterValues) => void;
}

export const DEFAULT_FILTERS: SearchFilterValues = {
  minSimilarity: 0,
  folderIds: [],
  minWidth: "",
  maxWidth: "",
  minHeight: "",
  maxHeight: "",
  modifiedAfter: "",
  modifiedBefore: "",
};

export function SearchFiltersPanel({
  folders,
  value,
  disabled,
  onChange,
}: SearchFiltersPanelProps) {
  const toggleFolder = (folderId: string): void => {
    const exists = value.folderIds.includes(folderId);

    onChange({
      ...value,

      folderIds: exists
        ? value.folderIds.filter((id) => id !== folderId)
        : [...value.folderIds, folderId],
    });
  };

  return (
    <details className={"search-filters"}>
      <summary>Filtros avanzados</summary>

      <div className={"filters-content"}>
        <div className={"filter-field " + "filter-field-wide"}>
          <label htmlFor={"minimum-similarity"}>Similitud mínima</label>

          <div className={"similarity-filter"}>
            <input
              id={"minimum-similarity"}
              type="range"
              min={0}
              max={100}
              step={1}
              value={value.minSimilarity}
              disabled={disabled}
              onChange={(event) => {
                onChange({
                  ...value,

                  minSimilarity: Number(event.currentTarget.value),
                });
              }}
            />

            <strong>{value.minSimilarity}%</strong>
          </div>
        </div>

        <fieldset className={"folder-filter"} disabled={disabled}>
          <legend>Carpetas</legend>

          {folders.length === 0 ? (
            <span className={"filter-empty"}>No hay carpetas indexadas.</span>
          ) : (
            folders.map((folder) => (
              <label key={folder.id}>
                <input
                  type="checkbox"
                  checked={value.folderIds.includes(folder.id)}
                  onChange={() => {
                    toggleFolder(folder.id);
                  }}
                />

                <span title={folder.absolutePath}>{folder.absolutePath}</span>
              </label>
            ))
          )}
        </fieldset>

        <div className={"dimensions-filter"}>
          <div className={"filter-field"}>
            <label htmlFor={"min-width"}>Anchura mínima</label>

            <input
              id="min-width"
              type="number"
              min={1}
              step={1}
              value={value.minWidth}
              disabled={disabled}
              onChange={(event) => {
                onChange({
                  ...value,

                  minWidth: event.currentTarget.value,
                });
              }}
            />
          </div>

          <div className={"filter-field"}>
            <label htmlFor={"max-width"}>Anchura máxima</label>

            <input
              id="max-width"
              type="number"
              min={1}
              step={1}
              value={value.maxWidth}
              disabled={disabled}
              onChange={(event) => {
                onChange({
                  ...value,

                  maxWidth: event.currentTarget.value,
                });
              }}
            />
          </div>

          <div className={"filter-field"}>
            <label htmlFor={"min-height"}>Altura mínima</label>

            <input
              id="min-height"
              type="number"
              min={1}
              step={1}
              value={value.minHeight}
              disabled={disabled}
              onChange={(event) => {
                onChange({
                  ...value,

                  minHeight: event.currentTarget.value,
                });
              }}
            />
          </div>

          <div className={"filter-field"}>
            <label htmlFor={"max-height"}>Altura máxima</label>

            <input
              id="max-height"
              type="number"
              min={1}
              step={1}
              value={value.maxHeight}
              disabled={disabled}
              onChange={(event) => {
                onChange({
                  ...value,

                  maxHeight: event.currentTarget.value,
                });
              }}
            />
          </div>
        </div>

        <div className={"dates-filter"}>
          <div className={"filter-field"}>
            <label htmlFor={"modified-after"}>Modificada desde</label>

            <input
              id={"modified-after"}
              type="date"
              value={value.modifiedAfter}
              disabled={disabled}
              onChange={(event) => {
                onChange({
                  ...value,

                  modifiedAfter: event.currentTarget.value,
                });
              }}
            />
          </div>

          <div className={"filter-field"}>
            <label htmlFor={"modified-before"}>Modificada hasta</label>

            <input
              id={"modified-before"}
              type="date"
              value={value.modifiedBefore}
              disabled={disabled}
              onChange={(event) => {
                onChange({
                  ...value,

                  modifiedBefore: event.currentTarget.value,
                });
              }}
            />
          </div>
        </div>

        <button
          className={"secondary-button"}
          type="button"
          disabled={disabled}
          onClick={() => {
            onChange(DEFAULT_FILTERS);
          }}
        >
          Restablecer filtros
        </button>
      </div>
    </details>
  );
}
