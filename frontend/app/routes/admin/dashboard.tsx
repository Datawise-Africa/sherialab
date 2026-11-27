import { useState } from 'react';
import {
  AlertCircle,
  MessageSquare,
  ThumbsDown,
  ThumbsUp,
  TrendingUp,
  UserCheck,
  Users,
  UserCog,
  UserPlus,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  useDashboardStatsQuery,
  useUsersOverviewQuery,
} from '~/features/admin';
import { Alert, AlertDescription } from '~/components/ui/alert';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '~/components/ui/card';
import { LoadingIndicator } from '~/components/loading-indicator';
import { StatCard } from './_components/stat-card';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '~/components/ui/select';
import type { DashboardStats } from '~/lib/schema/admin.schema';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';
import { parseISODate, toISODate } from '~/lib/utils/date';

export function meta() {
  return generateSEOTags({
    title: 'Admin Overview',
    description:
      'Aggregate chatbot usage and feedback analytics for Sheria Lab admins.',
  });
}

const numberFmt = new Intl.NumberFormat('en-US');

function formatDateLabel(iso: string) {
  const parts = iso.split('-');
  if (parts.length !== 3) return iso;
  const month = Number(parts[1]);
  const day = Number(parts[2]);
  if (Number.isNaN(month) || Number.isNaN(day)) return iso;
  const months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  return `${months[month - 1]} ${day}`;
}

function formatRatio(ratio: number | null) {
  if (ratio === null) return '—';
  return `${(ratio * 100).toFixed(1)}%`;
}

/**
 * The API returns only the days that have rows. Plotted straight, a quiet
 * Tuesday vanishes and the axis silently compresses — which is also why the
 * line chart rendered as unconnected dots. Fill the window first: every day
 * from start to end, zero where nothing was recorded.
 */
function fillWindow<T extends { date: string }>(
  points: ReadonlyArray<T>,
  startDate: string,
  endDate: string,
  blank: (date: string) => T
): T[] {
  const start = parseISODate(startDate);
  const end = parseISODate(endDate);
  if (!start || !end) return [...points];

  const byDate = new Map(points.map((point) => [point.date, point]));
  const filled: T[] = [];
  for (
    const cursor = new Date(start);
    cursor <= end;
    cursor.setDate(cursor.getDate() + 1)
  ) {
    const key = toISODate(cursor);
    filled.push(byDate.get(key) ?? blank(key));
  }
  return filled;
}

/**
 * A chart nobody has to see to read.
 *
 * recharts renders its SVG as `role="application"` holding unlabelled groups,
 * so a screen reader got the axis ticks and no values, and the tooltip — the
 * only place exact numbers existed — is mouse-only. Three things fix that, and
 * two of them help everyone:
 *
 *  - a **summary sentence** stating total, busiest day and daily average, so
 *    the point of the chart is in text rather than inferred from a shape;
 *  - a **visible Chart/Table switch**, because "the exact numbers" is a
 *    reasonable thing for any user to want and a keyboard user cannot hover;
 *  - the table stays in the accessibility tree while the chart is showing, so
 *    assistive tech reads the data without operating the switch first.
 */
