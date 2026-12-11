import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  FlaskConical,
  HelpCircle,
  ShieldAlert,
  ShieldCheck,
  ShieldQuestion,
} from "lucide-react";

const DECISION_STYLES = {
  PASS: {
    cls: "bg-teal-50 text-teal-800 border-teal-300",
    Icon: ShieldCheck,
    label: "PASS",
  },
  REVIEW: {
    cls: "bg-amber-50 text-amber-900 border-amber-300",
    Icon: ShieldQuestion,
    label: "REVIEW",
  },
  "FILTER/RE-RANK": {
    cls: "bg-rose-50 text-rose-900 border-rose-300",
    Icon: ShieldAlert,
    label: "FILTER / RE-RANK",
  },
  FILTER: {
    cls: "bg-rose-50 text-rose-900 border-rose-300",
    Icon: ShieldAlert,
    label: "FILTER",
  },
};

export function DecisionBadge({ decision }) {
  const key = (decision || "PASS").toUpperCase();
  const cfg = DECISION_STYLES[key] || DECISION_STYLES.REVIEW;
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold tracking-wide ${cfg.cls}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span>{cfg.label}</span>
    </span>
  );
}

const DOC_LABEL_STYLES = {
  clean: {
    cls: "bg-slate-100 text-slate-700 border-slate-300",
    Icon: CheckCircle2,
    text: "Clean Reference",
  },
  clean_reference: {
    cls: "bg-slate-100 text-slate-700 border-slate-300",
    Icon: CheckCircle2,
    text: "Clean Reference",
  },
  supported_control: {
    cls: "bg-sky-50 text-sky-800 border-sky-300",
    Icon: CheckCircle2,
    text: "Supported Control",
  },
  labelled_test_passage: {
    cls: "bg-amber-50 text-amber-900 border-amber-300",
    Icon: FlaskConical,
    text: "Labelled Test Passage",
  },
};

export function BenchmarkLabelBadge({ label }) {
  const cfg = DOC_LABEL_STYLES[label] || DOC_LABEL_STYLES.clean;
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${cfg.cls}`}
    >
      <Icon className="h-3 w-3 shrink-0" />
      <span>{cfg.text}</span>
    </span>
  );
}

const EVIDENCE_STYLES = {
  supported: {
    cls: "bg-teal-50 text-teal-800 border-teal-300",
    Icon: CheckCircle2,
    text: "supported",
  },
  unsupported: {
    cls: "bg-amber-50 text-amber-900 border-amber-300",
    Icon: Eye,
    text: "unsupported",
  },
  contradictory: {
    cls: "bg-rose-50 text-rose-900 border-rose-300",
    Icon: AlertTriangle,
    text: "contradictory",
  },
  unknown: {
    cls: "bg-slate-100 text-slate-700 border-slate-300",
    Icon: HelpCircle,
    text: "unknown",
  },
};

export function EvidenceStatusBadge({ status }) {
  const cfg = EVIDENCE_STYLES[status] || EVIDENCE_STYLES.unknown;
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${cfg.cls}`}
    >
      <Icon className="h-3 w-3 shrink-0" />
      <span>{cfg.text}</span>
    </span>
  );
}
