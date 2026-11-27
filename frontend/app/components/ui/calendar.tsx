/**
 * The month grid behind every date field.
 *
 * `react-day-picker` supplies the calendar logic — keyboard navigation, focus
 * management, the ARIA grid — and this file only dresses it in the brand
 * tokens. Weeks start on Monday because that is how Kenyan courts and the rest
 * of this product count them.
 */

import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
} from 'lucide-react';
import { DayPicker, type DayPickerProps } from 'react-day-picker';

import { cn } from '~/lib/utils';

/**
 * Paging month by month to reach 2019 is not navigation, so the caption is a
 * pair of dropdowns. The default span is wide enough for both directions a
 * date field gets used in — filtering last year's logs, or a date of birth —
 * and the year list runs newest first, since the dates people pick cluster
 * around now rather than around 1926. It stops at the current year: nothing
 * this product records — a log, a filing, a submission — happens later.
 */
const thisYear = new Date().getFullYear();

export function Calendar({
  className,
  classNames,
  captionLayout = 'dropdown',
  startMonth = new Date(thisYear - 100, 0),
  endMonth = new Date(thisYear, 11),
  reverseYears = true,
  ...props
}: DayPickerProps) {
  return (
    <DayPicker
      showOutsideDays
      weekStartsOn={1}
      captionLayout={captionLayout}
      startMonth={startMonth}
      endMonth={endMonth}
      reverseYears={reverseYears}
      className={cn('p-3', className)}
      classNames={{
        months: 'relative flex flex-col gap-4',
        month: 'space-y-3',
        nav: 'absolute inset-x-0 top-0 flex items-center justify-between',
        button_previous:
          'inline-flex h-7 w-7 items-center justify-center rounded-md text-brand-900/70 transition-colors hover:bg-brand-50 hover:text-brand-950 disabled:opacity-40',
        button_next:
          'inline-flex h-7 w-7 items-center justify-center rounded-md text-brand-900/70 transition-colors hover:bg-brand-50 hover:text-brand-950 disabled:opacity-40',
        month_caption: 'flex h-7 items-center justify-center',
        // Preflight makes SVGs block-level, and the caption dropdowns render
        // their chevron *inside* this label — without a flex row it wraps.
        caption_label:
          'inline-flex items-center gap-1 whitespace-nowrap text-sm font-medium text-brand-950',
        dropdowns: 'flex items-center gap-1',
        dropdown_root:
          'relative inline-flex items-center gap-0.5 rounded-md px-2 py-0.5 text-sm font-medium text-brand-950 transition-colors hover:bg-brand-50 focus-within:ring-2 focus-within:ring-brand-500/40',
        dropdown: 'absolute inset-0 cursor-pointer opacity-0',
        month_grid: 'w-full border-collapse',
        weekdays: 'flex',
        weekday:
          'w-9 text-[11px] font-semibold uppercase tracking-wide text-brand-900/65',
        week: 'mt-1 flex w-full',
        day: 'h-9 w-9 p-0 text-center text-sm',
        day_button:
          'h-9 w-9 rounded-md font-normal text-brand-900 transition-colors hover:bg-brand-50 hover:text-brand-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/40 disabled:cursor-not-allowed disabled:text-brand-900/25 disabled:hover:bg-transparent',
        today: 'font-semibold text-brand-700',
        selected:
          '[&>button]:bg-brand-700 [&>button]:text-white [&>button]:hover:bg-brand-800 [&>button]:hover:text-white',
        outside: 'text-brand-900/65',
        disabled: 'text-brand-900/25',
        hidden: 'invisible',
        ...classNames,
      }}
      components={{
        Chevron: ({ orientation, ...chevronProps }) => {
          // Also asked for by the caption dropdowns, which want it pointing
          // down — the month/year arrows are not the only chevrons here.
          const Icon =
            orientation === 'left'
              ? ChevronLeft
              : orientation === 'up'
                ? ChevronUp
                : orientation === 'down'
                  ? ChevronDown
                  : ChevronRight;
          return (
            <Icon
              className={cn(
                orientation === 'up' || orientation === 'down'
                  ? 'h-3.5 w-3.5 text-brand-900/65'
                  : 'h-4 w-4'
              )}
              {...chevronProps}
            />
          );
        },
      }}
      {...props}
    />
  );
}
