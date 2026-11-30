/**
 * This route renders the standalone QuickBite welcome page for project reviewers.
 * PreviewPage provides the main landmark, a visible preview label, the welcome
 * heading, and a single menu card with a locally defined name and price. The
 * SampleDetails component supplies the card's keyboard-operable disclosure while
 * leaving the surrounding markup on the server. Tailwind utility classes define
 * the spacing, type hierarchy, and contrast without relying on external fonts,
 * images, or styles. The page is for a visual and interaction smoke test, not
 * ordering: it can be pre-rendered and opened directly without an authenticated
 * session, a catalogue service, or any application API request.
 */
import { SampleDetails } from './sample-details';

export default function PreviewPage() {
  return (
    <main className="mx-auto max-w-4xl px-4 py-10 sm:px-8 sm:py-16 lg:py-20">
      <header>
        <p className="inline-flex rounded-full bg-[#e4ebdb] px-3 py-1 text-sm font-semibold text-[#344a2f]">
          Frontend preview
        </p>
        <h1 className="mt-5 max-w-3xl break-words text-4xl font-bold leading-tight tracking-tight sm:text-6xl sm:leading-tight">
          Welcome to QuickBite
        </h1>
        <p className="mt-4 text-base text-[#535b4d] sm:text-lg">A quick look at the QuickBite experience.</p>
      </header>
      <article aria-labelledby="sample-item-name" className="mt-8 max-w-lg rounded-3xl border border-[#dce2d4] bg-white p-5 shadow-sm sm:mt-10 sm:p-8">
        <p className="text-sm font-semibold uppercase tracking-wider text-[#435c39]">Sample item</p>
        <div className="mt-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <h2 id="sample-item-name" className="text-2xl font-bold">Veg Wrap</h2>
          <p className="text-xl font-semibold tabular-nums">₹149</p>
        </div>
        <SampleDetails />
      </article>
    </main>
  );
}
