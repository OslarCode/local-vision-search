import { useCallback, useRef, useState, type PointerEvent } from "react";

import type { CropRegion, ImageDimensions } from "../../contracts/types";

import "./crop.css";

interface NormalizedRegion {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}

interface Point {
  readonly x: number;
  readonly y: number;
}

interface CropSelectorProps {
  readonly source: string;

  readonly dimensions: ImageDimensions;

  readonly value: CropRegion | null;

  readonly disabled: boolean;

  readonly onChange: (crop: CropRegion | null) => void;
}

function clamp(value: number): number {
  return Math.max(0, Math.min(1, value));
}

function regionToCrop(
  region: NormalizedRegion,
  dimensions: ImageDimensions,
): CropRegion {
  const x = Math.floor(region.x * dimensions.width);

  const y = Math.floor(region.y * dimensions.height);

  const right = Math.ceil((region.x + region.width) * dimensions.width);

  const bottom = Math.ceil((region.y + region.height) * dimensions.height);

  return {
    x,
    y,
    width: Math.max(1, right - x),
    height: Math.max(1, bottom - y),
  };
}

export function CropSelector({
  source,
  dimensions,
  value,
  disabled,
  onChange,
}: CropSelectorProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  const [start, setStart] = useState<Point | null>(null);

  const [selection, setSelection] = useState<NormalizedRegion | null>(null);

  const getPoint = useCallback(
    (event: PointerEvent<HTMLDivElement>): Point | null => {
      const element = containerRef.current;

      if (element === null) {
        return null;
      }

      const rect = element.getBoundingClientRect();

      if (rect.width <= 0 || rect.height <= 0) {
        return null;
      }

      return {
        x: clamp((event.clientX - rect.left) / rect.width),

        y: clamp((event.clientY - rect.top) / rect.height),
      };
    },
    [],
  );

  const handlePointerDown = useCallback(
    (event: PointerEvent<HTMLDivElement>): void => {
      if (disabled) {
        return;
      }

      const point = getPoint(event);

      if (point === null) {
        return;
      }

      event.currentTarget.setPointerCapture(event.pointerId);

      setStart(point);

      setSelection({
        x: point.x,
        y: point.y,
        width: 0,
        height: 0,
      });

      onChange(null);
    },
    [disabled, getPoint, onChange],
  );

  const handlePointerMove = useCallback(
    (event: PointerEvent<HTMLDivElement>): void => {
      if (disabled || start === null) {
        return;
      }

      const point = getPoint(event);

      if (point === null) {
        return;
      }

      const left = Math.min(start.x, point.x);

      const top = Math.min(start.y, point.y);

      const right = Math.max(start.x, point.x);

      const bottom = Math.max(start.y, point.y);

      setSelection({
        x: left,
        y: top,
        width: right - left,
        height: bottom - top,
      });
    },
    [disabled, getPoint, start],
  );

  const handlePointerUp = useCallback((): void => {
    if (selection === null || start === null) {
      setStart(null);

      return;
    }

    setStart(null);

    if (selection.width < 0.01 || selection.height < 0.01) {
      setSelection(null);
      onChange(null);

      return;
    }

    onChange(regionToCrop(selection, dimensions));
  }, [dimensions, onChange, selection, start]);

  const reset = useCallback((): void => {
    setStart(null);
    setSelection(null);
    onChange(null);
  }, [onChange]);

  return (
    <div className={"crop-selector"}>
      <div className={"crop-selector-heading"}>
        <div>
          <strong>Región de búsqueda</strong>

          <span>Arrastra sobre la imagen para seleccionar una zona.</span>
        </div>

        <button
          className={"secondary-button"}
          type="button"
          disabled={disabled || (selection === null && value === null)}
          onClick={reset}
        >
          Imagen completa
        </button>
      </div>

      <div
        ref={containerRef}
        className={disabled ? "crop-canvas " + "disabled" : "crop-canvas"}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
      >
        <img src={source} alt="Imagen de consulta" draggable={false} />

        {selection !== null && (
          <>
            <div
              className={"crop-selection"}
              style={{
                left: `${selection.x * 100}%`,

                top: `${selection.y * 100}%`,

                width: `${selection.width * 100}%`,

                height: `${selection.height * 100}%`,
              }}
            />

            <div
              className={"crop-dim-background " + "crop-dim-top"}
              style={{
                height: `${selection.y * 100}%`,
              }}
            />

            <div
              className={"crop-dim-background " + "crop-dim-bottom"}
              style={{
                top: `${(selection.y + selection.height) * 100}%`,
              }}
            />

            <div
              className={"crop-dim-background " + "crop-dim-left"}
              style={{
                top: `${selection.y * 100}%`,

                width: `${selection.x * 100}%`,

                height: `${selection.height * 100}%`,
              }}
            />

            <div
              className={"crop-dim-background " + "crop-dim-right"}
              style={{
                top: `${selection.y * 100}%`,

                left: `${(selection.x + selection.width) * 100}%`,

                height: `${selection.height * 100}%`,
              }}
            />
          </>
        )}
      </div>

      <div className={"crop-details"}>
        <span>
          Original: {dimensions.width}×{dimensions.height}
        </span>

        <span>
          {value === null
            ? "Consulta: imagen completa"
            : `Crop: ${value.x},` +
              `${value.y} · ` +
              `${value.width}×` +
              `${value.height}`}
        </span>
      </div>
    </div>
  );
}
