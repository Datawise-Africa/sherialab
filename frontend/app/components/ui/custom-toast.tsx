import type { Toast } from 'react-hot-toast';
import { CheckCircle2, XCircle, Info, AlertTriangle, X } from 'lucide-react';
import { cn } from '~/lib/utils';

export type CustomToastType = 'success' | 'error' | 'info' | 'warning';

interface CustomToastProps {
  toast: Toast;
  title: string;
  message: string;
  type: CustomToastType;
  onDismiss: () => void;
}

const toastConfig: Record<
  CustomToastType,
  { icon: typeof CheckCircle2; iconClass: string; ring: string }
> = {
  success: {
    icon: CheckCircle2,
    iconClass: 'text-green-500',
    ring: 'ring-green-500/30',
  },
  error: {
    icon: XCircle,
    iconClass: 'text-red-500',
    ring: 'ring-red-500/30',
  },
  info: {
    icon: Info,
    iconClass: 'text-blue-500',
    ring: 'ring-blue-500/30',
  },
  warning: {
    icon: AlertTriangle,
    iconClass: 'text-amber-500',
    ring: 'ring-amber-500/30',
  },
};

export function CustomToast({
  toast: t,
  title,
  message,
  type,
  onDismiss,
}: Readonly<CustomToastProps>) {
  const { icon: Icon, iconClass, ring } = toastConfig[type];

  return (
    <div
      className={cn(
        'pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg border bg-background p-4 shadow-lg ring-1 transition-all',
        ring,
        t.visible
          ? 'animate-in fade-in slide-in-from-top-2'
          : 'animate-out fade-out'
      )}
    >
      <Icon className={cn('mt-0.5 size-5 flex-shrink-0', iconClass)} />
      <div className="flex-1 text-sm">
        <p className="font-semibold text-foreground">{title}</p>
        {message && <p className="mt-1 text-muted-foreground">{message}</p>}
      </div>
      <button
        type="button"
        onClick={onDismiss}
        className="text-muted-foreground hover:text-foreground"
        aria-label="Dismiss notification"
      >
        <X className="size-4" />
      </button>
    </div>
  );
}
