// Chặn mã màu viết cứng: màu chỉ được khai ở app/tokens.css. Chạy: npm run check:hex
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const webRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const roots = ["components", "features", "app", "lib"];
const skip = new Set(["app/tokens.css", "lib/api/schema.d.ts"]);
const rules = [
  [/#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b(?![\w-])/i, "mã hex"],
  [/\b(?:rgba?|hsla?|oklch)\(/i, "hàm màu"],
  [/\b(?:text|bg|border|fill|stroke|from|via|to|ring)-(?:white|black)\b/, "lớp white/black"],
];

let errors = 0;
for (const root of roots) {
  const dir = path.join(webRoot, root);
  const names = await readdir(dir, { recursive: true }).catch(() => []);
  for (const name of names.filter((item) => /\.(tsx?|css)$/.test(item))) {
    const relative = path.join(root, name).replaceAll("\\", "/");
    if (skip.has(relative)) continue;
    const lines = (await readFile(path.join(dir, name), "utf8")).split("\n");
    lines.forEach((line, index) => {
      for (const [pattern, label] of rules) {
        if (!pattern.test(line)) continue;
        errors += 1;
        console.error(`${relative}:${index + 1} ${label}: ${line.trim().slice(0, 120)}`);
      }
    });
  }
}
if (errors) process.exit(1);
console.log("Không có màu viết cứng");
