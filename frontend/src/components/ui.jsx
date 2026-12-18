import React, { useEffect } from 'react';
import { X } from 'lucide-react';

export const Card = ({ children, className = '', padding = true }) => (
  <div
    className={`bg-white border border-slate-200/90 rounded-xl shadow-[0_1px_2px_rgba(15,23,42,0.04)] ${
      padding ? 'p-5 sm:p-6' : ''
    } ${className}`}
  >
    {children}
  </div>
);

export const CardHeader = ({ title, subtitle, action, className = '' }) => (
  <div className={`flex flex-wrap items-start justify-between gap-3 ${className}`}>
    <div>
      <h2 className="text-base font-semibold text-slate-900 tracking-tight">{title}</h2>
      {subtitle && <p className="text-sm text-slate-500 mt-0.5">{subtitle}</p>}
    </div>
    {action && <div className="shrink-0">{action}</div>}
  </div>
);

const BUTTON_VARIANTS = {
  primary:
    'bg-indigo-600 text-white hover:bg-indigo-700 border border-transparent shadow-xs',
  secondary:
    'bg-white text-slate-700 hover:bg-slate-50 border border-slate-200 shadow-xs',
  danger:
    'bg-red-600 text-white hover:bg-red-700 border border-transparent shadow-xs',
  dangerOutline:
    'bg-white text-red-600 hover:bg-red-50 border border-red-200',
  ghost:
    'bg-transparent text-slate-600 hover:bg-slate-100 hover:text-slate-900 border border-transparent',
};

const BUTTON_SIZES = {
  sm: 'px-3 py-1.5 text-xs rounded-lg',
  md: 'px-4 py-2 text-sm rounded-lg',
  lg: 'px-5 py-2.5 text-sm rounded-xl',
};

export const Button = ({
  children,
  variant = 'primary',
  size = 'md',
  className = '',
  type = 'button',
  ...props
}) => (
  <button
    type={type}
    className={`inline-flex items-center justify-center gap-2 font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed ${
      BUTTON_VARIANTS[variant] || BUTTON_VARIANTS.primary
    } ${BUTTON_SIZES[size] || BUTTON_SIZES.md} ${className}`}
    {...props}
  >
    {children}
  </button>
);

export const Input = ({ label, id, error, className = '', ...props }) => (
  <div className="w-full">
    {label && (
      <label htmlFor={id} className="block text-xs font-medium text-slate-700 mb-1.5">
        {label}
      </label>
    )}
    <input
      id={id}
      className={`w-full bg-white border rounded-lg px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 ${
        error ? 'border-red-300' : 'border-slate-200'
      } ${className}`}
      {...props}
    />
    {error && <p className="text-xs text-red-600 mt-1">{error}</p>}
  </div>
);

export const Select = ({ label, id, children, className = '', ...props }) => (
  <div className="w-full">
    {label && (
      <label htmlFor={id} className="block text-xs font-medium text-slate-700 mb-1.5">
        {label}
      </label>
    )}
    <select
      id={id}
      className={`w-full bg-white border border-slate-200 rounded-lg px-3 py-2 text-sm text-slate-900 transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 ${className}`}
      {...props}
    >
      {children}
    </select>
  </div>
);

const BADGE_VARIANTS = {
  green: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  amber: 'bg-amber-50 text-amber-700 border-amber-200',
  red: 'bg-red-50 text-red-700 border-red-200',
  indigo: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  neutral: 'bg-slate-100 text-slate-700 border-slate-200',
};

export const Badge = ({ children, variant = 'neutral', className = '' }) => (
  <span
    className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium border ${
      BADGE_VARIANTS[variant] || BADGE_VARIANTS.neutral
    } ${className}`}
  >
    {children}
  </span>
);

export const EmptyState = ({ icon: Icon, title, description, action, className = '' }) => (
  <Card className={`flex flex-col items-center justify-center text-center py-14 px-6 ${className}`}>
    {Icon && (
      <div className="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mb-4 border border-indigo-100">
        <Icon className="w-6 h-6" />
      </div>
    )}
    <h3 className="text-base font-semibold text-slate-900">{title}</h3>
    {description && <p className="text-sm text-slate-500 mt-1.5 max-w-md">{description}</p>}
    {action && <div className="mt-5">{action}</div>}
  </Card>
);

export const Skeleton = ({ className = '' }) => (
  <div className={`animate-pulse bg-slate-200/80 rounded-lg ${className}`} />
);

export const Modal = ({ open, onClose, title, description, children, footer }) => {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
    >
      <div className="bg-white border border-slate-200 rounded-xl shadow-xl max-w-md w-full overflow-hidden">
        <div className="flex items-start justify-between gap-3 px-6 pt-5 pb-3 border-b border-slate-100">
          <div>
            <h3 className="text-base font-semibold text-slate-900">{title}</h3>
            {description && <p className="text-sm text-slate-500 mt-1">{description}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        {children && <div className="px-6 py-4 text-sm text-slate-600">{children}</div>}
        {footer && (
          <div className="px-6 py-4 bg-slate-50 border-t border-slate-100 flex items-center justify-end gap-2">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
};
