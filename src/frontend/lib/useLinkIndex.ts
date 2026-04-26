"use client";

import { useMemo } from "react";
import { buildLinkIndex } from "./links";
import { useStore } from "./store";

export function useLinkIndex() {
  const { spaceData } = useStore();
  return useMemo(
    () => buildLinkIndex(spaceData.notes, spaceData.docs),
    [spaceData.notes, spaceData.docs],
  );
}
