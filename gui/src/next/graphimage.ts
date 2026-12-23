/** A canvas-drawn series graph as a picture (WP-2243 task 16): Trends and Map
 *  paint themselves again offscreen, at twice the page's pixels, so a figure
 *  carries none of the pointer's marks and no screen's resolution. */
import type { MenuEntry } from "./Menu.svelte";

/** The right-click menu both graphs open, in the Structure graph's words. */
export const IMAGE_ITEMS: MenuEntry[] = [
  { id: "save", label: "Save image…" },
  { id: "copy", label: "Copy image" },
];

/** A picture's pixels per CSS pixel. */
export const IMAGE_SCALE = 2;

/** An opaque canvas of `w` × `h` CSS pixels on `ground`, scaled for `paint`. */
export function picture(w: number, h: number, ground: string,
                        paint: (ctx: CanvasRenderingContext2D) => void): HTMLCanvasElement {
  const cv = document.createElement("canvas");
  cv.width = Math.round(w * IMAGE_SCALE);
  cv.height = Math.round(h * IMAGE_SCALE);
  const ctx = cv.getContext("2d")!;
  ctx.setTransform(IMAGE_SCALE, 0, 0, IMAGE_SCALE, 0, 0);
  ctx.fillStyle = ground;
  ctx.fillRect(0, 0, w, h);
  paint(ctx);
  return cv;
}

const blobOf = (cv: HTMLCanvasElement) => new Promise<Blob>((resolve, reject) =>
  cv.toBlob((b) => (b ? resolve(b) : reject(new Error("the browser made no PNG"))), "image/png"));

/** Carry out the menu's choice on a picture, and say what happened. */
export async function deliver(id: string, cv: HTMLCanvasElement, stem: string): Promise<string> {
  const size = `${cv.width} × ${cv.height} px`;
  try {
    const blob = blobOf(cv);
    if (id === "copy") {
      // the item takes the promise: Safari keeps the click's permission for
      // the write alone (`rxplot`'s copy)
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      return `# copied the ${stem} graph, ${size}`;
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await blob);
    link.download = `series-${stem}.png`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 0);
    return `# saved ${link.download}, ${size}`;
  } catch (exc) {
    return `# the image could not be ${id === "copy" ? "copied" : "saved"}: ${(exc as Error).message}`;
  }
}
