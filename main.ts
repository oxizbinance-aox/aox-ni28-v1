// NI28 v1 — "The World in One Day", Saturday 28 November 2026.
// The entry is a program that writes one image: it copies the newspaper
// page entry.png (drawn by draw_ni28.py, same folder) to the output dir.
// Paths resolve from this file, never from the working directory: the
// grader runs node main.ts from a sandbox whose cwd is not the repo.
//
// Local run: mkdir -p out && MAKEFUN_OUTPUT_DIR=out node main.ts

import { copyFileSync, readFileSync } from "node:fs";
import { join } from "node:path";

const here = new URL(".", import.meta.url);
const src = new URL("./entry.png", here);
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
const dst = join(outDir, "entry.png");

// Gate limits for this bounty (1 MiB, 1024x1024): refuse loudly, locally,
// before the server gate sees a bad file. The copy still happens so a
// local run shows the refusal instead of failing silently. A whole PNG
// also ends in an IEND chunk; a truncated file is refused the same way.
const bytes = readFileSync(src);
const tooBig = bytes.length > 1024 * 1024;
const isPng =
  bytes.length >= 24 &&
  bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47;
const width = isPng ? bytes.readUInt32BE(16) : 0;
const height = isPng ? bytes.readUInt32BE(20) : 0;
const hasIend =
  isPng &&
  bytes.length >= 12 &&
  bytes.readUInt32BE(bytes.length - 12) === 0 &&
  bytes.subarray(bytes.length - 8, bytes.length - 4).toString("latin1") === "IEND";
if (!isPng) console.error("entry.png: not a PNG");
if (!hasIend) console.error("entry.png: no IEND chunk, file looks truncated");
if (tooBig) console.error(`entry.png: ${bytes.length} bytes, over the 1 MiB cap`);
if (width > 1024 || height > 1024)
  console.error(`entry.png: ${width}x${height}, over the 1024x1024 cap`);
copyFileSync(src, dst);
console.log(`wrote ${dst} (${bytes.length} bytes, ${width}x${height})`);
