import { Inbox } from "lucide-react";

export default function EmptyState({
  title = "No records available yet.",
  description = "Records added through the farm portal will appear here automatically.",
  icon: Icon = Inbox,
}) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-8 px-4">
      <div className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center mb-2.5">
        <Icon className="w-5 h-5 text-slate-400" />
      </div>
      <p className="text-sm font-medium text-slate-700">{title}</p>
      {description && <p className="text-xs text-slate-500 mt-1 max-w-sm">{description}</p>}
    </div>
  );
}