function ChartFigure({
  title,
  summary,
  columns,
  rows,
  children,
}: Readonly<{
  title: string;
  summary: string;
  columns: string[];
  rows: { label: string; values: number[] }[];
  children: React.ReactNode;
}>) {
  const [view, setView] = useState<'chart' | 'table'>('chart');
  const showChart = view === 'chart';

  return (
    <figure className="m-0 space-y-3">
      <figcaption className="flex flex-wrap items-start justify-between gap-3">
        <p className="max-w-md text-sm text-brand-900/75">{summary}</p>
        <div
          className="flex shrink-0 rounded-md border border-brand-900/15 p-0.5"
          role="group"
          aria-label={`${title} view`}
        >
          {(['chart', 'table'] as const).map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setView(option)}
              aria-pressed={view === option}
              className={cn(
                'rounded px-2.5 py-1 text-xs font-medium capitalize transition-colors',
                view === option
                  ? 'bg-brand-800 text-brand-50'
                  : 'text-brand-900/75 hover:bg-brand-50'
              )}
            >
              {option}
            </button>
          ))}
        </div>
      </figcaption>

      {showChart && <div aria-hidden>{children}</div>}

      {/* Hidden from sight, not from screen readers: the values stay readable
          without making anyone find the switch first. `sr-only` and `w-full`
          cannot both apply — `sr-only` clips the table to 1px but `w-full`
          overrides that width, leaving a 1700px absolutely-positioned table
          scrolling the page sideways. */}
      <table className={showChart ? 'sr-only' : 'w-full text-sm'}>
        <caption className="sr-only">{title}</caption>
        <thead>
          <tr className="border-b border-brand-900/10 text-left">
            <th scope="col" className="py-1.5 font-medium text-brand-900/75">
              Day
            </th>
            {columns.map((column) => (
              <th
                key={column}
                scope="col"
                className="py-1.5 text-right font-medium text-brand-900/75"
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label} className="border-b border-brand-900/5">
              <th
                scope="row"
                className="py-1.5 text-left font-normal text-brand-950"
              >
                {row.label}
              </th>
              {row.values.map((value, index) => (
                <td
                  key={columns[index]}
                  className="py-1.5 text-right tabular-nums text-brand-950"
                >
                  {value}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

/** "19 queries over 7 days · busiest Aug 27 (5) · 2.7 a day". */
function describeSeries(
  rows: { label: string; values: number[] }[],
  noun: string
): string {
  const totals = rows.map((row) => row.values.reduce((a, b) => a + b, 0));
  const total = totals.reduce((a, b) => a + b, 0);
  if (total === 0) return `No ${noun} in this period.`;

  const peakIndex = totals.indexOf(Math.max(...totals));
  const average = (total / rows.length).toFixed(1);
  return `${total} ${noun} over ${rows.length} days · busiest ${rows[peakIndex].label} (${totals[peakIndex]}) · ${average} a day on average.`;
}

interface QueriesPerDayChartProps {
  data: DashboardStats['queries_per_day'];
  startDate: string;
  endDate: string;
}

function QueriesPerDayChart({
  data,
  startDate,
  endDate,
}: Readonly<QueriesPerDayChartProps>) {
  if (data.length === 0) {
    // A full-height card holding one grey line of text is 350px of nothing.
    return (
      <p className="py-6 text-sm text-brand-900/70">
        No queries in this period.
      </p>
    );
  }
  const formatted = fillWindow(data, startDate, endDate, (date) => ({
    date,
    count: 0,
  })).map((p) => ({ ...p, label: formatDateLabel(p.date) }));
  const rows = formatted.map((point) => ({
    label: point.label,
    values: [point.count],
  }));

  return (
    <ChartFigure
      title="Queries per day"
      summary={describeSeries(rows, 'queries')}
      columns={['Queries']}
      rows={rows}
    >
      <div className="h-72 w-full">
        <ResponsiveContainer>
          <LineChart
            data={formatted}
            margin={{ top: 8, right: 16, bottom: 0, left: 0 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#dcfce7" />
            <XAxis
              dataKey="label"
              stroke="#047857"
              tick={{ fontSize: 12 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              allowDecimals={false}
              stroke="#047857"
              tick={{ fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              width={32}
            />
            <Tooltip
              contentStyle={{
                borderRadius: 8,
                border: '1px solid rgba(6, 95, 70, 0.15)',
                fontSize: 12,
              }}
              labelStyle={{ color: '#064e3b', fontWeight: 600 }}
            />
            <Line
              isAnimationActive={false}
              type="monotone"
              dataKey="count"
              stroke="#047857"
              strokeWidth={2.5}
              dot={{ r: 3, fill: '#047857' }}
              activeDot={{ r: 5 }}
              name="Queries"
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartFigure>
  );
}

interface FeedbackTrendsChartProps {
  data: DashboardStats['feedback_trends'];
  startDate: string;
  endDate: string;
}

function FeedbackTrendsChart({
  data,
  startDate,
  endDate,
}: Readonly<FeedbackTrendsChartProps>) {
  const hasFeedback = data.some((p) => p.likes > 0 || p.dislikes > 0);
  if (!hasFeedback) {
    return <p className="py-6 text-sm text-brand-900/70">No feedback yet.</p>;
  }
  const formatted = fillWindow(data, startDate, endDate, (date) => ({
    date,
    likes: 0,
    dislikes: 0,
  })).map((p) => ({ ...p, label: formatDateLabel(p.date) }));
  const rows = formatted.map((point) => ({
    label: point.label,
    values: [point.likes, point.dislikes],
  }));

  return (
    <ChartFigure
      title="Likes and dislikes per day"
      summary={describeSeries(rows, 'ratings')}
      columns={['Likes', 'Dislikes']}
      rows={rows}
    >
      <div className="h-72 w-full">
        <ResponsiveContainer>
          <BarChart
            data={formatted}
            margin={{ top: 8, right: 16, bottom: 0, left: 0 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#dcfce7" />
            <XAxis
              dataKey="label"
              stroke="#047857"
              tick={{ fontSize: 12 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              allowDecimals={false}
              stroke="#047857"
              tick={{ fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              width={32}
            />
            <Tooltip
              contentStyle={{
                borderRadius: 8,
                border: '1px solid rgba(6, 95, 70, 0.15)',
                fontSize: 12,
              }}
              labelStyle={{ color: '#064e3b', fontWeight: 600 }}
            />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar
              isAnimationActive={false}
              dataKey="likes"
              stackId="a"
              fill="#34d399"
              name="Likes"
              radius={[4, 4, 0, 0]}
            />
            <Bar
              isAnimationActive={false}
              dataKey="dislikes"
              stackId="a"
              fill="#9f1239"
              name="Dislikes"
              radius={[4, 4, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartFigure>
  );
}

function errorMessage(err: unknown): string {
  if (!err) return '';
  if (err instanceof Error) return err.message;
  return 'Something went wrong while loading this page.';
}

const rangeOptions = [
  { value: '7', label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
  { value: '90', label: 'Last 90 days' },
];

export default function AdminDashboardPage() {
  const [days, setDays] = useState(7);
  const statsQuery = useDashboardStatsQuery(days);
  const usersQuery = useUsersOverviewQuery();

  const rangeLabel =
    rangeOptions.find((option) => option.value === String(days))?.label ??
    `Last ${days} days`;

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-brand-950">
            Overview
          </h1>
          <p className="mt-1 text-sm text-brand-900/65">
            Aggregate chatbot usage and feedback. All data is anonymous — no
            per-user information is shown.
          </p>
        </div>
        {/* "last 7 days" used to be a word in a heading. The window is a
            decision an admin makes, so it is a control, and the server is what
            reads it. */}
        <Select value={String(days)} onValueChange={(v) => setDays(Number(v))}>
          <SelectTrigger className="w-[168px] shrink-0" aria-label="Date range">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {rangeOptions.map((option) => (
              <SelectItem key={option.value} value={option.value}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </header>

      {(statsQuery.isError || usersQuery.isError) && (
        <Alert className="border-red-200 bg-red-50 text-red-700">
          <AlertCircle className="h-4 w-4 text-red-500" />
          <AlertDescription>
            {errorMessage(statsQuery.error) ||
              errorMessage(usersQuery.error) ||
              'Failed to load dashboard.'}
          </AlertDescription>
        </Alert>
      )}

      {statsQuery.isLoading || usersQuery.isLoading ? (
        <div className="flex justify-center py-16">
          <LoadingIndicator size="lg" />
        </div>
      ) : null}

      {statsQuery.data && (
        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="Total queries"
            value={numberFmt.format(statsQuery.data.total_queries)}
            icon={MessageSquare}
            helper="All time"
            accent="bg-brand-100 text-brand-700"
          />
          <StatCard
            label="Total feedback"
            value={numberFmt.format(statsQuery.data.total_feedback)}
            icon={TrendingUp}
            helper={
              statsQuery.data.feedback_ratio === null
                ? 'No feedback yet'
                : `Like rate ${formatRatio(statsQuery.data.feedback_ratio)}`
            }
            accent="bg-sky-100 text-sky-700"
          />
          <StatCard
            label="Likes"
            value={numberFmt.format(statsQuery.data.total_likes)}
            icon={ThumbsUp}
            accent="bg-teal-100 text-teal-700"
          />
          <StatCard
            label="Dislikes"
            value={numberFmt.format(statsQuery.data.total_dislikes)}
            icon={ThumbsDown}
            accent="bg-rose-100 text-rose-700"
          />
        </section>
      )}

      {statsQuery.data && (
        <section className="grid gap-4 xl:grid-cols-2">
          <Card className="border-brand-900/10">
            <CardHeader>
              <CardTitle className="text-brand-950">
                Queries — {rangeLabel.toLowerCase()}
              </CardTitle>
              <CardDescription>Daily query volume.</CardDescription>
            </CardHeader>
            <CardContent>
              <QueriesPerDayChart
                data={statsQuery.data.queries_per_day}
                startDate={statsQuery.data.start_date}
                endDate={statsQuery.data.end_date}
              />
            </CardContent>
          </Card>

          <Card className="border-brand-900/10">
            <CardHeader>
              <CardTitle className="text-brand-950">
                Feedback trends — {rangeLabel.toLowerCase()}
              </CardTitle>
              <CardDescription>Likes vs dislikes per day.</CardDescription>
            </CardHeader>
            <CardContent>
              <FeedbackTrendsChart
                data={statsQuery.data.feedback_trends}
                startDate={statsQuery.data.start_date}
                endDate={statsQuery.data.end_date}
              />
            </CardContent>
          </Card>
        </section>
      )}

      {usersQuery.data && (
        <section>
          <h2 className="mb-3 text-lg font-semibold tracking-tight text-brand-950">
            Users
          </h2>
          <p className="mb-4 text-sm text-brand-900/65">
            Aggregate counts only. The admin surface does not link chat logs to
            individual users.
          </p>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Total users"
              value={numberFmt.format(usersQuery.data.total_users)}
              icon={Users}
              accent="bg-brand-100 text-brand-700"
            />
            <StatCard
              label="Active"
              value={numberFmt.format(usersQuery.data.active_users)}
              icon={UserCheck}
              accent="bg-sky-100 text-sky-700"
            />
            <StatCard
              label="Verified"
              value={numberFmt.format(usersQuery.data.verified_users)}
              icon={UserPlus}
              accent="bg-indigo-100 text-indigo-700"
            />
            <StatCard
              label="Superusers"
              value={numberFmt.format(usersQuery.data.superusers)}
              icon={UserCog}
              accent="bg-amber-100 text-amber-700"
            />
          </div>
        </section>
      )}
    </div>
  );
}
