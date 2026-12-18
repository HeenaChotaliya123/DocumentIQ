import axios from 'axios';

const API_URL = 'http://localhost:8000/api';

const api = axios.create({
  baseURL: API_URL,
});

export const uploadInvoice = async (file) => {
  const formData = new FormData();
  formData.append('file', file);
  const response = await api.post('/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const uploadBatchInvoices = async (files) => {
  const formData = new FormData();
  Array.from(files).forEach((file) => {
    formData.append('files', file);
  });
  const response = await api.post('/upload/batch', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const getBatchJobStatus = async (jobId) => {
  const response = await api.get(`/upload/jobs/${jobId}`);
  return response.data;
};

export const getInvoices = async () => {
  const response = await api.get('/invoices');
  return response.data;
};

export const getMetrics = async () => {
  const response = await api.get('/metrics');
  return response.data;
};

export const getInsightsSummary = async (refresh = false) => {
  const response = await api.get('/insights/summary', {
    params: refresh ? { refresh: true } : {},
  });
  return response.data;
};

export const updateAndApproveInvoice = async (id, payload) => {
  const response = await api.patch(`/invoices/${id}`, payload);
  return response.data;
};

export const deleteInvoice = async (id) => {
  const response = await api.delete(`/invoices/${id}`);
  return response.data;
};

export const getInvoiceFileUrl = (id) => {
  return `${API_URL}/invoices/${id}/file`;
};

export const getExportCsvUrl = () => {
  return `${API_URL}/export/csv`;
};

export default api;
