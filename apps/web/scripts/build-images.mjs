// Chuyển ảnh thiết kế (docs/thiet-ke/anh) sang WebP trong public/images. Chạy: npm run images
import { mkdir, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const webRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const source = path.resolve(webRoot, "../../docs/thiet-ke/anh");
const target = path.join(webRoot, "public/images");

// Tiền tố tên tệp gốc → thư mục đích và bề rộng tối đa.
const groups = {
  doctor: { dir: "doctors", width: 720 },
  article: { dir: "articles", width: 1200 },
  facility: { dir: "facility", width: 1600 },
  hero: { dir: "hero", width: 1800 },
};

for (const file of (await readdir(source)).filter((name) => name.endsWith(".png"))) {
  const [prefix, ...rest] = path.basename(file, ".png").split("-");
  const group = groups[prefix];
  if (!group) throw new Error(`Chưa biết xếp ảnh ${file} vào thư mục nào`);
  const dir = path.join(target, group.dir);
  await mkdir(dir, { recursive: true });
  const out = path.join(dir, `${rest.join("-")}.webp`);
  const info = await sharp(path.join(source, file))
    .resize({ width: group.width, withoutEnlargement: true })
    .webp({ quality: 82 })
    .toFile(out);
  console.log(`${path.relative(webRoot, out)} ${info.width}x${info.height} ${Math.round(info.size / 1024)} KB`);
}
