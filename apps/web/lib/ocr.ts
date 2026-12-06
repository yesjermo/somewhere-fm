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

const SIGNS = ["aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"];
const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const MONTH_RE = "(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)";
const HEADING = /^(top|your|their|listening|minutes|wrapped|twin|joined|member|since|age|sign|city|location|from|genre|artists?|songs?|tracks?)\b/i;

export interface TwinCardGuess {
  city?: string;
  country?: string;
  age?: number;
  zodiac?: string;
  joined?: string; // YYYY or YYYY-MM
  artists?: string[];
  genre?: string;
}

function tidy(s: string) {
  return s.replace(/[•·|*#"“”]+/g, " ").replace(/\s+/g, " ").trim();
}

function stripRank(s: string) {
  return tidy(s.replace(/^\s*(?:#?\d{1,2}[.)]?|[-–—])\s+/, ""));
}

/**
 * Best-effort reading of a year-end "twin" card from OCR text. We don't know the exact card
 * layout, so every field is a guess the person reviews before it's used. Lines are matched by
 * label ("joined", "age", "top artists"…) or by shape ("29 years old", "October 2018").
 */
export function parseWrappedTwin(text: string): TwinCardGuess {
  const lines = text.split(/\n+/).map(tidy).filter((l) => l.length > 0 && l.length < 120);
  const all = lines.join("\n");
  const lower = all.toLowerCase();
  const out: TwinCardGuess = {};

  const sign = SIGNS.find((s) => new RegExp(`\\b${s}\\b`, "i").test(lower));
  if (sign) out.zodiac = sign;

  const age =
    lower.match(/\b(\d{2})\s*(?:yo|y\/o|y\.o\.|years?\s*old|yrs?\s*old)\b/) ??
    lower.match(/\bage[d]?\s*:?\s*(\d{2})\b/) ??
    lower.match(/\b(\d{2})\s*,\s*[a-z]/); // "29, Capricorn"
  if (age) {
    const n = Number(age[1]);
    if (n >= 13 && n <= 99) out.age = n;
  }

  const joined =
    lower.match(new RegExp(`(?:joined|member since|since|listening since|on spotify since)\\s*:?\\s*(?:in\\s+)?${MONTH_RE}?\\.?\\s*(20\\d{2})`)) ??
    lower.match(new RegExp(`${MONTH_RE}\\.?\\s+(20\\d{2})`));
  if (joined) {
    const year = joined[2];
    const m = joined[1] ? MONTHS.indexOf(joined[1].slice(0, 3)) + 1 : 0;
    out.joined = m > 0 ? `${year}-${String(m).padStart(2, "0")}` : year;
  }

  const place = all.match(/\b(?:[Ff]rom|[Ll]ives in|[Bb]ased in|[Ll]ocated in|[Ll]ocation|[Cc]ity|in)\s*:?\s+([A-Z][\p{L}.' -]{1,40}?)(?:\s*,\s*([A-Z][\p{L}.' -]{1,40}))?(?=\s*(?:$|[\n.!?,]|\d|(?:and|who|age|joined|since)\b))/mu);
  if (place) {
    out.city = place[1].trim();
    if (place[2] && !SIGNS.includes(place[2].trim().toLowerCase())) out.country = place[2].trim();
  }

  const genre = all.match(/\btop genre\s*:?\s*([^\n]{2,40})/i);
  if (genre) out.genre = genre[1].trim().toLowerCase();

  const head = lines.findIndex((l) => /\btop artists?\b/i.test(l));
  if (head >= 0) {
    const inline = lines[head].replace(/.*\btop artists?\b\s*:?\s*/i, "");
    const pool = inline ? inline.split(/,|\s{2,}/) : [];
    for (const l of lines.slice(head + 1)) {
      if (pool.length >= 5 || HEADING.test(stripRank(l))) break;
      pool.push(l);
    }
    const artists = pool.map(stripRank).filter((a) => a.length >= 2 && a.length <= 60 && !/^\d+$/.test(a)).map((a) => a.toLowerCase());
    if (artists.length) out.artists = [...new Set(artists)].slice(0, 5);
  }
  return out;
}
