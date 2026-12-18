import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
} from 'lucide-react';
import { AISummaryCard } from '../components/AISummaryCard';
import { Badge, Button, Card, Skeleton } from '../components/ui';
import { getInsightsSummary, getInvoices } from '../api/api';

const formatCurrency = (val) =>
  `$${Number(val || 0).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;

const Insights = ({ onDataChange }) => {
  const [summary, setSummary] = useState(null);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [summaryError, setSummaryError] = useState(null);

  const [invoices, setInvoices] = useState([]);
  const [invoicesLoading, setInvoicesLoading] = useState(true);
  const [invoicesError, setInvoicesError] = useState(null);

  const loadSummary = useCallback(async (forceRefresh = false) => {
    setSummaryLoading(true);
    setSummaryError(null);
    try {
      const res = await getInsightsSummary(forceRefresh);
      setSummary(res.data || null);
    } catch (err) {
      console.error('Failed to load AI summary:', err);
      setSummaryError("Couldn't generate insights, try again");
    } finally {
      setSummaryLoading(false);
    }
  }, []);

  const loadAnomalies = useCallback(async () => {
    setInvoicesLoading(true);
    setInvoicesError(null);
    try {
      const res = await getInvoices();
      setInvoices(res.data || []);
      if (onDataChange) onDataChange();
    } catch (err) {
      console.error('Failed to load invoices for anomalies:', err);
      setInvoicesError('Unable to load anomaly checks right now.');
    } finally {
      setInvoicesLoading(false);
    }
  }, [onDataChange]);

  useEffect(() => {
    loadSummary(false);
    loadAnomalies();
  }, [loadSummary, loadAnomalies]);

  const anomalyItems = useMemo(() => {
    const rows = [];
    for (const inv of invoices) {
      const flags = inv.anomaly_flags || [];
      for (let i = 0; i < flags.length; i += 1) {
        const reason = flags[i];
        const isDuplicate = String(reason).toLowerCase().includes('duplicate');
        rows.push({
          key: `${inv.id}-${i}`,
          invoiceId: inv.id,
          vendorName: inv.vendor_name || 'Unknown Vendor',
          invoiceNumber: inv.invoice_number || 'UNKNOWN',
          status: inv.status,
          amount: inv.total_amount,
          reason,
          type: isDuplicate ? 'duplicate' : 'outlier',
        });
      }
    }
    return rows;
  }, [invoices]);

  return (
    <div className="max-w-[1100px] mx-auto space-y-6">
      <AISummaryCard
        summary={summary}
        loading={summaryLoading}
        error={summaryError}
        onRefresh={() => loadSummary(true)}
      />

      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
          <div>
            <h2 className="text-lg font-semibold text-slate-900 tracking-tight">Anomalies</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Automated Pandas checks for duplicate invoice numbers, vendor outliers, and spend spikes
            </p>
          </div>
          {!invoicesLoading && !invoicesError && anomalyItems.length > 0 && (
            <Badge variant="amber">{anomalyItems.length} flagged</Badge>
          )}
        </div>

        <div className="mt-4">
          {invoicesLoading ? (
            <div className="space-y-3" aria-label="Loading anomalies">
              {Array.from({ length: 3 }).map((_, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between gap-4 p-3.5 rounded-lg border border-slate-100"
                >
                  <div className="flex items-center gap-3 flex-1">
                    <Skeleton className="w-9 h-9 rounded-lg shrink-0" />
                    <div className="space-y-2 flex-1">
                      <Skeleton className="h-3.5 w-44" />
                      <Skeleton className="h-3 w-64" />
                    </div>
                  </div>
                  <Skeleton className="h-4 w-20" />
                </div>
              ))}
            </div>
          ) : invoicesError ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3.5 text-sm text-red-700">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
                <span>{invoicesError}</span>
              </div>
              <Button variant="secondary" size="sm" onClick={loadAnomalies}>
                Retry
              </Button>
            </div>
          ) : anomalyItems.length === 0 ? (
            <div className="py-10 px-4 flex flex-col items-center justify-center text-center rounded-lg border border-dashed border-slate-200 bg-slate-50/50">
              <div className="w-10 h-10 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-600 flex items-center justify-center mb-3">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <p className="text-sm font-semibold text-slate-900">No anomalies detected</p>
              <p className="text-xs text-slate-500 mt-1 max-w-sm">
                All processed invoices look consistent across invoice numbers, vendor history, and monthly spend.
              </p>
            </div>
          ) : (
            <ul className="divide-y divide-slate-100">
              {anomalyItems.map((item) => {
                const isDuplicate = item.type === 'duplicate';
                return (
                  <li
                    key={item.key}
                    className="py-3.5 first:pt-1 last:pb-1 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="flex items-start gap-3 min-w-0">
                      <div
                        className={`w-9 h-9 rounded-lg border flex items-center justify-center shrink-0 mt-0.5 ${
                          isDuplicate
                            ? 'bg-red-50 text-red-600 border-red-200'
                            : 'bg-amber-50 text-amber-600 border-amber-200'
                        }`}
                      >
                        {isDuplicate ? (
                          <AlertOctagon className="w-4 h-4" />
                        ) : (
                          <AlertTriangle className="w-4 h-4" />
                        )}
                      </div>

                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-slate-900 truncate">
                            {item.vendorName}
                          </span>
                          <span className="text-xs text-slate-400">·</span>
                          <span className="text-xs font-medium text-slate-500">
                            {item.invoiceNumber}
                          </span>
                          <Badge variant={isDuplicate ? 'red' : 'amber'}>
                            {isDuplicate ? 'Duplicate' : 'Unusual Amount'}
                          </Badge>
                        </div>
                        <p className="text-sm text-slate-600 mt-0.5">{item.reason}</p>
                      </div>
                    </div>

                    <div className="flex items-center justify-between sm:justify-end gap-4 pl-12 sm:pl-0 shrink-0">
                      <span className="text-sm font-semibold text-slate-900 tabular-nums">
                        {formatCurrency(item.amount)}
                      </span>
                      {item.status === 'needs_review' && (
                        <Link
                          to={`/review?id=${item.invoiceId}`}
                          className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded"
                        >
                          Review
                          <ArrowRight className="w-3.5 h-3.5" />
                        </Link>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </Card>
    </div>
  );
};

export default Insights;
