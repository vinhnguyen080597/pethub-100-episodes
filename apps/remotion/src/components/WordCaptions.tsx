import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import type { CaptionWord } from "../lib/episode";
import { fontFamily } from "../lib/fonts";

const PAGE_MIN = 3;
const PAGE_MAX = 6;

const endsPhrase = (word: string): boolean => /[,.!?…]$/.test(word);

export const groupCaptionPages = (words: CaptionWord[]): CaptionWord[][] => {
  const pages: CaptionWord[][] = [];
  let current: CaptionWord[] = [];

  const flush = () => {
    if (current.length > 0) {
      pages.push(current);
      current = [];
    }
  };

  for (const word of words) {
    const shotChanged = current.length > 0 && current[0].shot_id !== word.shot_id;
    if (shotChanged) {
      flush();
    }
    current.push(word);
    if (current.length >= PAGE_MAX || (current.length >= PAGE_MIN && endsPhrase(word.word))) {
      flush();
    }
  }
  flush();
  return pages;
};

export const WordCaptions: React.FC<{
  words: CaptionWord[];
  position?: number;
}> = ({ words, position = 0.64 }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const pages = React.useMemo(() => groupCaptionPages(words), [words]);

  const activeIndex = pages.findIndex((page, index) => {
    const start = page[0]?.start_frame ?? 0;
    const nextStart = pages[index + 1]?.[0]?.start_frame;
    const end = nextStart ?? (page[page.length - 1]?.end_frame ?? 0) + 6;
    return frame >= start && frame < end;
  });
  const activePage = activeIndex >= 0 ? pages[activeIndex] : null;

  if (!activePage) {
    return null;
  }

  const pageStart = activePage[0].start_frame;
  const pageEnd =
    pages[activeIndex + 1]?.[0]?.start_frame ??
    activePage[activePage.length - 1].end_frame + 6;
  const opacity = interpolate(
    frame,
    [pageStart, pageStart + 3, Math.max(pageStart + 4, pageEnd - 3), pageEnd],
    [0, 1, 1, 0.15],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
  );

  const activeWordIndex = activePage.findIndex(
    (word) => frame >= word.start_frame && frame <= word.end_frame,
  );

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          left: 56,
          right: 160,
          top: Math.round(height * position),
          display: "flex",
          justifyContent: "center",
          opacity,
        }}
      >
        <div
          style={{
            maxWidth: width - 216,
            padding: "14px 22px",
            borderRadius: 18,
            backgroundColor: "rgba(8, 12, 22, 0.72)",
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "center",
            gap: "8px 10px",
          }}
        >
          {activePage.map((word, index) => {
            const active = index === activeWordIndex;
            return (
              <span
                key={`${word.shot_id}-${word.start_frame}-${word.word}`}
                style={{
                  fontFamily,
                  fontSize: 42,
                  fontWeight: 800,
                  lineHeight: 1.35,
                  color: active ? "#fde047" : "#f8fafc",
                  scale: active ? 1.06 : 1,
                  textShadow: "0 2px 10px rgba(0,0,0,0.55)",
                }}
              >
                {word.word}
              </span>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
