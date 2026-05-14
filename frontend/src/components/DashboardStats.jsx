import React from 'react';
import { DollarSign, FileText, Users, Percent } from 'lucide-react';

export const DashboardStats = ({ metrics }) => {
  const stats = [
    {
      title: 'Total Processed',
      value: metrics?.total_invoices || 0,
      icon: <FileText className="w-6 h-6" />,
      color: 'text-primary',
      bgClass: 'from-primary/20 to-transparent',
      borderColor: 'border-primary/20',
    },
    {
      title: 'Total Amount',
      value: `$${(metrics?.total_amount || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
      icon: <DollarSign className="w-6 h-6" />,
      color: 'text-accent',
      bgClass: 'from-accent/20 to-transparent',
      borderColor: 'border-accent/20',
    },
    {
      title: 'Total Tax',
      value: `$${(metrics?.total_tax || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
      icon: <Percent className="w-6 h-6" />,
      color: 'text-yellow-400',
      bgClass: 'from-yellow-400/20 to-transparent',
      borderColor: 'border-yellow-400/20',
    },
    {
      title: 'Unique Vendors',
      value: metrics?.unique_vendors || 0,
      icon: <Users className="w-6 h-6" />,
      color: 'text-purple-400',
      bgClass: 'from-purple-400/20 to-transparent',
      borderColor: 'border-purple-400/20',
    },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
      {stats.map((stat, index) => (
        <div key={index} className={`glass-card overflow-hidden relative group border ${stat.borderColor}`}>
          {/* Animated background gradient */}
          <div className={`absolute inset-0 bg-gradient-to-br ${stat.bgClass} opacity-0 group-hover:opacity-100 transition-opacity duration-500`} />
          
          <div className="relative flex items-center justify-between">
            <div>
              <p className="text-text-secondary text-sm font-medium uppercase tracking-wider mb-2">
                {stat.title}
              </p>
              <h3 className="text-3xl font-bold text-text-primary tracking-tight">
                {stat.value}
              </h3>
            </div>
            <div className={`p-4 rounded-xl bg-surface shadow-inner ${stat.color}`}>
              {stat.icon}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};
