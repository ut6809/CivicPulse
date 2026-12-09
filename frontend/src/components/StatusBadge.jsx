import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  PlayCircle,
  XCircle,
} from "lucide-react";

const SEVERITY_CONFIG = {
  CRITICAL: {
    classes: "bg-red-100 text-red-900 border-red-300",
    Icon: AlertOctagon,
    label: "CRITICAL",
  },
  HIGH: {
    classes: "bg-orange-100 text-orange-900 border-orange-300",
    Icon: AlertTriangle,
    label: "HIGH",
  },
  MEDIUM: {
    classes: "bg-amber-100 text-amber-900 border-amber-300",
    Icon: Info,
    label: "MEDIUM",
  },
  LOW: {
    classes: "bg-slate-100 text-slate-800 border-slate-300",
    Icon: Info,
    label: "LOW",
  },
};

const STATUS_CONFIG = {
  PENDING_APPROVAL: {
    classes: "bg-amber-100 text-amber-900 border-amber-300",
    Icon: Clock,
    label: "Pending Approval",
  },
  PENDING: {
    classes: "bg-amber-100 text-amber-900 border-amber-300",
    Icon: Clock,
    label: "Pending",
  },
  APPROVED: {
    classes: "bg-emerald-100 text-emerald-900 border-emerald-300",
    Icon: CheckCircle2,
    label: "Approved",
  },
  SIMULATED_DISPATCH: {
    classes: "bg-indigo-100 text-indigo-900 border-indigo-300",
    Icon: PlayCircle,
    label: "Simulated Dispatch",
  },
  REJECTED: {
    classes: "bg-red-100 text-red-900 border-red-300",
    Icon: XCircle,
    label: "Rejected",
  },
  SUPERSEDED: {
    classes: "bg-slate-100 text-slate-700 border-slate-300",
    Icon: Info,
    label: "Superseded",
  },
  OPEN: {
    classes: "bg-blue-100 text-blue-900 border-blue-300",
    Icon: Info,
    label: "Open",
  },
  RESOLVED: {
    classes: "bg-emerald-100 text-emerald-900 border-emerald-300",
    Icon: CheckCircle2,
    label: "Resolved",
  },
};

export function SeverityBadge({ level }) {
  const cfg = SEVERITY_CONFIG[level] || SEVERITY_CONFIG.LOW;
  const { Icon } = cfg;
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cfg.classes}`}
    >
      <Icon className="w-3.5 h-3.5" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}

export function StatusBadge({ status }) {
  const cfg = STATUS_CONFIG[status] || {
    classes: "bg-slate-100 text-slate-800 border-slate-300",
    Icon: Info,
    label: status,
  };
  const { Icon } = cfg;
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cfg.classes}`}
    >
      <Icon className="w-3.5 h-3.5" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}
