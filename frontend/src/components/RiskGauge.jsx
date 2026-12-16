import React from 'react'

export default function RiskGauge({ score = 0, level = 'MEDIUM' }) {
  const clamped = Math.max(0, Math.min(100, Number(score) || 0))
  const radius = 32
  const circumference = 2 * Math.PI * radius
  const dashOffset = circumference - (clamped / 100) * circumference

  const colorMap = {
    CRITICAL: { stroke: '#fb7185', text: 'text-rose-400', badge: 'bg-rose-500/20 text-rose-300 border-rose-500/40' },
    HIGH: { stroke: '#fb923c', text: 'text-orange-400', badge: 'bg-orange-500/20 text-orange-300 border-orange-500/40' },
    MEDIUM: { stroke: '#facc15', text: 'text-amber-300', badge: 'bg-amber-500/20 text-amber-300 border-amber-500/40' },
    LOW: { stroke: '#34d399', text: 'text-emerald-400', badge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40' },
  }
  const palette = colorMap[level] || colorMap.MEDIUM

  return (
    <div className="flex items-center gap-3">
      <div className="relative flex h-20 w-20 items-center justify-center">
        <svg className="h-20 w-20 -rotate-90" viewBox="0 0 80 80">
          <circle
            cx="40"
            cy="40"
            r={radius}
            fill="none"
            stroke="#1e293b"
            strokeWidth="7"
          />
          <circle
            cx="40"
            cy="40"
            r={radius}
            fill="none"
            stroke={palette.stroke}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            className="transition-all duration-500"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className={`font-mono text-xl font-bold ${palette.text}`}>{clamped}</span>
          <span className="font-mono text-[9px] text-slate-500">/100</span>
        </div>
      </div>
      <div>
        <span className={`inline-block rounded border px-2 py-0.5 font-mono text-[10px] font-bold ${palette.badge}`}>
          {level} RISK
        </span>
        <p className="mt-1 text-[11px] text-slate-400">Pre-deploy / Triage Score</p>
      </div>
    </div>
  )
}
