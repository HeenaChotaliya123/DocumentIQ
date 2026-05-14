import React from 'react';
import { FileText } from 'lucide-react';

export const Layout = ({ children }) => {
  return (
    <div className="min-h-screen bg-background flex flex-col">
      <header className="glass sticky top-0 z-50 px-6 py-4">
        <div className="container mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-primary/20 p-2 rounded-xl">
              <FileText className="text-primary w-8 h-8" />
            </div>
            <div>
              <h1 className="text-2xl font-bold bg-gradient-to-r from-white to-text-secondary bg-clip-text text-transparent">
                DocumentIQ
              </h1>
              <p className="text-xs text-text-secondary font-medium tracking-wider uppercase">
                Extraction & Analytics Platform
              </p>
            </div>
          </div>
        </div>
      </header>
      
      <main className="flex-1 container mx-auto px-6 py-8">
        {children}
      </main>
    </div>
  );
};
