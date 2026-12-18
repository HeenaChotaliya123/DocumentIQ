import React from 'react';
import { Link } from 'react-router-dom';
import { Trash2, FileDown, Download, Eye, AlertOctagon } from 'lucide-react';
import { getExportCsvUrl } from '../api/api';

const STATUS_STYLES = {
  auto_approved: { label: 'Auto Approved', cls: 'bg-accent/15 text-accent border-accent/30' },
  approved: { label: 'Approved', cls: 'bg-primary/15 text-primary border-primary/30' },
  needs_review: { label: 'Needs Review', cls: 'bg-amber-500/15 text-amber-300 border-amber-400/30' },
};

export const TransactionsTable = ({ invoices, onDelete }) => {
  return (
    <div className="glass-card overflow-hidden !p-0">
      <div className="p-6 border-b border-white/10 flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-text-primary">Recent Invoices</h2>
          <p className="text-sm text-text-secondary mt-1">Found {invoices.length} extracted records</p>
        </div>
        <a
          href={getExportCsvUrl()}
          className="flex items-center gap-2 bg-surface-hover hover:bg-surface-hover/80 text-text-primary px-4 py-2 rounded-lg transition-colors text-sm font-medium border border-white/5"
        >
          <Download className="w-4 h-4" />
          Export CSV
        </a>
      </div>

      <div className="overflow-x-auto relative">
        <table className="w-full text-left bg-transparent border-collapse">
          <thead>
            <tr className="bg-surface/50 border-b border-white/10">
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider">Date</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider">Invoice #</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider">Vendor</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider">Category</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider">Status</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider text-right">Tax</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider text-right">Total</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider text-center">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/10">
            {invoices.length > 0 ? (
              invoices.map((inv) => {
                const statusCfg = STATUS_STYLES[inv.status] || STATUS_STYLES.auto_approved;
                const methodLabel = (inv.extraction_method || 'regex').toUpperCase();
                const confidencePct = typeof inv.confidence === 'number' ? Math.round(inv.confidence * 100) : 100;

                return (
                  <tr key={inv.id} className="hover:bg-surface-hover/30 transition-colors group">
                    <td className="p-4 whitespace-nowrap">
                      <div className="text-sm font-medium text-text-primary">{inv.date}</div>
                      {inv.due_date && <div className="text-xs text-text-secondary mt-0.5">Due: {inv.due_date}</div>}
                    </td>
                    <td className="p-4 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <FileDown className="w-4 h-4 text-text-secondary" />
                        <span className="text-sm font-medium text-primary">{inv.invoice_number}</span>
                      </div>
                      <div className="text-[11px] text-text-secondary mt-0.5">
                        {methodLabel} · {confidencePct}% conf.
                      </div>
                    </td>
                    <td className="p-4">
                      <div className="text-sm font-medium text-text-primary">{inv.vendor_name}</div>
                      {inv.vendor_address && (
                        <div className="text-xs text-text-secondary mt-0.5 truncate max-w-xs" title={inv.vendor_address}>
                          {inv.vendor_address}
                        </div>
                      )}
                      {inv.anomaly_flags?.length > 0 && (
                        <div
                          className="mt-1 inline-flex items-center gap-1 px-2 py-0.5 rounded bg-red-500/15 text-red-300 border border-red-400/30 text-[11px]"
                          title={inv.anomaly_flags.join(' | ')}
                        >
                          <AlertOctagon className="w-3 h-3 shrink-0" />
                          <span className="truncate max-w-[200px]">{inv.anomaly_flags[0]}</span>
                        </div>
                      )}
                    </td>
                    <td className="p-4 whitespace-nowrap">
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium bg-white/5 text-text-primary border border-white/10">
                        {inv.category || 'Other'}
                      </span>
                    </td>
                    <td className="p-4 whitespace-nowrap">
                      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${statusCfg.cls}`}>
                        {statusCfg.label}
                      </span>
                    </td>
                    <td className="p-4 whitespace-nowrap text-right text-sm">
                      {inv.tax_amount != null ? `$${Number(inv.tax_amount).toFixed(2)}` : '-'}
                    </td>
                    <td className="p-4 whitespace-nowrap text-right">
                      <span className="text-sm font-bold text-text-primary">
                        ${Number(inv.total_amount || 0).toFixed(2)}
                      </span>
                    </td>
                    <td className="p-4 whitespace-nowrap text-center">
                      <div className="inline-flex items-center gap-1">
                        {inv.status === 'needs_review' && (
                          <Link
                            to={`/review?id=${inv.id}`}
                            className="p-2 text-amber-300 hover:bg-amber-400/10 rounded-lg transition-colors"
                            title="Review & Approve"
                          >
                            <Eye className="w-4 h-4" />
                          </Link>
                        )}
                        <button
                          onClick={() => onDelete(inv.id)}
                          className="p-2 text-text-secondary hover:text-red-400 hover:bg-red-400/10 rounded-lg transition-colors opacity-0 group-hover:opacity-100"
                          title="Delete Record"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })
            ) : (
              <tr>
                <td colSpan="8" className="p-8 text-center text-text-secondary">
                  No invoices processed yet. Upload PDFs or images to get started!
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
