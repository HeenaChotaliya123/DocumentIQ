import React from 'react';
import { Trash2, FileDown, Download } from 'lucide-react';
import { getExportCsvUrl } from '../api/api';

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
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider text-right">Tax</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider text-right">Total</th>
              <th className="p-4 text-xs font-semibold text-text-secondary uppercase tracking-wider text-center">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/10">
            {invoices.length > 0 ? (
              invoices.map((inv) => (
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
                  </td>
                  <td className="p-4">
                    <div className="text-sm font-medium text-text-primary">{inv.vendor_name}</div>
                    {inv.vendor_address && <div className="text-xs text-text-secondary mt-0.5 truncate max-w-xs" title={inv.vendor_address}>{inv.vendor_address}</div>}
                  </td>
                  <td className="p-4 whitespace-nowrap text-right text-sm">
                    {inv.tax_amount ? `$${inv.tax_amount.toFixed(2)}` : '-'}
                  </td>
                  <td className="p-4 whitespace-nowrap text-right">
                    <span className="text-sm font-bold text-text-primary">
                      ${inv.total_amount.toFixed(2)}
                    </span>
                  </td>
                  <td className="p-4 whitespace-nowrap text-center">
                    <button 
                      onClick={() => onDelete(inv.id)}
                      className="p-2 text-text-secondary hover:text-red-400 hover:bg-red-400/10 rounded-lg transition-colors opacity-0 group-hover:opacity-100"
                      title="Delete Record"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan="6" className="p-8 text-center text-text-secondary">
                  No invoices processed yet. Upload a PDF to get started!
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
