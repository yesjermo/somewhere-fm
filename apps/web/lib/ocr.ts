/** Pull "artist - title" / "title by artist" lines out of OCR text. */
export function parseOcrLines(text: string) {
  const out: { artist: string; title: string }[] = [];
  for (const raw of text.split(/\n+/)) {
    const line = raw.replace(/[•·|]+/g, " ").replace(/\s+/g, " ").trim();
    if (line.length < 4 || line.length > 120) continue;
    let m = line.match(/^(.+?)\s[-–—]\s(.+)$/);
    if (m) {
      out.push({ artist: m[1].trim().toLowerCase(), title: m[2].trim().toLowerCase() });
      continue;
    }
    m = line.match(/^(.+?)\sby\s(.+)$/i);
    if (m) out.push({ artist: m[2].trim().toLowerCase(), title: m[1].trim().toLowerCase() });
  }
  return out.slice(0, 20);
}
