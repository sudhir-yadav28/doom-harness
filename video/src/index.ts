import React from "react";
import { Composition, registerRoot } from "remotion";
import { Main } from "./Main";
import timeline from "../public/timeline.json";

const Root: React.FC = () =>
  React.createElement(Composition, {
    id: "Main", component: Main, durationInFrames: (timeline as any).total, fps: 30, width: 1920, height: 1080,
  });

registerRoot(Root);
