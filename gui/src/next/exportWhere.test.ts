// @vitest-environment jsdom
/** Export and Save a copy start in the folder the server names: beside the
 *  project, or home where it may not write there (WP-1205's two roots). */
import { flushSync, mount, unmount } from "svelte";
import { afterEach, expect, it } from "vitest";
import FileMenu from "../panels/FileMenu.svelte";

let shown: any;
afterEach(() => { unmount(shown); document.body.innerHTML = ""; });

it.each([["/mnt/lab", "/mnt/lab"], ["/home/me", "/home/me"]])(
  "a project in /mnt/lab saved in %s suggests it", (saveIn, where) => {
    shown = mount(FileMenu, { target: document.body, props: {
      project: { path: "/mnt/lab/sample.rex", save_in: saveIn }, hasResult: true } });
    shown.startExport("cif");
    flushSync();
    const box = document.querySelector<HTMLInputElement>(".fm-dialog input[title^='Type the directory']");
    expect(box?.value).toBe(where);
  });
