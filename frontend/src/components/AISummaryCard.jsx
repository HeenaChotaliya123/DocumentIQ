import React from 'react';
import { Sparkles, RefreshCw, ShieldCheck, AlertCircle } from 'lucide-react';
import { Badge, Button, Card, Skeleton } from './ui';

const SPLIT_HIGHLIGHT_REGEX = /(\$[\d,]+(?:\.\d+)?|\d+(?:\.\d+)?%)/g;
const IS_HIGHLIGHT_REGEX = /^(\$[\d,]+(?:\.\d+)?|\d+(?:\.\d+)?%)$/;

const renderHighlightedText = (text) => {
  if (!text) return null;
  const parts = String(text).split(SPLIT_HIGHLIGHT_REGEX);
  return parts.map((part, idx) =>
    IS_HIGHLIGHT_REGEX.test(part) ? (
      <span key={idx} className="font-semibold text-slate-900 tabular-nums">
        {part}
      </span>
    ) : (
      <React.Fragment key={idx}>{part}</React.Fragment>
    )
  );
};

const formatLastUpdated = (timestamp) => {
  if (!timestamp) return null;
  const parsed = new Date(timestamp);
  if (Number.isNaN(parsed.getTime())) return String(timestamp);
  return parsed.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
};

export const AISummaryCard = ({ summary, loading = false, error = null, onRefresh }) => {
  const isAI = summary?.source === 'ai';
  const lastUpdated = formatLastUpdated(summary?.generated_at);

  return (
    <Card className="p-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-10 h-10 rounded-lg bg-indigo-50 text-indigo-600 border border-indigo-100 flex items-center justify-center shrink-0">
            <Sparkles className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <h2 className="text-lg font-semibold text-slate-900 tracking-tight">
              AI Monthly Insights
            </h2>
            <p className="text-xs text-slate-500 flex items-center gap-1.5 mt-0.5">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
              <span>Generated from aggregated numbers only</span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          {summary && (
            <Badge variant={isAI ? 'indigo' : 'neutral'}>
              {isAI ? 'Gemini AI' : 'Summary Fallback'}
            </Badge>
          )}
          <Button
            variant="secondary"
            size="sm"
            onClick={onRefresh}
            disabled={loading}
            title="Regenerate insights"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Body */}
      <div className="mt-5">
        {loading ? (
          <div className="space-y-4" aria-label="Loading AI insights">
            <div className="pb-4 border-b border-slate-100 space-y-2">
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="h-4 w-1/2" />
            </div>
            <div className="space-y-3">
              <Skeleton className="h-3.5 w-full" />
              <Skeleton className="h-3.5 w-11/12" />
              <Skeleton className="h-3.5 w-4/5" />
            </div>
          </div>
        ) : error ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3.5 text-sm text-red-700">
            <div className="flex items-center gap-2.5">
              <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
              <span>Couldn&apos;t generate insights, try again</span>
            </div>
            <Button variant="secondary" size="sm" onClick={onRefresh}>
              Try again
            </Button>
          </div>
        ) : summary && (summary.headline || summary.insights?.length > 0) ? (
          <div>
            {summary.headline && (
              <p className="text-base font-medium text-slate-800 leading-relaxed pb-4 border-b border-slate-100">
                {renderHighlightedText(summary.headline)}
              </p>
            )}

            {summary.insights?.length > 0 && (
              <ul className="mt-4 space-y-3">
                {summary.insights.map((point, idx) => (
                  <li
                    key={idx}
                    className="flex items-start gap-3 text-sm text-slate-600 leading-relaxed"
                  >
                    <span
                      className="w-1.5 h-1.5 rounded-full bg-indigo-500 mt-2 shrink-0"
                      aria-hidden="true"
                    />
                    <span>{renderHighlightedText(point)}</span>
                  </li>
                ))}
              </ul>
            )}

            <div className="mt-5 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-400">
              <span>Last updated: {lastUpdated || 'Just now'}</span>
            </div>
          </div>
        ) : (
          <div className="py-8 text-center rounded-lg border border-dashed border-slate-200 bg-slate-50/60 px-4">
            <p className="text-sm font-medium text-slate-700">No insights available yet</p>
            <p className="text-xs text-slate-500 mt-1">
              Upload and approve invoices to generate monthly AI insights.
            </p>
          </div>
        )}
      </div>
    </Card>
  );
};
