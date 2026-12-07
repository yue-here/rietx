// The rebuilt GUI's entry (WP-2215), served at /next beside today's page until
// the swap (WP-2214 § The swap). `app.css` first: the tokens and the registers
// the imported panels are drawn with; `next.css` then draws the frame, and
// `fonts.css` declares the faces it sets, which only this page loads.
import { mount } from "svelte";

import "../app.css";
import "./next.css";
import "./fonts.css";
import Frame from "./Frame.svelte";
import { FRAME_MIN } from "../lib/resize";

const target = document.getElementById("app")!;
// The window's floor is the graph strip's: narrower, the strip would clip its
// `?` box, so the page scrolls sideways instead (WP-2231 § Rulings 14). Stated
// once in `lib/resize.ts`; `next.css` reads it as `--frame-min-width`.
target.style.setProperty("--frame-min-width", `${FRAME_MIN.graphs}px`);

export default mount(Frame, { target });
