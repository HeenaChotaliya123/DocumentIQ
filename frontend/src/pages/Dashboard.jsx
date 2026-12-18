import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { UploadCloud, FileText, AlertCircle, RefreshCw } from 'lucide-react';
import { DashboardStats } from '../components/DashboardStats';
import { TrendChart } from '../components/TrendChart';
import { Button, Card, EmptyState } from '../components/ui';
import { getMetrics } from '../api/api';

const Dashboard = ({ onDataChange }) => {
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const metricsRes = await getMetrics();
      const nextMetrics = metricsRes.data || null;
      setMetrics(nextMetrics);
      if (onDataChange) onDataChange(nextMetrics?.pending_review_count || 0);
    } catch (err) {
      console.error('Failed to load dashboard data:', err);
      setError('Unable to load dashboard metrics. Make sure the backend server is running.');
    } finally {
      setLoading(false);
    }
  }, [onDataChange]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const hasAnyInvoices =
    (metrics?.total_invoices || 0) > 0 || (metrics?.pending_review_count || 0) > 0;

  if (error && !loading) {
    return (
      <Card className="flex flex-col items-center justify-center text-center py-12">
        <div className="w-11 h-11 rounded-xl bg-red-50 text-red-600 border border-red-200 flex items-center justify-center mb-3">
          <AlertCircle className="w-5 h-5" />
        </div>
        <h2 className="text-base font-semibold text-slate-900">Could not load dashboard</h2>
        <p className="text-sm text-slate-500 mt-1 max-w-md">{error}</p>
        <Button variant="secondary" className="mt-4" onClick={loadData}>
          <RefreshCw className="w-4 h-4" />
          Retry
        </Button>
      </Card>
    );
  }

  if (!loading && !hasAnyInvoices) {
    return (
      <EmptyState
        icon={FileText}
        title="No invoices yet, upload your first one"
        description="Upload PDF, PNG, or JPG invoices to automatically extract fields, validate totals, and populate your spend dashboard."
        action={
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 transition-colors shadow-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2"
          >
            <UploadCloud className="w-4 h-4" />
            Upload first invoice
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <DashboardStats metrics={metrics} loading={loading} />

      <TrendChart
        data={metrics?.monthly_trend || []}
        type="line"
        loading={loading}
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <TrendChart
          data={metrics?.category_breakdown || []}
          type="category"
          loading={loading}
        />
        <TrendChart
          data={(metrics?.vendor_breakdown || []).slice(0, 5)}
          type="vendor"
          loading={loading}
        />
      </div>
    </div>
  );
};

export default Dashboard;
