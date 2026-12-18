import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  UploadCloud,
  CheckCircle2,
  AlertCircle,
  Loader2,
  FileCheck,
  AlertTriangle,
  Clock,
} from 'lucide-react';
import { uploadBatchInvoices, getBatchJobStatus } from '../api/api';

const MAX_FILES = 10;
const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024;
const ALLOWED_EXTS = ['.pdf', '.png', '.jpg', '.jpeg'];

const STATUS_BADGE = {
  queued: { label: 'Queued', cls: 'bg-slate-500/20 text-slate-300 border-slate-500/30', icon: Clock },
  processing: { label: 'Processing', cls: 'bg-primary/20 text-primary border-primary/30', icon: Loader2 },
  completed: { label: 'Processed', cls: 'bg-accent/20 text-accent border-accent/30', icon: CheckCircle2 },
  cached: { label: 'Cached', cls: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/30', icon: FileCheck },
  failed: { label: 'Failed', cls: 'bg-red-500/20 text-red-400 border-red-500/30', icon: AlertCircle },
};

export const FileUpload = ({ onUploadSuccess }) => {
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [job, setJob] = useState(null);
  const pollTimerRef = useRef(null);

  const clearPoll = () => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  useEffect(() => {
    return () => clearPoll();
  }, []);

  const handleDrag = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setIsDragging(true);
    } else if (e.type === 'dragleave') {
      setIsDragging(false);
    }
  }, []);

  const handleDrop = useCallback(async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      await handleFiles(e.dataTransfer.files);
    }
  }, []);

  const handleChange = async (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files.length > 0) {
      await handleFiles(e.target.files);
      e.target.value = '';
    }
  };

  const handleFiles = async (fileList) => {
    const files = Array.from(fileList);
    if (files.length === 0) return;

    if (files.length > MAX_FILES) {
      setError(`Maximum ${MAX_FILES} files allowed per upload (selected ${files.length}).`);
      return;
    }

    for (const file of files) {
      const lower = file.name.toLowerCase();
      const hasValidExt = ALLOWED_EXTS.some((ext) => lower.endsWith(ext));
      if (!hasValidExt) {
        setError(`"${file.name}" is not supported. Only PDF, PNG, and JPG files are allowed.`);
        return;
      }
      if (file.size > MAX_FILE_SIZE_BYTES) {
        setError(`"${file.name}" exceeds the 5 MB per-file limit.`);
        return;
      }
    }

    clearPoll();
    setUploading(true);
    setError(null);
    setJob(null);

    try {
      const res = await uploadBatchInvoices(files);
      const initialJob = res.data;
      setJob(initialJob);

      pollTimerRef.current = setInterval(async () => {
        try {
          const statusRes = await getBatchJobStatus(initialJob.job_id);
          const updatedJob = statusRes.data;
          setJob(updatedJob);

          if (updatedJob.status === 'completed' || updatedJob.status === 'completed_with_errors') {
            clearPoll();
            setUploading(false);
            if (onUploadSuccess) onUploadSuccess();
          }
        } catch (pollErr) {
          console.error('Error polling batch job:', pollErr);
          clearPoll();
          setUploading(false);
          setError('Lost connection while checking upload progress.');
        }
      }, 700);
    } catch (err) {
      setUploading(false);
      setError(err.response?.data?.detail || 'An error occurred during upload.');
    }
  };

  const progressPercent = job && job.total_files > 0
    ? Math.round((job.processed_files / job.total_files) * 100)
    : 0;

  return (
    <div className="glass-card flex flex-col items-center justify-center relative overflow-hidden group">
      <div className="absolute -top-32 -right-32 w-64 h-64 bg-primary/20 blur-3xl rounded-full opacity-50 group-hover:opacity-100 transition-opacity duration-700 pointer-events-none"></div>

      <div className="w-full text-left mb-4 flex items-center justify-between">
        <h2 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-text-primary to-text-secondary">
          Upload Invoices
        </h2>
        <span className="text-xs text-text-secondary">Max 10 files · 5 MB each</span>
      </div>

      <div
        className={`w-full h-44 border-2 border-dashed rounded-xl flex flex-col items-center justify-center p-6 text-center transition-all duration-300 relative cursor-pointer
          ${isDragging
            ? 'border-primary bg-primary/10 shadow-[0_0_30px_rgba(59,130,246,0.2)]'
            : 'border-border/60 hover:border-text-secondary hover:bg-surface-hover/30'
          }`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
      >
        <input
          type="file"
          accept=".pdf,.png,.jpg,.jpeg"
          multiple
          onChange={handleChange}
          disabled={uploading}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer disabled:cursor-not-allowed"
        />

        {uploading ? (
          <div className="flex flex-col items-center text-primary">
            <Loader2 className="w-10 h-10 mb-3 animate-spin" />
            <p className="font-medium">
              Processing {job ? `${job.processed_files} / ${job.total_files}` : 'files'}...
            </p>
          </div>
        ) : (
          <div className="flex flex-col items-center text-text-secondary group-hover:text-text-primary transition-colors">
            <div className="bg-surface p-3.5 rounded-full mb-3 shadow-lg group-hover:shadow-primary/20 group-hover:scale-110 transition-all duration-300">
              <UploadCloud className="w-7 h-7 text-primary" />
            </div>
            <p className="text-base font-medium">
              <span className="text-primary hover:underline">Click to upload</span> or drag & drop
            </p>
            <p className="text-xs mt-1.5 opacity-75">PDF, PNG, or JPG (up to 10 pages/file)</p>
          </div>
        )}
      </div>

      {job && (
        <div className="w-full mt-4 space-y-3">
          <div>
            <div className="flex justify-between text-xs text-text-secondary mb-1.5">
              <span>
                Batch Progress ({job.processed_files} of {job.total_files} files)
              </span>
              <span className="font-semibold text-text-primary">{progressPercent}%</span>
            </div>
            <div className="w-full bg-surface rounded-full h-2.5 overflow-hidden border border-white/10">
              <div
                className={`h-full transition-all duration-300 rounded-full ${
                  job.status === 'completed_with_errors' ? 'bg-amber-400' : 'bg-gradient-to-r from-primary to-accent'
                }`}
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          </div>

          {job.message && (
            <div className="flex items-start gap-2 text-amber-300 bg-amber-400/10 px-3 py-2 rounded-lg border border-amber-400/20 text-xs">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{job.message}</span>
            </div>
          )}

          <div className="max-h-48 overflow-y-auto space-y-2 pr-1">
            {job.files.map((item, idx) => {
              const cfg = STATUS_BADGE[item.status] || STATUS_BADGE.queued;
              const Icon = cfg.icon;
              return (
                <div
                  key={`${item.filename}-${idx}`}
                  className="bg-surface/60 border border-white/5 rounded-lg px-3 py-2 text-xs flex flex-col gap-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-text-primary truncate" title={item.filename}>
                      {item.filename}
                    </span>
                    <div className="flex items-center gap-1.5 shrink-0">
                      {item.extraction_method && (
                        <span className="px-1.5 py-0.5 rounded bg-white/5 text-text-secondary uppercase text-[10px]">
                          {item.extraction_method}
                        </span>
                      )}
                      {item.invoice_status === 'needs_review' && (
                        <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 text-[10px]">
                          Needs Review
                        </span>
                      )}
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-medium ${cfg.cls}`}>
                        <Icon className={`w-3 h-3 ${item.status === 'processing' ? 'animate-spin' : ''}`} />
                        {cfg.label}
                      </span>
                    </div>
                  </div>
                  {(item.error || item.message) && (
                    <p className={`text-[11px] ${item.error ? 'text-red-400' : 'text-text-secondary'}`}>
                      {item.error || item.message}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {error && (
        <div className="mt-4 flex items-center text-red-400 bg-red-400/10 px-4 py-3 rounded-lg w-full border border-red-400/20">
          <AlertCircle className="w-5 h-5 mr-2 shrink-0" />
          <p className="text-sm font-medium">{error}</p>
        </div>
      )}
    </div>
  );
};
