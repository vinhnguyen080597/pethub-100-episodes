import React from "react";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { fontFamily } from "../lib/fonts";

export const VET_DISCLAIMER =
  "Thông tin mang tính tham khảo, hỏi bác sĩ thú y trước khi dùng thuốc";

export const VetDisclaimer: React.FC = () => {
  const { height } = useVideoConfig();

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          left: 56,
          right: 160,
          top: Math.round(height * 0.735),
          textAlign: "center",
          fontFamily,
          fontSize: 22,
          fontWeight: 500,
          lineHeight: 1.4,
          color: "rgba(248, 250, 252, 0.82)",
          textShadow: "0 1px 8px rgba(0,0,0,0.65)",
        }}
      >
        {VET_DISCLAIMER}
      </div>
    </AbsoluteFill>
  );
};
