import {
  AlertCircle,
  ArrowLeft,
  Clock,
  Copy,
  Hash,
  ThumbsDown,
  ThumbsUp,
} from 'lucide-react';
import { useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router';
import axios from 'axios';
import { LoadingIndicator } from '~/components/loading-indicator';
import MarkdownRenderer from '~/components/markdown-renderer';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '~/components/ui/card';
import { useChatLogDetailQuery } from '~/features/admin';
import type { ChatLogDetail } from '~/lib/schema/admin.schema';
import { generateSEOTags } from '~/lib/utils/seo';

export function meta() {
  return generateSEOTags({
    title: 'Chat Log Detail',
    description: 'Full chatbot query and response with feedback.',
  });
}

function formatDateTime(iso: string) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function FeedbackSummary({
  feedback,
}: Readonly<{ feedback: ChatLogDetail['feedback'] }>) {
  if (!feedback) {
    return (
      <div className="rounded-lg border border-brand-900/10 bg-brand-50/40 p-4">
        <p className="text-sm font-medium text-brand-950">No feedback yet</p>
        <p className="mt-1 text-xs text-brand-900/65">
          The user hasn&apos;t rated this response.
        </p>
      </div>
    );
  }
  const Icon = feedback.liked ? ThumbsUp : ThumbsDown;
  const tone = feedback.liked
    ? 'bg-brand-50 border-brand-200 text-brand-800'
    : 'bg-rose-50 border-rose-200 text-rose-800';
  return (
    <div className={`rounded-lg border p-4 ${tone}`}>
      <div className="flex items-center gap-2">
        <Icon className="h-4 w-4" />
        <p className="text-sm font-semibold">
          {feedback.liked ? 'Liked' : 'Disliked'}
        </p>
      </div>
      <p className="mt-1 text-xs opacity-75">
        Submitted {formatDateTime(feedback.created_at)}
      </p>
    </div>
  );
}

function CopyButton({ value }: Readonly<{ value: string }>) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      className="text-brand-900/65 hover:text-brand-950"
      onClick={() => {
        if (typeof navigator !== 'undefined' && navigator.clipboard) {
          navigator.clipboard.writeText(value).catch(() => {});
          setCopied(true);
          setTimeout(() => setCopied(false), 2000);
        }
      }}
    >
      <Copy className="h-4 w-4" />
      {copied ? 'Copied' : 'Copy'}
    </Button>
  );
}

function errorDetails(err: unknown): { title: string; body: string } {
  if (axios.isAxiosError(err)) {
    if (err.response?.status === 404) {
      return {
        title: 'Not found',
        body: 'This chat log does not exist or has been removed.',
      };
    }
    if (err.response?.status === 403) {
      return {
        title: 'Forbidden',
        body: 'You do not have permission to view this chat log.',
      };
    }
    if (err.response?.status === 401) {
      return {
        title: 'Not signed in',
        body: 'Your session has expired. Please log in again.',
      };
    }
  }
  if (err instanceof Error) return { title: 'Error', body: err.message };
  return { title: 'Error', body: 'Failed to load chat log.' };
}

export default function AdminChatLogDetail() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const backQs = searchParams.toString();
  const backTo = `/admin/chat-logs${backQs ? `?${backQs}` : ''}`;

  const detailQuery = useChatLogDetailQuery(id);

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link to={backTo} className="text-brand-900/70 hover:text-brand-950">
            <ArrowLeft className="h-4 w-4" />
            Back to chat logs
          </Link>
        </Button>
      </div>

      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-brand-950">
          Interaction detail
        </h1>
        <p className="mt-1 text-sm text-brand-900/65">
          Full query and response for this anonymous interaction.
        </p>
      </header>

      {detailQuery.isLoading && (
        <div className="flex justify-center py-16">
          <LoadingIndicator size="lg" />
        </div>
      )}

      {detailQuery.isError &&
        (() => {
          const { title, body } = errorDetails(detailQuery.error);
          return (
            <Alert className="border-red-200 bg-red-50 text-red-700">
              <AlertCircle className="h-4 w-4 text-red-500" />
              <AlertDescription>
                <p className="font-semibold">{title}</p>
                <p className="mt-1 text-sm">{body}</p>
              </AlertDescription>
            </Alert>
          );
        })()}

      {detailQuery.data && (
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <Card className="border-brand-900/10">
              <CardHeader className="flex-row items-center justify-between">
                <CardTitle className="text-base text-brand-950">
                  Query
                </CardTitle>
                <CopyButton value={detailQuery.data.query} />
              </CardHeader>
              <CardContent>
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-brand-950">
                  {detailQuery.data.query}
                </p>
              </CardContent>
            </Card>

            <Card className="border-brand-900/10">
              <CardHeader className="flex-row items-center justify-between">
                <CardTitle className="text-base text-brand-950">
                  Response
                </CardTitle>
                <CopyButton value={detailQuery.data.response} />
              </CardHeader>
              <CardContent>
                <MarkdownRenderer
                  content={detailQuery.data.response}
                  className="prose prose-sm max-w-none text-sm text-brand-950/85 prose-headings:text-brand-950"
                />
              </CardContent>
            </Card>
          </div>

          <aside className="space-y-4">
            <Card className="border-brand-900/10">
              <CardHeader>
                <CardTitle className="text-base text-brand-950">
                  Feedback
                </CardTitle>
              </CardHeader>
              <CardContent>
                <FeedbackSummary feedback={detailQuery.data.feedback} />
              </CardContent>
            </Card>

            <Card className="border-brand-900/10">
              <CardHeader>
                <CardTitle className="text-base text-brand-950">
                  Metadata
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex items-start gap-2">
                  <Clock className="mt-0.5 h-4 w-4 text-brand-900/65" />
                  <div>
                    <p className="text-brand-900/65">Created</p>
                    <p className="font-medium text-brand-950">
                      {formatDateTime(detailQuery.data.created_at)}
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-2">
                  <Hash className="mt-0.5 h-4 w-4 text-brand-900/65" />
                  <div className="min-w-0">
                    <p className="text-brand-900/65">Interaction ID</p>
                    <p className="break-all font-mono text-xs text-brand-950">
                      {detailQuery.data.id}
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-2">
                  <Hash className="mt-0.5 h-4 w-4 text-brand-900/65" />
                  <div className="min-w-0">
                    <p className="text-brand-900/65">Session ID</p>
                    {detailQuery.data.session_id ? (
                      <p className="break-all font-mono text-xs text-brand-950">
                        {detailQuery.data.session_id}
                      </p>
                    ) : (
                      <Badge
                        variant="outline"
                        className="border-brand-900/10 text-brand-900/65"
                      >
                        No session
                      </Badge>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          </aside>
        </div>
      )}
    </div>
  );
}
