/**
 * A date input that reads the same on every machine.
 *
 * Replaces `<input type="date">`, whose display format follows the browser's
 * locale: an admin on a US-configured machine was being shown `mm/dd/yyyy` for
 * a Kenyan product, and `08/03` is a different day depending on which half of
 * the world set up the laptop. The trigger here spells the month out.
 *
 * The value stays the ISO `yyyy-mm-dd` string the API expects, so callers keep
 * passing it straight to their query params.
 */

import { useState } from 'react';
import { CalendarDays, X } from 'lucide-react';

import { Calendar } from '~/components/ui/calendar';
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '~/components/ui/popover';
import { formatDate, parseISODate, toISODate } from '~/lib/utils/date';
import { cn } from '~/lib/utils';

export function DateField({
  id,
  value,
  onChange,
  placeholder = 'Any date',
  fromDate,
  toDate,
  allowFuture = false,
  className,
}: Readonly<{
  id?: string;
  /** `yyyy-mm-dd`, or null when unset. */
  value: string | null;
  onChange: (value: string | null) => void;
  placeholder?: string;
  /** Bounds, also `yyyy-mm-dd` — used to keep a range's ends in order. */
  fromDate?: string | null;
  toDate?: string | null;
  /**
   * Tomorrow onwards is off by default. Every date this product asks for has
   * already happened — a log, a filing, a submission — so a future one only
   * ever returns nothing. Pass this for a field that schedules something.
   */
  allowFuture?: boolean;
  className?: string;
}>) {
  const [open, setOpen] = useState(false);
  const selected = parseISODate(value);
  const earliest = parseISODate(fromDate);
  const today = new Date();
  const latest = parseISODate(toDate) ?? (allowFuture ? undefined : today);
  const outOfRange = [
    earliest ? { before: earliest } : null,
    latest ? { after: latest } : null,
  ].filter((matcher) => matcher !== null);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          id={id}
          type="button"
          className={cn(
            'flex h-9 w-full items-center gap-2 rounded-md border border-brand-900/15 bg-white px-3 text-left text-sm transition-colors hover:border-brand-900/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/30',
            selected ? 'text-brand-950' : 'text-brand-900/65',
            className
          )}
        >
          <CalendarDays className="h-4 w-4 shrink-0 text-brand-900/65" />
          <span className="flex-1 truncate">
            {selected ? formatDate(selected) : placeholder}
          </span>
          {selected && (
            /* A filter you cannot unset is a trap: the native input had a
               clear affordance and this has to keep one. */
            <span
              role="button"
              tabIndex={0}
              aria-label="Clear date"
              onClick={(event) => {
                event.stopPropagation();
                onChange(null);
              }}
              onKeyDown={(event) => {
                if (event.key !== 'Enter' && event.key !== ' ') return;
                event.preventDefault();
                event.stopPropagation();
                onChange(null);
              }}
              className="rounded p-0.5 text-brand-900/65 hover:bg-brand-50 hover:text-brand-950"
            >
              <X className="h-3.5 w-3.5" />
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-auto p-0">
        <Calendar
          mode="single"
          autoFocus
          selected={selected}
          defaultMonth={selected}
          disabled={outOfRange}
          onSelect={(date) => {
            onChange(date ? toISODate(date) : null);
            setOpen(false);
          }}
        />
      </PopoverContent>
    </Popover>
  );
}
