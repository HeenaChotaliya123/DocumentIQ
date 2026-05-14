import React, { useCallback, useState } from 'react';
import { UploadCloud, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';
import { uploadInvoice } from '../api/api';

export const FileUpload = ({ onUploadSuccess }) => {
  const [isDragging, setIsDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);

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
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      await handleFile(e.dataTransfer.files[0]);
    }
  }, []);

  const handleChange = async (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      await handleFile(e.target.files[0]);
    }
  };

  const handleFile = async (file) => {
    if (file.type !== 'application/pdf') {
      setError('Please upload a valid PDF file.');
      return;
    }

    setLoading(true);
    setError(null);
    setSuccess(false);

    try {
      await uploadInvoice(file);
      setSuccess(true);
      if (onUploadSuccess) onUploadSuccess();
      setTimeout(() => setSuccess(false), 3000);
    } catch (err) {
      setError(err.response?.data?.detail || 'An error occurred during upload.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="glass-card flex flex-col items-center justify-center relative overflow-hidden group">
      {/* Decorative gradient blob */}
      <div className="absolute -top-32 -right-32 w-64 h-64 bg-primary/20 blur-3xl rounded-full opacity-50 group-hover:opacity-100 transition-opacity duration-700"></div>

      <div className="w-full text-left mb-4 flex items-center justify-between">
        <h2 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-text-primary to-text-secondary">Upload Document</h2>
      </div>

      <div
        className={`w-full h-48 border-2 border-dashed rounded-xl flex flex-col items-center justify-center p-6 text-center transition-all duration-300 relative cursor-pointer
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
          accept=".pdf"
          onChange={handleChange}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
        />
        
        {loading ? (
          <div className="flex flex-col items-center text-primary">
            <Loader2 className="w-12 h-12 mb-3 animate-spin" />
            <p className="font-medium">Extracting data...</p>
          </div>
        ) : success ? (
          <div className="flex flex-col items-center text-accent">
            <CheckCircle2 className="w-12 h-12 mb-3 animate-bounce" />
            <p className="font-medium text-lg">Document Processed!</p>
          </div>
        ) : (
          <div className="flex flex-col items-center text-text-secondary group-hover:text-text-primary transition-colors">
            <div className="bg-surface p-4 rounded-full mb-4 shadow-lg group-hover:shadow-primary/20 group-hover:scale-110 transition-all duration-300">
              <UploadCloud className="w-8 h-8 text-primary" />
            </div>
            <p className="text-lg font-medium">
              <span className="text-primary hover:underline">Click to upload</span> or drag and drop
            </p>
            <p className="text-sm mt-2 opacity-70">PDF Invoices Only</p>
          </div>
        )}
      </div>

      {error && (
        <div className="mt-4 flex items-center text-red-400 bg-red-400/10 px-4 py-3 rounded-lg w-full border border-red-400/20">
          <AlertCircle className="w-5 h-5 mr-2 shrink-0" />
          <p className="text-sm font-medium">{error}</p>
        </div>
      )}
    </div>
  );
};
