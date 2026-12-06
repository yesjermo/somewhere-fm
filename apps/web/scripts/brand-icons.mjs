// Renders every raster brand asset from the master SVGs in packages/design-system/brand.
// Run from apps/web:  npm run brand:icons
// Writes: app/icon.svg, app/favicon.ico, app/apple-icon.png, app/opengraph-image.png,
//         public/icon-192.png, public/icon-512.png, public/icon-maskable-512.png
import { readFile, writeFile, copyFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";
import sharp from "sharp";

const here = path.dirname(fileURLToPath(import.meta.url));
const web = path.resolve(here, "..");
const brand = path.resolve(web, "../../packages/design-system/brand");
const PAPER = "#F8F8F4";

const markBody = (await readFile(path.join(brand, "mark.svg"), "utf8"))
  .replace(/^[\s\S]*?<svg[^>]*>/, "")
  .replace(/<\/svg>\s*$/, "")
  .replace(/<!--[\s\S]*?-->/g, "");

/** Full-bleed square with the mark centred at `scale` of the box (for OS-masked icons). */
function tile(size, scale) {
  const m = size * scale;
  const off = (size - m) / 2;
  return Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
    <rect width="${size}" height="${size}" fill="${PAPER}"/>
    <g transform="translate(${off} ${off}) scale(${m / 256})">${markBody}</g></svg>`);
}

async function png(svg, size, out) {
  await sharp(svg, { density: 384 }).resize(size, size).png().toFile(path.join(web, out));
  console.log("wrote", out);
}

/** ICO container holding PNG images (supported by every current browser). */
async function ico(svg, sizes, out) {
  const images = await Promise.all(sizes.map((s) => sharp(svg, { density: 384 }).resize(s, s).png().toBuffer()));
  const header = Buffer.alloc(6 + 16 * images.length);
  header.writeUInt16LE(0, 0);
  header.writeUInt16LE(1, 2);
  header.writeUInt16LE(images.length, 4);
  let offset = header.length;
  images.forEach((img, i) => {
    const e = 6 + i * 16;
    header.writeUInt8(sizes[i] >= 256 ? 0 : sizes[i], e);
    header.writeUInt8(sizes[i] >= 256 ? 0 : sizes[i], e + 1);
    header.writeUInt16LE(1, e + 4);
    header.writeUInt16LE(32, e + 6);
    header.writeUInt32LE(img.length, e + 8);
    header.writeUInt32LE(offset, e + 12);
    offset += img.length;
  });
  await writeFile(path.join(web, out), Buffer.concat([header, ...images]));
  console.log("wrote", out);
}

const iconSvg = await readFile(path.join(brand, "icon.svg"));
await copyFile(path.join(brand, "icon.svg"), path.join(web, "app/icon.svg"));
console.log("wrote app/icon.svg");
await ico(iconSvg, [16, 32, 48], "app/favicon.ico");
await png(tile(180, 0.78), 180, "app/apple-icon.png");
await png(tile(512, 0.78), 192, "public/icon-192.png");
await png(tile(512, 0.78), 512, "public/icon-512.png");
await png(tile(512, 0.6), 512, "public/icon-maskable-512.png"); // inside the 80% safe zone

const og = Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <rect width="1200" height="630" fill="${PAPER}"/>
  <path d="M-40 520 C 260 380, 520 640, 820 470 S 1180 420, 1260 300" stroke="#7954EC" stroke-width="3" fill="none" opacity="0.5"/>
  <g transform="translate(70 130) scale(${300 / 256})">${markBody}</g>
  <text x="400" y="290" font-family="Helvetica Neue, Arial" font-weight="500" font-size="96" letter-spacing="-3.5" fill="#222">somewhere</text>
  <circle cx="891" cy="282" r="9" fill="#7954EC"/>
  <text x="903" y="290" font-family="Helvetica Neue, Arial" font-weight="500" font-size="96" letter-spacing="-3.5" fill="#222">fm</text>
  <text x="404" y="352" font-family="Helvetica Neue, Arial" font-size="34" letter-spacing="-0.5" fill="#656565">someone, somewhere, listens like you.</text>
</svg>`);
await sharp(og).png().toFile(path.join(web, "app/opengraph-image.png"));
console.log("wrote app/opengraph-image.png");
