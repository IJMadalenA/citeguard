"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ResearchListItem, StatusCount } from "@/lib/types";
import { formatMs, statusLabels, truncate } from "@/lib/format";

const tooltipStyle = {
  background: "#121824",
  border: "1px solid #2e3a4d",
  borderRadius: 10,
  fontSize: 12,
  color: "#e8edf6",
};

const axisStyle = { fill: "#5d6a7e", fontSize: 11 };

const statusColors: Record<string, string> = {
  answered: "#3ddc97",
  partial_answer: "#f5b642",
  insufficient_evidence: "#ff6b6b",
  budget_exceeded: "#a78bfa",
  failed: "#8b97aa",
};

export function StatusBarChart({ data }: { data: StatusCount[] }) {
  const rows = data.map((item) => ({
    ...item,
    label: statusLabels[item.status] ?? item.status,
  }));
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={rows} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
        <CartesianGrid stroke="#202938" strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="label" tick={axisStyle} axisLine={false} tickLine={false} />
        <YAxis tick={axisStyle} axisLine={false} tickLine={false} allowDecimals={false} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#1a2230" }} />
        <Bar dataKey="count" radius={[4, 4, 0, 0]}>
          {rows.map((row) => (
            <Cell key={row.status} fill={statusColors[row.status] ?? "#5aa9ff"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function BaselineChart({
  denseRecall,
  hybridRecall,
  agenticRecall,
  denseMrr,
  hybridMrr,
  agenticMrr,
}: {
  denseRecall: number;
  hybridRecall: number;
  agenticRecall: number;
  denseMrr: number;
  hybridMrr: number;
  agenticMrr: number;
}) {
  const data = [
    { name: "Dense", recall: denseRecall, mrr: denseMrr },
    { name: "Híbrida", recall: hybridRecall, mrr: hybridMrr },
    { name: "Agéntica", recall: agenticRecall, mrr: agenticMrr },
  ];
  return (
    <ResponsiveContainer width="100%" height={230}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
        <CartesianGrid stroke="#202938" strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="name" tick={axisStyle} axisLine={false} tickLine={false} />
        <YAxis tick={axisStyle} axisLine={false} tickLine={false} domain={[0, 1]} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#1a2230" }} />
        <Legend wrapperStyle={{ fontSize: 11, color: "#8b97aa" }} />
        <Bar dataKey="recall" name="Recall@6" fill="#3ddc97" radius={[4, 4, 0, 0]} />
        <Bar dataKey="mrr" name="MRR" fill="#5aa9ff" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function LatencyChart({ runs }: { runs: ResearchListItem[] }) {
  const data = [...runs]
    .reverse()
    .map((run, index) => ({
      index: index + 1,
      latency: run.total_latency_ms,
      question: truncate(run.question, 44),
    }));
  return (
    <ResponsiveContainer width="100%" height={220}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
        <defs>
          <linearGradient id="latency" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#5aa9ff" stopOpacity={0.28} />
            <stop offset="95%" stopColor="#5aa9ff" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="#202938" strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="index" tick={axisStyle} axisLine={false} tickLine={false} />
        <YAxis tick={axisStyle} axisLine={false} tickLine={false} />
        <Tooltip
          contentStyle={tooltipStyle}
          cursor={{ stroke: "#2e3a4d" }}
          formatter={(value) => [formatMs(Number(value ?? 0)), "Latencia"]}
          labelFormatter={(_, payload) =>
            payload?.[0]?.payload?.question ?? "Run"
          }
        />
        <Area
          type="monotone"
          dataKey="latency"
          stroke="#5aa9ff"
          strokeWidth={2}
          fill="url(#latency)"
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function EvalLineChart({ rows }: { rows: Array<{ id: string; recall_at_6: number }> }) {
  const data = rows.map((row) => ({ name: row.id, recall: row.recall_at_6 }));
  return (
    <ResponsiveContainer width="100%" height={220}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
        <CartesianGrid stroke="#202938" strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="name" hide />
        <YAxis domain={[0, 1]} tick={axisStyle} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={tooltipStyle} />
        <Line type="monotone" dataKey="recall" stroke="#3ddc97" strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
