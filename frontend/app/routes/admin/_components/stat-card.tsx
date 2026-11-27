/**
 * One number, on any admin screen.
 *
 * Overview and Marketplace moderation each grew their own: an icon-chipped
 * card with the label on top, and a bare card with the number on top in a
 * lighter weight. Two conventions for the same object, three clicks apart
 * (M8). This is the Overview one, with the icon made optional and the
 * highlight the moderation queue needs folded in.
 */

import { Card, CardContent } from '~/components/ui/card';
import { cn } from '~/lib/utils';

interface StatCardProps {
  label: string;
  value: string;
  icon?: React.ComponentType<{ className?: string }>;
  helper?: string;
  accent?: string;
  /** Draws attention to a count that means work is waiting. */
  highlight?: boolean;
}

export function StatCard({
  label,
  value,
  icon: Icon,
  helper,
  accent = 'bg-brand-100 text-brand-700',
  highlight = false,
}: Readonly<StatCardProps>) {
  return (
    <Card
      className={cn(
        'border-brand-900/10',
        highlight && 'border-amber-300 bg-amber-50/50'
      )}
    >
      <CardContent className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-medium text-brand-900/65">{label}</p>
          <p className="mt-2 text-3xl font-semibold tracking-tight text-brand-950">
            {value}
          </p>
          {helper && <p className="mt-1 text-xs text-brand-900/65">{helper}</p>}
        </div>
        {Icon && (
          <span
            className={`flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-lg ${accent}`}
          >
            <Icon className="h-5 w-5" />
          </span>
        )}
      </CardContent>
    </Card>
  );
}
