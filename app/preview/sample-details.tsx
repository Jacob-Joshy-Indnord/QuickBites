/**
 * This client component implements the only interactive control on the preview.
 * SampleDetails renders a native button and the associated fixture description.
 * React state starts collapsed and changes only when the button is activated.
 * The button's expanded attribute communicates the current state, and a stable
 * React identifier connects the button to the description it controls. The
 * hidden attribute removes collapsed content from view and from accessibility
 * navigation. Native button semantics support pointer and keyboard activation,
 * while focus-visible styling makes keyboard focus easy to locate. No navigation,
 * application requests, or persistent state are involved; the surrounding page
 * remains statically rendered.
 */
'use client';

import { useId, useState } from 'react';

export function SampleDetails() {
  const descriptionId = useId();
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="mt-6 border-t border-[#dce2d4] pt-5">
      <button
        type="button"
        aria-expanded={expanded}
        aria-controls={descriptionId}
        onClick={() => setExpanded((wasExpanded) => !wasExpanded)}
        className="inline-flex min-h-11 items-center gap-3 rounded-xl bg-[#e4ebdb] px-4 py-2 text-left font-semibold text-[#344a2f] hover:bg-[#d8e4ce] focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-4 focus-visible:outline-[#344a2f]"
      >
        Sample details
        <span aria-hidden="true" className="shrink-0 text-lg leading-none">{expanded ? '−' : '+'}</span>
      </button>
      <p id={descriptionId} hidden={!expanded} className="mt-4 text-[#535b4d]">
        A toasted wrap with grilled vegetables.
      </p>
    </div>
  );
}
