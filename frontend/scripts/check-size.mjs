import fs from "node:fs";
import path from "node:path";

const brPath = path.resolve("..", "custom_components", "gamesfree", "static", "panel", "gamesfree-panel.js.br");
const gzPath = path.resolve("..", "custom_components", "gamesfree", "static", "panel", "gamesfree-panel.js.gz");
const jsPath = path.resolve("..", "custom_components", "gamesfree", "static", "panel", "gamesfree-panel.js");

const brKb = fs.statSync(brPath).size / 1024;
const gzKb = fs.statSync(gzPath).size / 1024;
const jsKb = fs.statSync(jsPath).size / 1024;

console.log(`Bundle size: raw=${jsKb.toFixed(2)} KB, gzip=${gzKb.toFixed(2)} KB, brotli=${brKb.toFixed(2)} KB`);
if (brKb > 75) {
  console.error(`ERROR: Brotli size ${brKb.toFixed(2)} KB exceeds 75 KB budget!`);
  process.exit(1);
}
