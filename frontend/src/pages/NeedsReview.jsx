import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Trash2,
  FileText,
  ArrowLeft,
  Save,
  Loader2,
} from 'lucide-react';
import {
  getInvoices,
  updateAndApproveInvoice,
  deleteInvoice,
  getInvoiceFileUrl,
} from '../api/api';

const NeedsReview = ({ onDataChange }) => {
  const [searchParams] = useSearchParams();
  const requestedId = searchParams.get('id');

  const [pendingInvoices, setPendingInvoices] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [formState, setFormState] = useState({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [previewError, setPreviewError] = useState(false);
  const [bannerMessage, setBannerMessage] = useState(null);

  const loadPending = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getInvoices();
      const pending = (res.data || []).filter((inv) => inv.status === 'needs_review');
      setPendingInvoices(pending);
      if (pending.length > 0) {
        const match = requestedId && pending.find((p) => p.id === requestedId);
        setSelectedId((prev) => {
          if (match) return match.id;
          if (prev && pending.some((p) => p.id === prev)) return prev;
          return pending[0].id;
        });
      } else {
        setSelectedId(null);
      }
      if (onDataChange) onDataChange();
    } catch (err) {
      console.error('Failed to load review queue:', err);
    } finally {
      setLoading(false);
    }
  }, [requestedId, onDataChange]);

  useEffect(() => {
    loadPending();
  }, [loadPending]);

  const selectedInvoice = useMemo(
    () => pendingInvoices.find((inv) => inv.id === selectedId) || null,
    [pendingInvoices, selectedId]
  );

  useEffect(() => {
    if (!selectedInvoice) {
      setPreviewUrl(null);
      return;
    }
    setPreviewError(false);
    setFormState({
      vendor_name: selectedInvoice.vendor_name || '',
      invoice_number: selectedInvoice.invoice_number || '',
      date: selectedInvoice.date || '',
      due_date: selectedInvoice.due_date || '',
      vendor_address: selectedInvoice.vendor_address || '',
      tax_amount: selectedInvoice.tax_amount ?? '',
      total_amount: selectedInvoice.total_amount ?? 0,
      currency: selectedInvoice.currency || 'USD',
      category: selectedInvoice.category || 'Other',
    });

    let active = true;
    let objectUrl = null;
    fetch(getInvoiceFileUrl(selectedInvoice.id))
      .then((res) => {
        if (!res.ok) throw new Error('Preview unavailable');
        return res.blob();
      })
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setPreviewUrl(objectUrl);
      })
      .catch(() => {
        if (active) {
          setPreviewUrl(null);
          setPreviewError(true);
        }
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [selectedInvoice]);

  const handleFieldChange = (field, value) => {
    setFormState((prev) => ({ ...prev, [field]: value }));
  };

  const handleApprove = async (e) => {
    e.preventDefault();
    if (!selectedInvoice) return;

    setSaving(true);
    setBannerMessage(null);
    try {
      const payload = {
        vendor_name: formState.vendor_name,
        invoice_number: formState.invoice_number,
        date: formState.date,
        due_date: formState.due_date || null,
        vendor_address: formState.vendor_address || null,
        tax_amount: formState.tax_amount === '' ? null : Number(formState.tax_amount),
        total_amount: Number(formState.total_amount || 0),
        currency: formState.currency || null,
        category: formState.category || 'Other',
        approve: true,
      };
      await updateAndApproveInvoice(selectedInvoice.id, payload);
      setBannerMessage(`Invoice ${payload.invoice_number} approved and included in dashboard totals.`);
      await loadPending();
    } catch (err) {
      console.error('Failed to approve invoice:', err);
      alert(err.response?.data?.detail || 'Failed to approve invoice.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Delete this flagged invoice permanently?')) return;
    try {
      await deleteInvoice(id);
      await loadPending();
    } catch (err) {
      console.error('Delete failed:', err);
      alert('Failed to delete invoice.');
    }
  };

  if (loading) {
    return (
      <div className="glass-card flex items-center justify-center h-72 gap-3 text-text-secondary">
        <Loader2 className="w-6 h-6 animate-spin text-primary" />
        <span>Loading invoices pending review...</span>
      </div>
    );
  }

  if (pendingInvoices.length === 0) {
    return (
      <div className="space-y-4">
        {bannerMessage && (
          <div className="bg-accent/15 border border-accent/30 text-accent px-4 py-3 rounded-xl text-sm flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{bannerMessage}</span>
          </div>
        )}
        <div className="glass-card flex flex-col items-center justify-center py-16 text-center space-y-4">
          <div className="bg-accent/15 p-4 rounded-full text-accent">
            <CheckCircle2 className="w-10 h-10" />
          </div>
          <h2 className="text-2xl font-bold text-text-primary">All Caught Up!</h2>
          <p className="text-text-secondary max-w-md">
            There are no invoices waiting for manual review. Every approved invoice is included in your dashboard analytics.
          </p>
          <Link
            to="/"
            className="inline-flex items-center gap-2 bg-primary hover:bg-primary-hover text-white px-5 py-2.5 rounded-xl font-medium transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  const isImage = /\.(png|jpg|jpeg)$/i.test(selectedInvoice?.filename || '');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-text-primary">Needs Review Queue</h2>
          <p className="text-sm text-text-secondary mt-1">
            {pendingInvoices.length} {pendingInvoices.length === 1 ? 'invoice' : 'invoices'} flagged for verification (excluded from dashboard totals until approved)
          </p>
        </div>
        <Link
          to="/"
          className="inline-flex items-center gap-2 bg-surface-hover hover:bg-surface-hover/80 text-text-primary px-4 py-2 rounded-lg text-sm font-medium border border-white/10"
        >
          <ArrowLeft className="w-4 h-4" />
          Dashboard
        </Link>
      </div>

      {bannerMessage && (
        <div className="bg-accent/15 border border-accent/30 text-accent px-4 py-3 rounded-xl text-sm flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{bannerMessage}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left queue selector */}
        <div className="lg:col-span-3 space-y-2">
          {pendingInvoices.map((inv) => {
            const active = inv.id === selectedInvoice?.id;
            return (
              <button
                key={inv.id}
                onClick={() => setSelectedId(inv.id)}
                className={`w-full text-left p-3.5 rounded-xl border transition-all ${
                  active
                    ? 'bg-primary/15 border-primary/50 shadow-lg'
                    : 'bg-surface/60 border-white/10 hover:bg-surface-hover/40'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm text-text-primary truncate">
                    {inv.vendor_name || 'Unknown Vendor'}
                  </span>
                  <span className="text-xs font-bold text-amber-300 shrink-0">
                    {Math.round((inv.confidence ?? 0) * 100)}%
                  </span>
                </div>
                <div className="text-xs text-text-secondary mt-1 truncate">
                  {inv.invoice_number} · ${Number(inv.total_amount || 0).toFixed(2)}
                </div>
                <div className="text-[11px] text-text-secondary/80 mt-0.5 truncate">
                  {inv.filename}
                </div>
              </button>
            );
          })}
        </div>

        {/* Selected invoice detail + preview */}
        {selectedInvoice && (
          <div className="lg:col-span-9 grid grid-cols-1 xl:grid-cols-2 gap-6">
            {/* Document Preview */}
            <div className="glass-card flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-semibold text-text-primary flex items-center gap-2 truncate">
                  <FileText className="w-4 h-4 text-primary shrink-0" />
                  <span className="truncate">{selectedInvoice.filename}</span>
                </h3>
                <span className="text-xs uppercase px-2 py-0.5 rounded bg-white/5 text-text-secondary">
                  {selectedInvoice.extraction_method || 'regex'}
                </span>
              </div>

              {!previewError && previewUrl ? (
                isImage ? (
                  <img
                    src={previewUrl}
                    alt={selectedInvoice.filename}
                    onError={() => setPreviewError(true)}
                    className="w-full max-h-[520px] object-contain rounded-lg border border-white/10 bg-black/30"
                  />
                ) : (
                  <iframe
                    src={previewUrl}
                    title={selectedInvoice.filename}
                    onError={() => setPreviewError(true)}
                    className="w-full h-[520px] rounded-lg border border-white/10 bg-white"
                  />
                )
              ) : (
                <div className="flex-1 flex flex-col items-center justify-center p-6 rounded-lg border border-white/10 bg-surface/50 text-center text-sm text-text-secondary min-h-[300px]">
                  <FileText className="w-10 h-10 mb-2 opacity-50" />
                  <p>File preview unavailable for this record.</p>
                </div>
              )}

              {selectedInvoice.line_items?.length > 0 && (
                <div className="mt-4">
                  <h4 className="text-xs uppercase tracking-wider text-text-secondary font-semibold mb-2">
                    Extracted Line Items ({selectedInvoice.line_items.length})
                  </h4>
                  <div className="max-h-36 overflow-y-auto text-xs border border-white/10 rounded-lg divide-y divide-white/10">
                    {selectedInvoice.line_items.map((item, idx) => (
                      <div key={idx} className="px-3 py-1.5 flex justify-between gap-2">
                        <span className="truncate text-text-primary">{item.description}</span>
                        <span className="text-text-secondary shrink-0">
                          {item.quantity ?? '-'} × {item.unit_price ?? '-'} ={' '}
                          <strong className="text-text-primary">{item.amount ?? '-'}</strong>
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Flag Reasons & Editable Fields */}
            <form onSubmit={handleApprove} className="glass-card flex flex-col justify-between space-y-5">
              <div className="space-y-4">
                <div className="bg-amber-500/10 border border-amber-400/30 rounded-xl p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-amber-300 flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4" />
                      Why this invoice was flagged
                    </span>
                    <span className="text-xs font-medium text-amber-200">
                      Confidence: {Math.round((selectedInvoice.confidence ?? 0) * 100)}%
                    </span>
                  </div>
                  <ul className="list-disc list-inside text-xs text-amber-100/90 space-y-1">
                    {(selectedInvoice.validation_reasons?.length > 0
                      ? selectedInvoice.validation_reasons
                      : ['Confidence score below auto-approval threshold.']
                    ).map((reason, i) => (
                      <li key={i}>{reason}</li>
                    ))}
                  </ul>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="sm:col-span-2">
                    <label className="block text-xs text-text-secondary mb-1">Vendor Name</label>
                    <input
                      type="text"
                      value={formState.vendor_name || ''}
                      onChange={(e) => handleFieldChange('vendor_name', e.target.value)}
                      required
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs text-text-secondary mb-1">Invoice Number</label>
                    <input
                      type="text"
                      value={formState.invoice_number || ''}
                      onChange={(e) => handleFieldChange('invoice_number', e.target.value)}
                      required
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs text-text-secondary mb-1">Currency</label>
                    <input
                      type="text"
                      value={formState.currency || ''}
                      onChange={(e) => handleFieldChange('currency', e.target.value)}
                      placeholder="USD"
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs text-text-secondary mb-1">Invoice Date</label>
                    <input
                      type="text"
                      value={formState.date || ''}
                      onChange={(e) => handleFieldChange('date', e.target.value)}
                      required
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs text-text-secondary mb-1">Due Date</label>
                    <input
                      type="text"
                      value={formState.due_date || ''}
                      onChange={(e) => handleFieldChange('due_date', e.target.value)}
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs text-text-secondary mb-1">Tax Amount</label>
                    <input
                      type="number"
                      step="0.01"
                      value={formState.tax_amount ?? ''}
                      onChange={(e) => handleFieldChange('tax_amount', e.target.value)}
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs text-text-secondary mb-1">Total Amount</label>
                    <input
                      type="number"
                      step="0.01"
                      value={formState.total_amount ?? ''}
                      onChange={(e) => handleFieldChange('total_amount', e.target.value)}
                      required
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs text-text-secondary mb-1">Category</label>
                    <select
                      value={formState.category || 'Other'}
                      onChange={(e) => handleFieldChange('category', e.target.value)}
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    >
                      {['Office', 'Travel', 'Software', 'Utilities', 'Services', 'Other'].map((cat) => (
                        <option key={cat} value={cat}>{cat}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs text-text-secondary mb-1">Vendor Address</label>
                    <input
                      type="text"
                      value={formState.vendor_address || ''}
                      onChange={(e) => handleFieldChange('vendor_address', e.target.value)}
                      className="w-full bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-primary"
                    />
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-white/10 gap-3">
                <button
                  type="button"
                  onClick={() => handleDelete(selectedInvoice.id)}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-medium text-red-400 hover:bg-red-500/10 border border-red-400/20 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                  Delete
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold bg-accent hover:bg-accent/90 text-slate-950 transition-colors disabled:opacity-60"
                >
                  {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                  Save & Approve
                </button>
              </div>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};

export default NeedsReview;
