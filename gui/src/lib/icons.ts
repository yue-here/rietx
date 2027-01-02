/** The window's icons for its tabs, its status bar and the Peaks windows (WP-2410,
 * WP-2436), one stroked set in a 16-unit box (`gui/STYLE.md` § Components). Interactive is an S-curve
 * with a handle on it, since many programs use sliders for settings, and
 * Parameters is a table, because its panel is one (Yue 2026-12-21). Drawn by
 * `next/Icon.svelte`.
 */
export const ICONS = {
  // the project bar
  projects: "M1.5 3h4.7l1.5 2h6.8v8h-13z",
  // the graphs
  pattern: "M1.5 13.5h1.7L4.5 8l1.3 5.5h1L8.3 2l1.5 11.5h1L12 10l1.2 3.5h1.3",
  peaks: "M1.5 13.5c3.6 0 4-11 6.5-11s2.9 11 6.5 11",
  background: "M1.5 9.5c4 .3 8 1.6 13 4M4.5 7C6.6 7 6.6 2 8.2 2s1.7 6.4 3.6 7.2",
  structure: "M8 1.8 13.5 4.9v6.2L8 14.2 2.5 11.1V4.9zM2.5 4.9 8 8l5.5-3.1M8 8v6.2",
  trends: "M1.5 1.5v13h13M4 11l3-3.5 2.5 2 4-5.5",
  map: "M2 2.5h12v11H2zM5 2.5c0 4.5 2 6.5 2 11M9 2.5c0 4.5 2 6.5 2 11",
  // the model
  params: "M2 2.5h12v11H2zM2 6h12M2 9.75h12M9 2.5v11",
  interactive: "M1.5 13.2c3 0 4-1.2 4.9-3.3M9.6 6.1c.9-2.1 1.9-3.3 4.9-3.3M8 6.1a1.9 1.9 0 1 0 0 3.8 1.9 1.9 0 0 0 0-3.8",
  plan: "M6.5 3.5h8M6.5 8h8M6.5 12.5h8M1.5 3.5l1.2 1.2 2-2.4M1.5 8l1.2 1.2 2-2.4M1.5 12.5l1.2 1.2 2-2.4",
  text: "M5 4 1.5 8 5 12M11 4l3.5 4-3.5 4M9.3 2.8 6.7 13.2",
  // a clock: the past, as VS Code's Timeline and git panels draw it
  history: "M8 1.8a6.2 6.2 0 1 0 0 12.4A6.2 6.2 0 0 0 8 1.8M8 4.4V8l2.6 1.8",
  // the status bar
  console: "M2.5 3.5l4 4-4 4M8.5 12h5",
  error: "M8 1.8a6.2 6.2 0 1 0 0 12.4A6.2 6.2 0 0 0 8 1.8M5.8 5.8l4.4 4.4M10.2 5.8l-4.4 4.4",
  warning: "M8 2.2 14.3 13.3H1.7zM8 6.5v3.2M8 11.3v.3",
  // a Peaks window: kept on its peak, or removed
  pin: "M5.5 1.7h5M6.3 1.7v4.6L4 9.3h8L9.7 6.3V1.7M8 9.3v5",
  remove: "M4.5 4.5l7 7M11.5 4.5l-7 7",
} as const;
export type IconName = keyof typeof ICONS;
