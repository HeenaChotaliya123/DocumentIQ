import React, { useEffect, useState, useCallback } from 'react';
import { FileUpload } from '../components/FileUpload';
import { DashboardStats } from '../components/DashboardStats';
import { TransactionsTable } from '../components/TransactionsTable';
import { TrendChart } from '../components/TrendChart';
import { getInvoices, getMetrics, deleteInvoice } from '../api/api';

const Dashboard = () => {
  const [invoices, setInvoices] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [invoicesRes, metricsRes] = await Promise.all([
        getInvoices(),
        getMetrics()
      ]);
      setInvoices(invoicesRes.data || []);
      setMetrics(metricsRes.data || null);
    } catch (error) {
      console.error("Failed to load dashboard data:", error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleDelete = async (id) => {
    if (window.confirm('Are you sure you want to delete this record?')) {
      try {
        await deleteInvoice(id);
        await loadData();
      } catch (error) {
        console.error("Failed to delete invoice:", error);
        alert("Failed to delete invoice. Check console for details.");
      }
    }
  };

  return (
    <div className="space-y-8 pb-12 animate-in fade-in duration-500">
      <DashboardStats metrics={metrics} />

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-8">
        <div className="xl:col-span-1 flex flex-col gap-8">
          <FileUpload onUploadSuccess={loadData} />
          {metrics?.vendor_breakdown?.length > 0 && (
            <TrendChart data={metrics.vendor_breakdown.slice(0, 5)} type="bar" />
          )}
        </div>
        <div className="xl:col-span-2 flex flex-col gap-8">
          {metrics?.monthly_trend?.length > 0 && (
             <TrendChart data={metrics.monthly_trend} type="area" />
          )}
          <div className="flex-1">
            <TransactionsTable invoices={invoices} onDelete={handleDelete} />
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
