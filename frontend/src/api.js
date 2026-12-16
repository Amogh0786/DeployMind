const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  const text = await res.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = { detail: text }
  }
  if (!res.ok) {
    throw new Error(data?.detail || `HTTP ${res.status}`)
  }
  return data
}

export const api = {
  getHealth: () => request('/api/health'),
  getScenarios: () => request('/api/scenarios'),
  getStage: () => request('/api/stage'),
  setStage: (stage) =>
    request('/api/stage', {
      method: 'POST',
      body: JSON.stringify({ stage }),
    }),
  resetMemory: () =>
    request('/api/reset', {
      method: 'POST',
    }),
  runReflect: () =>
    request('/api/reflect', {
      method: 'POST',
    }),
  analyzePipeline: (payload) =>
    request('/api/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  retainIncident: (payload) =>
    request('/api/retain', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}
