import apiClient from './apiClient'

export async function getHealth({ signal } = {}) {
  const { data } = await apiClient.get('/api/health', { signal })
  return {
    status: data?.status ?? null,
    app: data?.app ?? null,
    version: data?.version ?? null,
    database: data?.database ?? null,
    mockAi: data?.mock_ai ?? null,
    isHealthy: data?.status === 'healthy' && data?.database === 'connected',
  }
}