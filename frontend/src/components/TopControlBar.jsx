import React from 'react'
import {
  BrainCircuit,
  Cpu,
  Database,
  Loader2,
  RotateCcw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'

const STAGES = [
  { id: 'day_1', label: 'Day 1: Cold Start', sub: '0 runs' },
  { id: 'week_2', label: 'Week 2: 5 Runs', sub: 'early memory' },
  { id: 'week_6', label: 'Week 6: 20 Runs + Reflect', sub: 'principal SRE' },
]

export default function TopControlBar({
  health,
  stageStatus,
  activeStage,
  stageLoading,
  onSelectStage,
  onReset,
  activeModel,
}) {
  const hindsightOk = Boolean(stageStatus?.hindsight_connected ?? health?.hindsight_reachable)
  const groqOk = Boolean(health?.groq_configured)
  const memoryCount = stageStatus?.retained_count ?? health?.retained_count ?? 0
  const displayedModel = activeModel || health?.primary_model || 'openai/gpt-oss-120b'

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-[#060911]/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1760px] flex-wrap items-center justify-between gap-3 px-4 py-2.5">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-500/40 bg-cyan-500/10 shadow-[0_0_20px_rgba(34,211,238,0.18)]">
            <ShieldAlert className="h-5 w-5 text-cyan-400" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-base font-bold tracking-tight text-white">DeployMind</span>
              <span className="rounded border border-violet-500/30 bg-violet-500/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-violet-300">
                Pipeline Guardian
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Persistent CI/CD Intelligence via <span className="text-cyan-300">Vectorize Hindsight</span> &amp;{' '}
              <span className="text-emerald-300">Groq</span>
            </p>
          </div>
        </div>

        {/* One-Click Demo Progression Bar */}
        <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-slate-800 bg-[#0c1220] p-1">
          {STAGES.map((st) => {
            const isActive = activeStage === st.id
            return (
              <button
                key={st.id}
                disabled={stageLoading}
                onClick={() => onSelectStage(st.id)}
                className={`group flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-all ${
                  isActive
                    ? 'border border-cyan-400/50 bg-cyan-500/15 text-cyan-200 shadow-[0_0_12px_rgba(34,211,238,0.15)]'
                    : 'border border-transparent text-slate-400 hover:bg-slate-800/70 hover:text-slate-200'
                } disabled:opacity-50`}
              >
                {stageLoading && isActive ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-cyan-300" />
                ) : st.id === 'week_6' ? (
                  <Sparkles className={`h-3.5 w-3.5 ${isActive ? 'text-violet-300' : 'text-slate-500'}`} />
                ) : (
                  <Database className={`h-3.5 w-3.5 ${isActive ? 'text-cyan-300' : 'text-slate-500'}`} />
                )}
                <span>{st.label}</span>
              </button>
            )
          })}

          <div className="mx-1 h-5 w-px bg-slate-800" />

          <button
            disabled={stageLoading}
            onClick={onReset}
            title="Wipe Hindsight memory bank back to Day 1"
            className="flex items-center gap-1.5 rounded-lg border border-rose-500/25 bg-rose-500/10 px-2.5 py-1.5 text-xs font-medium text-rose-300 transition hover:bg-rose-500/20 disabled:opacity-50"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset Memory</span>
          </button>
        </div>

        {/* Status Badges */}
        <div className="flex flex-wrap items-center gap-2">
          <div
            className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-mono ${
              hindsightOk
                ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300'
                : 'border-amber-500/40 bg-amber-500/10 text-amber-300'
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                hindsightOk ? 'bg-emerald-400 shadow-[0_0_8px_#34d399]' : 'bg-amber-400'
              }`}
            />
            <BrainCircuit className="h-3.5 w-3.5" />
            <span>
              Hindsight: {hindsightOk ? 'LIVE' : 'DISCONNECTED'} ({memoryCount})
            </span>
          </div>

          <div
            className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-mono ${
              groqOk
                ? 'border-cyan-500/35 bg-cyan-500/10 text-cyan-200'
                : 'border-rose-500/40 bg-rose-500/10 text-rose-300'
            }`}
          >
            <Cpu className="h-3.5 w-3.5" />
            <span>Groq: {groqOk ? displayedModel : 'API KEY MISSING'}</span>
          </div>
        </div>
      </div>
    </header>
  )
}
