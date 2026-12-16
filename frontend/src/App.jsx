import React, { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import TopControlBar from './components/TopControlBar'
import PipelineSimulatorPane from './components/PipelineSimulatorPane'
import AnalysisCenterPane from './components/AnalysisCenterPane'
import MemoryInspectorPane from './components/MemoryInspectorPane'

export default function App() {
  const [health, setHealth] = useState(null)
  const [scenarios, setScenarios] = useState([])
  const [selectedScenarioId, setSelectedScenarioId] = useState('scenario-a')
  const [stageStatus, setStageStatus] = useState(null)
  const [stageLoading, setStageLoading] = useState(false)

  const [form, setForm] = useState({
    event_type: 'pre_deploy_diff',
    service: 'payment-gateway',
    environment: 'prod-ap-south-1',
    pr_title: '',
    commit_sha: 'HEAD',
    changedFilesText: '',
    diff_or_log: '',
    include_stateless_comparison: true,
  })

  const [analysis, setAnalysis] = useState(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisError, setAnalysisError] = useState('')
  const [retaining, setRetaining] = useState(false)
  const [retainSuccess, setRetainSuccess] = useState('')
  const [reflecting, setReflecting] = useState(false)

  const applyScenarioToForm = useCallback((sc) => {
    if (!sc) return
    setSelectedScenarioId(sc.id)
    setForm((prev) => ({
      ...prev,
      event_type: sc.event_type,
      service: sc.service,
      environment: sc.environment,
      pr_title: sc.pr_title,
      commit_sha: sc.commit_sha,
      changedFilesText: (sc.changed_files || []).join(', '),
      diff_or_log: sc.diff_or_log,
    }))
  }, [])

  const loadBootstrap = useCallback(async () => {
    try {
      const [h, scList, st] = await Promise.all([
        api.getHealth(),
        api.getScenarios(),
        api.getStage(),
      ])
      setHealth(h)
      setScenarios(scList)
      setStageStatus(st)
      if (scList?.length > 0) {
        applyScenarioToForm(scList[0])
      }
    } catch (err) {
      setAnalysisError(`Backend connection failed: ${err.message}`)
    }
  }, [applyScenarioToForm])

  useEffect(() => {
    loadBootstrap()
  }, [loadBootstrap])

  const handleSelectStage = async (stageId) => {
    setStageLoading(true)
    setRetainSuccess('')
    try {
      const st = await api.setStage(stageId)
      setStageStatus(st)
      const h = await api.getHealth()
      setHealth(h)
    } catch (err) {
      setAnalysisError(`Stage switch failed: ${err.message}`)
    } finally {
      setStageLoading(false)
    }
  }

  const handleReset = async () => {
    setStageLoading(true)
    setRetainSuccess('')
    try {
      const st = await api.resetMemory()
      setStageStatus(st)
      setAnalysis(null)
      const h = await api.getHealth()
      setHealth(h)
    } catch (err) {
      setAnalysisError(`Reset failed: ${err.message}`)
    } finally {
      setStageLoading(false)
    }
  }

  const handleChangeForm = (patch) => {
    setForm((prev) => ({ ...prev, ...patch }))
  }

  const handleAnalyze = async () => {
    setAnalyzing(true)
    setAnalysisError('')
    setRetainSuccess('')
    try {
      const changedFiles = form.changedFilesText
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)

      const res = await api.analyzePipeline({
        scenario_id: selectedScenarioId,
        event_type: form.event_type,
        service: form.service,
        environment: form.environment,
        pr_title: form.pr_title,
        commit_sha: form.commit_sha,
        changed_files: changedFiles,
        diff_or_log: form.diff_or_log,
        include_stateless_comparison: form.include_stateless_comparison,
      })
      setAnalysis(res)
      const st = await api.getStage()
      setStageStatus(st)
    } catch (err) {
      setAnalysisError(err.message)
    } finally {
      setAnalyzing(false)
    }
  }

  const handleRetainResolution = async (payload) => {
    setRetaining(true)
    setRetainSuccess('')
    try {
      const entry = await api.retainIncident(payload)
      const [st, h] = await Promise.all([api.getStage(), api.getHealth()])
      setStageStatus(st)
      setHealth(h)
      setRetainSuccess(
        entry.persisted_to_hindsight
          ? `Retained to Hindsight bank (${entry.event_id}) and refreshed Reflect rules.`
          : `Saved to local stream (${entry.event_id}) — configure HINDSIGHT_API_KEY to persist remotely.`
      )
    } catch (err) {
      setAnalysisError(`Retain failed: ${err.message}`)
    } finally {
      setRetaining(false)
    }
  }

  const handleRunReflect = async () => {
    setReflecting(true)
    try {
      const synthesis = await api.runReflect()
      setStageStatus((prev) => (prev ? { ...prev, reflection: synthesis } : prev))
      setAnalysis((prev) => (prev ? { ...prev, reflection: synthesis } : prev))
    } catch (err) {
      setAnalysisError(`Reflect failed: ${err.message}`)
    } finally {
      setReflecting(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#060911] text-slate-100">
      <TopControlBar
        health={health}
        stageStatus={stageStatus}
        activeStage={stageStatus?.stage || health?.active_stage || 'day_1'}
        stageLoading={stageLoading}
        onSelectStage={handleSelectStage}
        onReset={handleReset}
        activeModel={analysis?.hindsight_diagnosis?.model_used}
      />

      {stageStatus?.warnings?.length > 0 && (
        <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-1.5 text-center font-mono text-[11px] text-amber-200">
          {stageStatus.warnings.join(' • ')}
        </div>
      )}

      <main className="mx-auto grid w-full max-w-[1760px] flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-12">
        <div className="lg:col-span-3 lg:h-[calc(100vh-92px)]">
          <PipelineSimulatorPane
            scenarios={scenarios}
            selectedScenarioId={selectedScenarioId}
            form={form}
            onSelectScenario={applyScenarioToForm}
            onChangeForm={handleChangeForm}
            onAnalyze={handleAnalyze}
            analyzing={analyzing}
          />
        </div>

        <div className="lg:col-span-5 lg:h-[calc(100vh-92px)]">
          <AnalysisCenterPane
            analysis={analysis}
            analyzing={analyzing}
            error={analysisError}
            onRetainResolution={handleRetainResolution}
            retaining={retaining}
            retainSuccess={retainSuccess}
          />
        </div>

        <div className="lg:col-span-4 lg:h-[calc(100vh-92px)]">
          <MemoryInspectorPane
            analysis={analysis}
            stageStatus={stageStatus}
            onRunReflect={handleRunReflect}
            reflecting={reflecting}
          />
        </div>
      </main>
    </div>
  )
}
