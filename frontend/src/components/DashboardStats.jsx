import React from 'react';
import { Link } from 'react-router-dom';
import { DollarSign, FileCheck2, Clock, TrendingUp, AlertTriangle, ArrowRight } from 'lucide-react';
import { Card, Skeleton } from './ui';

const formatCurrency = (val) =>
  `$${Number(val || 0).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;

export const DashboardStats = ({ metrics, loading = false }) => {
  if (loading) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 sm:gap-5">
        {Array.from({ length: 4 }).map((_, i) => (
          <Card key={i}>
            <div className="flex items-center justify-between">
              <div className="space-y-2.5 flex-1">
                <Skeleton className="h-3.5 w-24" />
                <Skeleton className="h-7 w-28" />
              </div>
              <Skeleton className="h-10 w-10 rounded-lg" />
            </div>
          </Card>
        ))}
      </div>
    );
  }

  const pendingCount = metrics?.pending_review_count || 0;

  const stats = [
    {
      title: 'Total Spend',
      value: formatCurrency(metrics?.total_amount),
      helper: 'Approved invoices',
      icon: DollarSign,
      iconCls: 'bg-indigo-50 text-indigo-600 border-indigo-100',
    },
    {
      title: 'Invoices Processed',
      value: metrics?.total_invoices ?? 0,
      helper: `${metrics?.unique_vendors ?? 0} unique vendors`,
      icon: FileCheck2,
      iconCls: 'bg-emerald-50 text-emerald-600 border-emerald-100',
    },
    {
      title: 'Pending Review',
      value: pendingCount,
      helper: pendingCount > 0 ? 'Excluded from totals' : 'All caught up',
      icon: Clock,
      iconCls:
        pendingCount > 0
          ? 'bg-amber-50 text-amber-600 border-amber-100'
          : 'bg-slate-100 text-slate-500 border-slate-200',
    },
    {
      title: 'Average Invoice',
      value: formatCurrency(metrics?.avg_invoice_amount),
      helper: `Tax: ${formatCurrency(metrics?.total_tax)}`,
      icon: TrendingUp,
      iconCls: 'bg-slate-100 text-slate-700 border-slate-200',
    },
  ];

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 sm:gap-5">
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <Card key={stat.title} className="hover:border-slate-300 transition-colors">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">
                    {stat.title}
                  </p>
                  <p className="mt-2 text-2xl sm:text-3xl font-semibold text-slate-900 tracking-tight tabular-nums truncate">
                    {stat.value}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">{stat.helper}</p>
                </div>
                <div className={`p-2.5 rounded-lg border shrink-0 ${stat.iconCls}`}>
                  <Icon className="w-5 h-5" />
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      {pendingCount > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 bg-amber-50 border border-amber-200 rounded-xl px-4 py-3 text-sm text-amber-900">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>
              <strong className="font-semibold">{pendingCount}</strong>{' '}
              {pendingCount === 1 ? 'invoice' : 'invoices'} pending review (amount not included in totals or charts).
            </span>
          </div>
          <Link
            to="/review"
            className="inline-flex items-center gap-1.5 font-medium text-amber-800 hover:text-amber-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded-md"
          >
            Review now
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      )}
    </div>
  );
};
