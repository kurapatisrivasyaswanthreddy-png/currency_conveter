import { AlertTriangle, RotateCw } from "lucide-react";

interface Props {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorAlert({ title = "Something went wrong", message, onRetry }: Props) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm">
      <AlertTriangle className="mt-0.5 size-5 shrink-0 text-red-600" aria-hidden />
      <div className="flex-1">
        <p className="font-semibold text-red-900">{title}</p>
        <p className="mt-0.5 text-red-800">{message}</p>
      </div>
      {onRetry && (
        <button type="button" onClick={onRetry} className="btn-secondary shrink-0 border-red-200 py-1.5 text-red-800 hover:bg-red-100">
          <RotateCw className="size-4" aria-hidden />
          Retry
        </button>
      )}
    </div>
  );
}
