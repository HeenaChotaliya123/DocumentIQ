import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import NeedsReview from "./pages/NeedsReview";
import Insights from "./pages/Insights";
import { Layout } from "./components/Layout";
import { FileUpload } from "./components/FileUpload";
import { TransactionsTable } from "./components/TransactionsTable";
import { getMetrics, getInvoices, deleteInvoice } from "./api/api";

function UploadRoute({ onDataChange }) {
  return <FileUpload onUploadSuccess={onDataChange} />;
}

function InvoicesRoute({ onDataChange }) {
  const [invoices, setInvoices] = useState([]);
  const load = useCallback(async () => {
    try {
      const res = await getInvoices();
      setInvoices(res.data || []);
      if (onDataChange) onDataChange();
    } catch (err) {
      console.error(err);
    }
  }, [onDataChange]);

  useEffect(() => {
    load();
  }, [load]);

  const handleDelete = async (id) => {
    if (window.confirm("Delete this invoice?")) {
      await deleteInvoice(id);
      await load();
    }
  };

  return <TransactionsTable invoices={invoices} onDelete={handleDelete} />;
}

function App() {
  const [pendingCount, setPendingCount] = useState(0);

  const refreshPendingCount = useCallback(async (knownCount) => {
    if (typeof knownCount === "number") {
      setPendingCount(knownCount);
      return;
    }
    try {
      const res = await getMetrics();
      setPendingCount(res.data?.pending_review_count || 0);
    } catch {
      // Ignore sidebar badge refresh errors when offline
    }
  }, []);

  useEffect(() => {
    refreshPendingCount();
  }, [refreshPendingCount]);

  return (
    <BrowserRouter>
      <Layout pendingCount={pendingCount}>
        <Routes>
          <Route path="/" element={<Dashboard onDataChange={refreshPendingCount} />} />
          <Route path="/upload" element={<UploadRoute onDataChange={refreshPendingCount} />} />
          <Route path="/invoices" element={<InvoicesRoute onDataChange={refreshPendingCount} />} />
          <Route path="/review" element={<NeedsReview onDataChange={refreshPendingCount} />} />
          <Route path="/insights" element={<Insights onDataChange={refreshPendingCount} />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;
