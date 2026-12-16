import React from 'react'
import { FileCode2, GitPullRequest, Loader2, Play, Terminal, Zap } from 'lucide-react'

const SERVICES = ['payment-gateway', 'checkout-worker', 'auth-service', 'inventory-api']
const ENVIRONMENTS = ['prod-ap-south-1', 'prod-us-east-1', 'staging-ap-south-1']

export default function PipelineSimulatorPane({
  scenarios,
  selectedScenarioId,
  form,
  onSelectScenario,
  onChangeForm,
  onAnalyze,
  analyzing,
}) {
  return (
    <section className="flex h-full flex-col rounded-xl border border-slate-800/90 bg-[#0c1220] shadow-xl">
      <div className="border-b border-slate-800 px-4 py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <GitPullRequest className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-semibold tracking-tight text-white">
              Incoming Pipeline &amp; PR Simulator
            </h2>
          </div>
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-400">
            CI/CD INPUT
          </span>
        </div>
        <p className="mt-0.5 text-xs text-slate-400">
          Trigger a real PR diff or failed build log, or paste your own telemetry.
        </p>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {/* One-Click Scenarios */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            <span>One-Click Judge Scenarios</span>
            <span className="font-mono text-cyan-400/90">3 presets</span>
          </div>
          <div className="space-y-2">
            {scenarios.map((sc) => {
              const selected = selectedScenarioId === sc.id
              return (
                <button
                  key={sc.id}
                  type="button"
                  onClick={() => onSelectScenario(sc)}
                  className={`w-full rounded-lg border p-2.5 text-left transition ${
                    selected
                      ? 'border-cyan-500/60 bg-cyan-500/10 shadow-[0_0_15px_rgba(34,211,238,0.08)]'
                      : 'border-slate-800 bg-[#060911]/70 hover:border-slate-700 hover:bg-slate-900/70'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-100">{sc.title}</span>
                    <span
                      className={`shrink-0 rounded px-1.5 py-0.5 font-mono text-[9px] font-bold ${
                        sc.event_type === 'build_failure_log'
                          ? 'bg-rose-500/20 text-rose-300'
                          : 'bg-amber-500/20 text-amber-300'
                      }`}
                    >
                      {sc.badge}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400">{sc.subtitle}</p>
                </button>
              )
            })}
          </div>
        </div>

        {/* Metadata Inputs */}
        <div className="grid grid-cols-2 gap-2.5">
          <div>
            <label className="mb-1 block font-mono text-[10px] uppercase text-slate-400">
              Microservice
            </label>
            <select
              value={form.service}
              onChange={(e) => onChangeForm({ service: e.target.value })}
              className="w-full rounded-lg border border-slate-700/80 bg-[#060911] px-2.5 py-1.5 font-mono text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
            >
              {SERVICES.map((svc) => (
                <option key={svc} value={svc}>
                  {svc}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block font-mono text-[10px] uppercase text-slate-400">
              Environment
            </label>
            <select
              value={form.environment}
              onChange={(e) => onChangeForm({ environment: e.target.value })}
              className="w-full rounded-lg border border-slate-700/80 bg-[#060911] px-2.5 py-1.5 font-mono text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
            >
              {ENVIRONMENTS.map((env) => (
                <option key={env} value={env}>
                  {env}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="mb-1 block font-mono text-[10px] uppercase text-slate-400">
            Analysis Mode
          </label>
          <div className="grid grid-cols-3 gap-1.5">
            {[
              { id: 'pre_deploy_diff', label: 'PR Diff' },
              { id: 'build_failure_log', label: 'Build Failure' },
              { id: 'custom_input', label: 'Custom Log' },
            ].map((mode) => (
              <button
                key={mode.id}
                type="button"
                onClick={() => onChangeForm({ event_type: mode.id })}
                className={`rounded-md border px-2 py-1 text-[11px] font-medium transition ${
                  form.event_type === mode.id
                    ? 'border-violet-500/60 bg-violet-500/15 text-violet-200'
                    : 'border-slate-800 bg-[#060911] text-slate-400 hover:text-slate-200'
                }`}
              >
                {mode.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="mb-1 flex items-center gap-1.5 font-mono text-[10px] uppercase text-slate-400">
            <FileCode2 className="h-3 w-3 text-slate-500" />
            Changed Files (comma-separated)
          </label>
          <input
            type="text"
            value={form.changedFilesText}
            onChange={(e) => onChangeForm({ changedFilesText: e.target.value })}
            placeholder="k8s/deployment.yaml, application-prod.yml"
            className="w-full rounded-lg border border-slate-700/80 bg-[#060911] px-2.5 py-1.5 font-mono text-[11px] text-slate-200 focus:border-cyan-500 focus:outline-none"
          />
        </div>

        <div>
          <label className="mb-1 flex items-center justify-between font-mono text-[10px] uppercase text-slate-400">
            <span className="flex items-center gap-1.5">
              <Terminal className="h-3 w-3 text-slate-500" />
              PR Diff / CI/CD Error Log
            </span>
            <span className="text-[10px] text-slate-500">{form.diff_or_log.length} chars</span>
          </label>
          <textarea
            rows={11}
            value={form.diff_or_log}
            onChange={(e) => onChangeForm({ diff_or_log: e.target.value })}
            placeholder="Paste git diff, Dockerfile/YAML changes, or kubectl/Terraform failure logs..."
            className="w-full rounded-lg border border-slate-700/80 bg-[#060911] p-2.5 font-mono text-[11px] leading-relaxed text-emerald-200/95 focus:border-cyan-500 focus:outline-none"
          />
        </div>

        <label className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-800 bg-[#060911]/80 px-3 py-2">
          <div className="flex items-center gap-2">
            <Zap className="h-3.5 w-3.5 text-violet-400" />
            <span className="text-xs text-slate-300">Compare vs. Stateless Generic LLM</span>
          </div>
          <input
            type="checkbox"
            checked={form.include_stateless_comparison}
            onChange={(e) => onChangeForm({ include_stateless_comparison: e.target.checked })}
            className="h-4 w-4 accent-cyan-400"
          />
        </label>
      </div>

      <div className="border-t border-slate-800 p-4">
        <button
          type="button"
          disabled={analyzing || form.diff_or_log.trim().length < 5}
          onClick={onAnalyze}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-violet-500 px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-slate-950 shadow-[0_0_24px_rgba(34,211,238,0.28)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {analyzing ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Running Recall + Reflect + Groq...</span>
            </>
          ) : (
            <>
              <Play className="h-4 w-4 fill-current" />
              <span>Run Pipeline Guardian</span>
            </>
          )}
        </button>
      </div>
    </section>
  )
}
