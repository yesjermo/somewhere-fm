import Link from "next/link";
import { Page, PageTitle } from "@/components/shell/AppShell";

const STATUS: [string, string][] = [
  ["works", "parallel lives matching (resonance v1), explanations, timelines, same-moment coincidences with a permutation test, six degrees"],
  ["works", "midnight radio check-in, seven match modes, presence over websockets"],
  ["works", "postcards with limits, accept/decline, block and report; music dna and posters; csv/json import; screenshot reading in the browser"],
  ["simulated", "every other listener you see. the demo world is ~1,100 generated people with fictional and real artist names. it is labelled wherever it appears"],
  ["works", "sign in with spotify (top artists, top songs and recent plays, read once; needs the server's spotify app credentials)"],
  ["not built", "apple music, last.fm and youtube music connections; campus email verification; concert-buddy matching; exchanging contact handles"],
];

export default function About() {
  return (
    <Page>
      <PageTitle eyebrow="about" title="someone, somewhere, listens like you.">
        somewhere.fm finds strangers whose listening moved like yours: the same small artists, found around the same time, played at the same hours of the night.
      </PageTitle>
      <div className="space-y-5 text-[16px] leading-relaxed max-w-2xl">
        <p>most music apps match you on what&apos;s popular this week. resonance, the engine underneath, looks at your whole history instead. it weights rare artists more than famous ones, compares how your taste changed month by month, and only shows a match when it works in both directions.</p>
        <p>it never plays, downloads or synchronises audio. it reads what you choose to share: favourites you type, a history file you export yourself, or a screenshot read on your own device.</p>
        <p>every number comes with its reasons, and every score says how much of it is based on real overlap (coverage) and when it&apos;s too thin to trust.</p>
      </div>
      <h2 className="meta mt-12 mb-3">what&apos;s real right now</h2>
      <ul className="space-y-3 max-w-2xl">
        {STATUS.map(([s, t]) => (
          <li key={t} className="flex gap-4 text-[14px]">
            <span className="meta w-20 shrink-0">{s}</span>
            <span>{t}</span>
          </li>
        ))}
      </ul>
      <div className="mt-10 flex flex-wrap gap-2">
        <Link href="/explorer" className="btn btn-ghost">see the math</Link>
        <Link href="/demo" className="btn btn-ghost">how the demo works</Link>
        <Link href="/campus" className="btn btn-ghost">campus</Link>
        <Link href="/archive" className="btn btn-ghost">archive</Link>
      </div>
    </Page>
  );
}
