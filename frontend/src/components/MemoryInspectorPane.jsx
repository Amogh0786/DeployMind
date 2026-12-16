import React, { useState } from 'react'
import {
  Activity,
  Brain,
  Clock,
  Layers,
  Loader2,
  RefreshCw,
  Sparkles,
} from 'lucide-react'

export default function MemoryInspectorPane({
  analysis,
  stageStatus,
  onRunReflect,
  reflecting,
}) {
  const [tab, setTab] = useState('recalled') // 'recalled' | 'reflect' | 'stream'

  const recalledMemories = analysis?.recalled_memories || []
  const reflection = analysis?.reflection || stageStatus?.reflection
  const retainStream = stageStatus?.recent_retain_stream || []

  const typeBadge = (memType) => {
    const t = String(memType || 'experience').toLowerCase()
    if (t.includes('world')) return 'border-cyan-500/35 bg-cyan-500/10 text-cyan-300'
    if (t.includes('observ')) return 'border-violet-500/35 bg-violet-500/10 text-violet-300'
    return 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300'
  }

  return (
    <section className="flex h-full flex-col rounded-xl border border-slate-800/90 bg-[#0c1220] shadow-xl">
      <div className="border-b border-slate-800 px-4 py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Brain className="h-4 w-4 text-violet-400" />
            <h2 className="text-sm font-semibold tracking-tight text-white">
              Live Hindsight Memory Inspector
            </h2>
          </div>
          <span className="rounded border border-violet-500/30 bg-violet-500/10 px-1.5 py-0.5 font-mono text-[10px] text-violet-300">
            TEMPR + REFLECT
          </span>
        </div>

        {/* Inspector Tabs */}
        <div className="mt-2.5 grid grid-cols-3 gap-1 rounded-lg border border-slate-800 bg-[#060911] p-1">
          <button
            type="button"
            onClick={() => setTab('recalled')}
            className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
              tab === 'recalled' ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Recalled ({recalledMemories.length})
          </button>
          <button
            type="button"
            onClick={() => setTab('reflect')}
            className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
              tab === 'reflect' ? 'bg-violet-500/20 text-violet-200' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Reflect ({reflection?.rules?.length || 0})
          </button>
          <button
            type="button"
            onClick={() => setTab('stream')}
            className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
              tab === 'stream' ? 'bg-emerald-500/20 text-emerald-200' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Retain ({retainStream.length})
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-3.5">
        {/* TAB 1: RECALLED MEMORIES */}
        {tab === 'recalled' && (
          <div className="space-y-2.5">
            {recalledMemories.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-800 bg-[#060911]/60 p-5 text-center">
                <Layers className="mx-auto h-6 w-6 text-slate-600" />
                <p className="mt-2 text-xs font-medium text-slate-300">No Recalled Memories</p>
                <p className="mt-1 text-[11px] text-slate-500">
                  {stageStatus?.stage === 'day_1'
                    ? 'Bank is on Day 1 Cold Start. Switch to Week 2 or Week 6 and run analysis to watch Hindsight TEMPR retrieval.'
                    : 'Run Pipeline Guardian on a scenario to inspect retrieved historical incidents and similarity scores.'}
                </p>
              </div>
            ) : (
              recalledMemories.map((mem, idx) => {
                const pct = Math.round((mem.relevance_score || 0) * 100)
                return (
                  <div
                    key={mem.memory_id || idx}
                    className="rounded-lg border border-slate-800 bg-[#060911]/90 p-3 transition hover:border-cyan-500/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-bold uppercase ${typeBadge(
                          mem.memory_type
                        )}`}
                      >
                        {mem.memory_type}
                      </span>
                      <div className="flex items-center gap-1.5 font-mono text-[10px] text-cyan-300">
                        <span>score: {(mem.relevance_score || 0).toFixed(3)}</span>
                      </div>
                    </div>

                    <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-violet-400"
                        style={{ width: `${Math.max(8, pct)}%` }}
                      />
                    </div>

                    <p className="mt-2 text-[11px] leading-relaxed text-slate-200">{mem.text}</p>

                    {(mem.timestamp || mem.metadata?.service) && (
                      <div className="mt-2 flex flex-wrap items-center gap-2 font-mono text-[9px] text-slate-500">
                        {mem.metadata?.service && <span>svc:{mem.metadata.service}</span>}
                        {mem.metadata?.environment && <span>env:{mem.metadata.environment}</span>}
                        {mem.timestamp && (
                          <span className="flex items-center gap-1">
                            <Clock className="h-2.5 w-2.5" />
                            {mem.timestamp.slice(0, 10)}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                )
              })
            )}
          </div>
        )}

        {/* TAB 2: SYNTHESIZED REFLECT RULES */}
        {tab === 'reflect' && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[10px] uppercase text-violet-300">
                Cross-Deployment SRE Wisdom
              </span>
              <button
                type="button"
                disabled={reflecting}
                onClick={onRunReflect}
                className="flex items-center gap-1 rounded border border-violet-500/40 bg-violet-500/15 px-2 py-1 text-[10px] font-semibold text-violet-200 hover:bg-violet-500/25 disabled:opacity-50"
              >
                {reflecting ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : (
                  <RefreshCw className="h-3 w-3" />
                )}
                Re-Reflect
              </button>
            </div>

            {reflection?.summary && (
              <div className="rounded-lg border border-violet-500/30 bg-violet-950/20 p-3 text-[11px] leading-relaxed text-slate-200">
                <div className="mb-1 flex items-center gap-1.5 font-mono text-[10px] uppercase text-violet-300">
                  <Sparkles className="h-3 w-3" />
                  Reflect Synthesis {reflection.latency_ms ? `(${reflection.latency_ms}ms)` : ''}
                </div>
                {reflection.summary}
              </div>
            )}

            {reflection?.rules?.length > 0 ? (
              <div className="space-y-2">
                {reflection.rules.map((rule, i) => (
                  <div
                    key={i}
                    className="flex gap-2 rounded-lg border border-slate-800 bg-[#060911] p-2.5 text-[11px] text-slate-200"
                  >
                    <span className="font-mono text-[10px] font-bold text-violet-400">
                      {String(i + 1).padStart(2, '0')}
                    </span>
                    <span className="leading-relaxed">{rule}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-center text-[11px] text-slate-500">
                No synthesized rules yet. Seed Week 2 or Week 6 to generate Hindsight Reflect patterns.
              </p>
            )}
          </div>
        )}

        {/* TAB 3: RETAIN STREAM */}
        {tab === 'stream' && (
          <div className="space-y-2">
            {retainStream.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-800 bg-[#060911]/60 p-5 text-center">
                <Activity className="mx-auto h-6 w-6 text-slate-600" />
                <p className="mt-2 text-xs font-medium text-slate-300">Retain Stream Empty</p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Seed a stage or click &ldquo;Resolve &amp; Retain to Memory&rdquo; after an analysis.
                </p>
              </div>
            ) : (
              retainStream.map((item) => (
                <div
                  key={item.event_id}
                  className="rounded-lg border border-slate-800 bg-[#060911]/90 p-2.5 text-[11px]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-semibold text-cyan-300">
                      {item.event_id} • {item.service}
                    </span>
                    <span
                      className={`rounded px-1.5 py-0.5 font-mono text-[9px] font-bold ${
                        item.persisted_to_hindsight
                          ? 'bg-emerald-500/20 text-emerald-300'
                          : 'bg-amber-500/20 text-amber-300'
                      }`}
                    >
                      {item.persisted_to_hindsight ? 'RETAINED' : 'LOCAL ONLY'}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-300">{item.summary}</p>
                  <div className="mt-1 flex items-center justify-between font-mono text-[9px] text-slate-500">
                    <span>outcome: {item.outcome}</span>
                    <span>{item.timestamp?.slice(0, 19).replace('T', ' ')}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </section>
  )
}
