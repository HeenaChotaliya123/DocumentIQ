import React from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  Cell,
} from 'recharts';
import { Card, CardHeader, Skeleton } from './ui';

const CATEGORY_COLORS = {
  Software: '#4f46e5',
  Office: '#059669',
  Services: '#7c3aed',
  Travel: '#d97706',
  Utilities: '#0284c7',
  Other: '#64748b',
};

const CHART_META = {
  line: {
    title: 'Spend Over Time',
    subtitle: 'Monthly approved invoice spend',
    empty: 'No dated invoices yet to plot monthly spend.',
  },
  category: {
    title: 'Spend by Category',
    subtitle: 'Approved totals across expense categories',
    empty: 'No categorized spend data yet.',
  },
  vendor: {
    title: 'Top Vendors',
    subtitle: 'Highest spend suppliers',
    empty: 'No vendor spend data yet.',
  },
};

export const TrendChart = ({ data, type = 'line', loading = false }) => {
  const meta = CHART_META[type] || CHART_META.line;

  if (loading) {
    return (
      <Card>
        <Skeleton className="h-5 w-40 mb-1.5" />
        <Skeleton className="h-3.5 w-56 mb-6" />
        <Skeleton className="h-64 w-full" />
      </Card>
    );
  }

  const CustomTooltip = ({ active, payload, label }) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-white border border-slate-200 px-3 py-2 rounded-lg shadow-md text-xs">
          <p className="text-slate-500 font-medium mb-0.5">{label}</p>
          <p className="text-slate-900 font-semibold tabular-nums">
            ${Number(payload[0].value || 0).toLocaleString(undefined, {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}
          </p>
        </div>
      );
    }
    return null;
  };

  return (
    <Card>
      <CardHeader title={meta.title} subtitle={meta.subtitle} className="mb-5" />

      {!data || data.length === 0 ? (
        <div className="h-64 flex items-center justify-center border border-dashed border-slate-200 rounded-lg bg-slate-50/60 text-sm text-slate-500 px-4 text-center">
          {meta.empty}
        </div>
      ) : (
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            {type === 'line' ? (
              <LineChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis
                  dataKey="month"
                  stroke="#64748b"
                  fontSize={12}
                  tickLine={false}
                  axisLine={{ stroke: '#e2e8f0' }}
                />
                <YAxis
                  stroke="#64748b"
                  fontSize={12}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(val) => `$${val}`}
                />
                <Tooltip content={<CustomTooltip />} />
                <Line
                  type="monotone"
                  dataKey="amount"
                  stroke="#4f46e5"
                  strokeWidth={2.5}
                  dot={{ r: 3.5, fill: '#4f46e5', strokeWidth: 2, stroke: '#ffffff' }}
                  activeDot={{ r: 5, fill: '#4f46e5' }}
                />
              </LineChart>
            ) : type === 'category' ? (
              <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                <XAxis
                  type="number"
                  stroke="#64748b"
                  fontSize={12}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(val) => `$${val}`}
                />
                <YAxis
                  dataKey="category"
                  type="category"
                  stroke="#475569"
                  fontSize={12}
                  tickLine={false}
                  axisLine={false}
                  width={84}
                />
                <Tooltip content={<CustomTooltip />} cursor={{ fill: '#f1f5f9' }} />
                <Bar dataKey="amount" radius={[0, 6, 6, 0]} maxBarSize={30}>
                  {data.map((entry, idx) => (
                    <Cell key={`cat-${idx}`} fill={CATEGORY_COLORS[entry.category] || '#4f46e5'} />
                  ))}
                </Bar>
              </BarChart>
            ) : (
              <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                <XAxis
                  type="number"
                  stroke="#64748b"
                  fontSize={12}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(val) => `$${val}`}
                />
                <YAxis
                  dataKey="vendor"
                  type="category"
                  stroke="#475569"
                  fontSize={12}
                  tickLine={false}
                  axisLine={false}
                  width={110}
                />
                <Tooltip content={<CustomTooltip />} cursor={{ fill: '#f1f5f9' }} />
                <Bar dataKey="amount" fill="#4f46e5" radius={[0, 6, 6, 0]} maxBarSize={30} />
              </BarChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
};
