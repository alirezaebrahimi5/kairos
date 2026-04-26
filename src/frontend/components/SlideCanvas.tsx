"use client";

/**
 * Free-form canvas for a single slide — v1.
 *
 * Lets users drop text / image / shape elements onto the slide and
 * drag them around. Coordinates are stored as *percentages* so the
 * same slide scales cleanly between the editor and the thumbnail.
 *
 * Deliberately minimal — no snapping, no multi-select, no rotation.
 * Those are real features but the port here is the data model
 * (``SlideElement[]``) which is already flexible enough for all of
 * them without migration.
 */

import { useCallback, useRef, useState } from "react";
import type { Slide, SlideElement } from "@/lib/types";

type SlideCanvasProps = {
  slide: Slide;
  onChange: (patch: Partial<Slide>) => void;
  editable?: boolean;
};

function uid(): string {
  return (
    Date.now().toString(36) + Math.random().toString(36).slice(2, 6)
  ).toUpperCase();
}

export function SlideCanvas({ slide, onChange, editable = true }: SlideCanvasProps) {
  const canvasRef = useRef<HTMLDivElement | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const elements = slide.elements ?? [];

  const updateEl = useCallback(
    (id: string, patch: Partial<SlideElement>) => {
      onChange({
        elements: (slide.elements ?? []).map((el) =>
          el.id === id ? { ...el, ...patch } : el,
        ),
      });
    },
    [onChange, slide.elements],
  );

  const removeEl = useCallback(
    (id: string) => {
      onChange({
        elements: (slide.elements ?? []).filter((el) => el.id !== id),
      });
      setSelectedId(null);
    },
    [onChange, slide.elements],
  );

  const addText = () => {
    const el: SlideElement = {
      id: uid(),
      kind: "text",
      x: 10,
      y: 10,
      w: 40,
      h: 10,
      text: "New text",
      fontSize: 18,
    };
    onChange({ elements: [...elements, el] });
    setSelectedId(el.id);
  };

  const addShape = () => {
    const el: SlideElement = {
      id: uid(),
      kind: "shape",
      x: 20,
      y: 40,
      w: 30,
      h: 20,
      bg: "rgba(255,255,255,0.18)",
    };
    onChange({ elements: [...elements, el] });
    setSelectedId(el.id);
  };

  const addImage = () => {
    const src = window.prompt("Image URL");
    if (!src) return;
    const el: SlideElement = {
      id: uid(),
      kind: "image",
      x: 10,
      y: 10,
      w: 40,
      h: 30,
      src,
    };
    onChange({ elements: [...elements, el] });
    setSelectedId(el.id);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {editable && (
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn" type="button" onClick={addText}>
            + Text
          </button>
          <button className="btn" type="button" onClick={addShape}>
            + Shape
          </button>
          <button className="btn" type="button" onClick={addImage}>
            + Image
          </button>
          {selectedId && (
            <button
              className="btn danger"
              type="button"
              onClick={() => removeEl(selectedId)}
            >
              Delete element
            </button>
          )}
        </div>
      )}
      <div
        ref={canvasRef}
        onMouseDown={(e) => {
          if (e.target === canvasRef.current) setSelectedId(null);
        }}
        style={{
          position: "relative",
          aspectRatio: "16 / 9",
          background: slide.background,
          borderRadius: 12,
          overflow: "hidden",
          border: "1px solid var(--border)",
          boxShadow: "var(--shadow-md)",
        }}
      >
        {elements.map((el) => (
          <CanvasElement
            key={el.id}
            element={el}
            selected={selectedId === el.id}
            editable={editable}
            canvasRef={canvasRef}
            onSelect={() => setSelectedId(el.id)}
            onChange={(patch) => updateEl(el.id, patch)}
          />
        ))}
      </div>
    </div>
  );
}

type CanvasElementProps = {
  element: SlideElement;
  selected: boolean;
  editable: boolean;
  canvasRef: React.RefObject<HTMLDivElement | null>;
  onSelect: () => void;
  onChange: (patch: Partial<SlideElement>) => void;
};

function CanvasElement({
  element,
  selected,
  editable,
  canvasRef,
  onSelect,
  onChange,
}: CanvasElementProps) {
  const dragState = useRef<{ offsetX: number; offsetY: number } | null>(null);

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!editable) return;
    e.stopPropagation();
    onSelect();
    if ((e.target as HTMLElement).tagName === "TEXTAREA") return;
    const rect = canvasRef.current?.getBoundingClientRect();
    if (!rect) return;
    const startX = e.clientX;
    const startY = e.clientY;
    const startPctX = element.x;
    const startPctY = element.y;
    dragState.current = { offsetX: startX, offsetY: startY };
    e.currentTarget.setPointerCapture(e.pointerId);
    const move = (ev: PointerEvent) => {
      const dx = ((ev.clientX - startX) / rect.width) * 100;
      const dy = ((ev.clientY - startY) / rect.height) * 100;
      onChange({
        x: Math.max(0, Math.min(100 - element.w, startPctX + dx)),
        y: Math.max(0, Math.min(100 - element.h, startPctY + dy)),
      });
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  const baseStyle: React.CSSProperties = {
    position: "absolute",
    left: `${element.x}%`,
    top: `${element.y}%`,
    width: `${element.w}%`,
    height: `${element.h}%`,
    outline: selected ? "2px solid var(--accent, #1a73e8)" : "none",
    outlineOffset: 2,
    cursor: editable ? "move" : "default",
    userSelect: "none",
  };

  if (element.kind === "text") {
    return (
      <div style={baseStyle} onPointerDown={onPointerDown}>
        <textarea
          value={element.text ?? ""}
          onChange={(e) => onChange({ text: e.target.value })}
          readOnly={!editable}
          style={{
            width: "100%",
            height: "100%",
            border: "none",
            background: "transparent",
            color: element.color ?? "inherit",
            fontSize: element.fontSize ?? 16,
            fontWeight: element.fontWeight ?? 500,
            padding: 4,
            resize: "none",
            outline: "none",
            font: "inherit",
            lineHeight: 1.3,
          }}
        />
      </div>
    );
  }

  if (element.kind === "image") {
    return (
      <div style={baseStyle} onPointerDown={onPointerDown}>
        {element.src ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={element.src}
            alt=""
            style={{ width: "100%", height: "100%", objectFit: "cover", pointerEvents: "none" }}
            draggable={false}
          />
        ) : null}
      </div>
    );
  }

  // shape
  return (
    <div
      style={{
        ...baseStyle,
        background: element.bg ?? "rgba(255,255,255,0.18)",
        borderRadius: 8,
      }}
      onPointerDown={onPointerDown}
    />
  );
}
