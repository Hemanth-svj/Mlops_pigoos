import { Loader2 } from "lucide-react";

export default function LoadingSpinner({ label = "Loading...", size = "md" }) {
  const iconSize = size === "sm" ? "w-4 h-4" : size === "lg" ? "w-7 h-7" : "w-5 h-5";
  return (
    <div className="flex items-center justify-center gap-2.5 py-6 text-slate-600">
      <Loader2 className={`${iconSize} animate-spin text-emerald-700`} />
      <span className="text-sm font-medium">{label}</span>
    </div>
  );
}
