import React, { useState } from 'react'
import {
  AlertTriangle,
  BookmarkCheck,
  Check,
  CheckCircle2,
  Columns2,
  Copy,
  FileWarning,
  Loader2,
  ShieldCheck,
  Sparkles,
  TerminalSquare,
} from 'lucide-react'
import RiskGauge from './RiskGauge'

export default function AnalysisCenterPane({
  analysis,
  analyzing,
  error,
  onRetainResolution,
  retaining,
  retainSuccess,
}) {
  const [viewMode, setViewMode] = useState('split') // 'split' | 'deep'
  const [copiedCmd, setCopiedCmd] = useState(false)
  const [showRetainForm, setShowRetainForm] = useState(false)
  const [retainNote, setRetainNote] = useState('')
  const [retainOutcome, setRetainOutcome] = useState('mitigated')
  const [customRule, setCustomRule] = useState('')

  const copyCommand = async (cmd) => {
    if (!cmd) return
    try {
      await navigator.clipboard.writeText(cmd)
      setCopiedCmd(true)
      setTimeout(() => setCopiedCmd(false), 1800)
    } catch {
      // ignore clipboard errors
    }
  }

  const handleConfirmRetain = async (e) => {
    e.preventDefault()
    if (!analysis) return
    const diag = analysis.hindsight_diagnosis
    await onRetainResolution({
      service: analysis.service,
      environment: analysis.environment,
      commit_sha: 'live-triage',
      pipeline_stage: analysis.event_type,
      symptom: diag.predicted_failure_mode,
      root_cause: diag.root_cause_hypothesis,
      resolution: customRule.trim() || diag.recommended_fix,
      rollback_command: diag.rollback_command,
      outcome: retainOutcome,
      engineer_note: retainNote.trim(),
    })
    setShowRetainForm(false)
    setRetainNote('')
    setCustomRule('')
  }

  if (analyzing) {
    return (
      <section className="flex h-full flex-col items-center justify-center rounded-xl border border-slate-800/90 bg-[#0c1220] p-8 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-cyan-500/40 bg-cyan-500/10">
          <Loader2 className="h-7 w-7 animate-spin text-cyan-400" />
        </div>
        <h3 className="mt-4 text-sm font-semibold text-white">
          Querying Hindsight TEMPR Memory &amp; Groq Reasoning...
        </h3>
        <p className="mt-1.5 max-w-md text-xs text-slate-400">
          Running <code className="text-cyan-300">recall()</code> across past incidents, synthesizing
          cross-deployment patterns via <code className="text-violet-300">reflect()</code>, and scoring
          deployment risk.
        </p>
      </section>
    )
  }

  if (error) {
    return (
      <section className="flex h-full flex-col items-center justify-center rounded-xl border border-rose-500/40 bg-[#0c1220] p-8 text-center">
        <AlertTriangle className="h-10 w-10 text-rose-400" />
        <h3 className="mt-3 text-sm font-semibold text-rose-200">Pipeline Analysis Error</h3>
        <p className="mt-1.5 max-w-lg font-mono text-xs text-rose-300/90">{error}</p>
      </section>
    )
  }

  if (!analysis) {
    return (
      <section className="flex h-full flex-col items-center justify-center rounded-xl border border-slate-800/90 bg-[#0c1220] p-8 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-slate-700 bg-slate-900">
          <ShieldCheck className="h-7 w-7 text-cyan-400" />
        </div>
        <h3 className="mt-4 text-base font-semibold text-white">
          Ready to Guard Your Deployment Pipeline
        </h3>
        <p className="mt-2 max-w-md text-xs leading-relaxed text-slate-400">
          Select a demo stage in the top bar (<span className="text-cyan-300">Day 1</span> vs{' '}
          <span className="text-cyan-300">Week 2</span> vs{' '}
          <span className="text-violet-300">Week 6</span>), pick a scenario on the left, and click{' '}
          <strong className="text-slate-200">Run Pipeline Guardian</strong> to inspect the difference
          between a stateless LLM and Hindsight persistent memory.
        </p>
      </section>
    )
  }

  const hDiag = analysis.hindsight_diagnosis
  const sDiag = analysis.stateless_diagnosis

  return (
    <section className="flex h-full flex-col rounded-xl border border-slate-800/90 bg-[#0c1220] shadow-xl">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-4 py-3">
        <div>
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-violet-400" />
            <h2 className="text-sm font-semibold text-white">
              Guardian Verdict: <span className="font-mono text-cyan-300">{analysis.service}</span>
            </h2>
            <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
              {analysis.environment}
            </span>
          </div>
          <p className="mt-0.5 font-mono text-[10px] text-slate-400">
            Bank memories: {analysis.memory_count_in_bank} • Recall hits: {analysis.recalled_memories.length} (
            {analysis.recall_latency_ms}ms) • Model: {hDiag.model_used}
            {hDiag.fallback_triggered ? ' (fallback)' : ''}
          </p>
        </div>

        <div className="flex items-center gap-1.5">
          {sDiag && (
            <div className="flex rounded-lg border border-slate-800 bg-[#060911] p-0.5">
              <button
                type="button"
                onClick={() => setViewMode('split')}
                className={`flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-medium ${
                  viewMode === 'split'
                    ? 'bg-cyan-500/20 text-cyan-200'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Columns2 className="h-3 w-3" />
                Split Comparison
              </button>
              <button
                type="button"
                onClick={() => setViewMode('deep')}
                className={`rounded-md px-2.5 py-1 text-[11px] font-medium ${
                  viewMode === 'deep'
                    ? 'bg-violet-500/20 text-violet-200'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Guardian Only
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={() => setShowRetainForm((v) => !v)}
            className="flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-semibold text-emerald-200 transition hover:bg-emerald-500/25"
          >
            <BookmarkCheck className="h-3.5 w-3.5" />
            <span>Resolve &amp; Retain to Memory</span>
          </button>
        </div>
      </div>

      {/* Warnings if Hindsight unconfigured/offline */}
      {analysis.warnings?.length > 0 && (
        <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
          {analysis.warnings.join(' | ')}
        </div>
      )}

      {retainSuccess && (
        <div className="flex items-center gap-2 border-b border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-200">
          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          <span>{retainSuccess}</span>
        </div>
      )}

      {/* Retain / Teach Agent Form */}
      {showRetainForm && (
        <form
          onSubmit={handleConfirmRetain}
          className="space-y-2.5 border-b border-slate-800 bg-[#080e1a] p-4"
        >
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-semibold text-emerald-300">
              Persist Resolution / Override Rule to Hindsight Bank
            </h4>
            <select
              value={retainOutcome}
              onChange={(e) => setRetainOutcome(e.target.value)}
              className="rounded border border-slate-700 bg-[#060911] px-2 py-1 font-mono text-[11px] text-slate-200"
            >
              <option value="mitigated">mitigated</option>
              <option value="rolled_back">rolled_back</option>
              <option value="override_approved">override_approved</option>
              <option value="rule_learned">rule_learned</option>
            </select>
          </div>
          <input
            type="text"
            value={customRule}
            onChange={(e) => setCustomRule(e.target.value)}
            placeholder="Override resolution or teach a new rule (defaults to Guardian recommended fix)"
            className="w-full rounded-lg border border-slate-700 bg-[#060911] px-3 py-1.5 text-xs text-slate-100 focus:border-emerald-500 focus:outline-none"
          />
          <div className="flex gap-2">
            <input
              type="text"
              value={retainNote}
              onChange={(e) => setRetainNote(e.target.value)}
              placeholder="Optional SRE post-mortem note (e.g., 'Verified with DBA: max_connections=200 on db-prod-01')"
              className="flex-1 rounded-lg border border-slate-700 bg-[#060911] px-3 py-1.5 text-xs text-slate-100 focus:border-emerald-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={retaining}
              className="flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-1.5 text-xs font-bold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              {retaining ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <BookmarkCheck className="h-3.5 w-3.5" />}
              Save to Hindsight
            </button>
          </div>
        </form>
      )}

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4">
        <div className={viewMode === 'split' && sDiag ? 'grid grid-cols-1 gap-4 xl:grid-cols-2' : 'space-y-4'}>
          {/* Stateless LLM Column */}
          {viewMode === 'split' && sDiag && (
            <div className="flex flex-col rounded-xl border border-slate-800 bg-[#060911]/85 p-4">
              <div className="mb-3 flex items-center justify-between border-b border-slate-800/80 pb-2.5">
                <div>
                  <span className="rounded border border-slate-700 bg-slate-800/80 px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-slate-300">
                    Without Hindsight
                  </span>
                  <h3 className="mt-1 text-xs font-semibold text-slate-300">
                    Stateless Generic LLM (Zero History)
                  </h3>
                </div>
                <RiskGauge score={sDiag.risk_score} level={sDiag.risk_level} />
              </div>

              <div className="space-y-3 text-xs">
                <div>
                  <div className="font-mono text-[10px] uppercase text-slate-500">Predicted Failure Mode</div>
                  <p className="mt-0.5 font-medium text-slate-200">{sDiag.predicted_failure_mode}</p>
                </div>
                <div>
                  <div className="font-mono text-[10px] uppercase text-slate-500">Generic Analysis</div>
                  <p className="mt-0.5 leading-relaxed text-slate-400">{sDiag.root_cause_hypothesis}</p>
                </div>
                <div>
                  <div className="font-mono text-[10px] uppercase text-slate-500">Suggested Fix</div>
                  <p className="mt-0.5 leading-relaxed text-slate-300">{sDiag.recommended_fix}</p>
                </div>
                <div>
                  <div className="font-mono text-[10px] uppercase text-slate-500">Historical Citations</div>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {sDiag.evidence_citations.map((c, idx) => (
                      <span
                        key={idx}
                        className="rounded border border-slate-800 bg-slate-900 px-2 py-0.5 font-mono text-[10px] text-slate-500"
                      >
                        {c}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-2.5 text-[11px] text-slate-400">
                  <span className="font-semibold text-slate-300">Blind Spot:</span> {sDiag.confidence_reasoning}
                </div>
              </div>
            </div>
          )}

          {/* Hindsight-Powered Guardian Column */}
          <div className="flex flex-col rounded-xl border border-cyan-500/40 bg-gradient-to-b from-[#0b1729] to-[#060911] p-4 shadow-[0_0_24px_rgba(34,211,238,0.08)]">
            <div className="mb-3 flex items-center justify-between border-b border-cyan-500/20 pb-2.5">
              <div>
                <span className="rounded border border-cyan-500/40 bg-cyan-500/15 px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-cyan-300">
                  With Hindsight Memory
                </span>
                <h3 className="mt-1 text-xs font-semibold text-white">
                  DeployMind Principal SRE Guardian
                </h3>
              </div>
              <RiskGauge score={hDiag.risk_score} level={hDiag.risk_level} />
            </div>

            <div className="space-y-3 text-xs">
              <div>
                <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase text-cyan-400">
                  <FileWarning className="h-3 w-3" />
                  Predicted Failure Mode
                </div>
                <p className="mt-0.5 font-semibold text-white">{hDiag.predicted_failure_mode}</p>
              </div>

              <div>
                <div className="font-mono text-[10px] uppercase text-cyan-400">
                  Memory-Grounded Root Cause
                </div>
                <p className="mt-0.5 leading-relaxed text-slate-200">{hDiag.root_cause_hypothesis}</p>
              </div>

              <div>
                <div className="font-mono text-[10px] uppercase text-violet-300">
                  Cited Incidents &amp; Commits
                </div>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {hDiag.evidence_citations.map((c, idx) => (
                    <span
                      key={idx}
                      className="rounded border border-violet-500/35 bg-violet-500/15 px-2 py-0.5 font-mono text-[10px] text-violet-200"
                    >
                      {c}
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <div className="font-mono text-[10px] uppercase text-emerald-400">Recommended Fix</div>
                <p className="mt-0.5 leading-relaxed text-emerald-100/95">{hDiag.recommended_fix}</p>
              </div>

              <div>
                <div className="mb-1 flex items-center justify-between font-mono text-[10px] uppercase text-amber-300">
                  <span className="flex items-center gap-1">
                    <TerminalSquare className="h-3 w-3" />
                    Exact Rollback / Mitigation Command
                  </span>
                  <button
                    type="button"
                    onClick={() => copyCommand(hDiag.rollback_command)}
                    className="flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[10px] text-slate-300 hover:border-cyan-500/50"
                  >
                    {copiedCmd ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                    {copiedCmd ? 'Copied' : 'Copy'}
                  </button>
                </div>
                <pre className="overflow-x-auto rounded-lg border border-slate-800 bg-[#04070d] p-2.5 font-mono text-[11px] text-amber-200">
                  {hDiag.rollback_command}
                </pre>
              </div>

              {hDiag.rollout_checklist?.length > 0 && (
                <div>
                  <div className="font-mono text-[10px] uppercase text-cyan-400">
                    Safe Rollout Checklist
                  </div>
                  <ul className="mt-1 space-y-1">
                    {hDiag.rollout_checklist.map((step, i) => (
                      <li key={i} className="flex items-start gap-2 text-[11px] text-slate-300">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" />
                        <span>{step}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="rounded-lg border border-cyan-500/20 bg-cyan-950/20 p-2.5 text-[11px] text-cyan-100/80">
                <span className="font-semibold text-cyan-300">Confidence Reasoning:</span>{' '}
                {hDiag.confidence_reasoning}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
