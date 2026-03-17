import axios from 'axios'

const api = axios.create({ baseURL: 'http://localhost:5000/api' })

// Attach token to every request
api.interceptors.request.use(config => {
  const token = localStorage.getItem('cm_token')
  if (token) config.headers['Authorization'] = `Bearer ${token}`
  return config
})

// Auto logout on 401 (token expired or server restarted)
api.interceptors.response.use(
  res => res,
  err => {
    if (err.response?.status === 401) {
      localStorage.removeItem('cm_token')
      localStorage.removeItem('cm_user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// Auth
export const loginUser    = (d)      => api.post('/auth/login', d)
export const registerUser = (d)      => api.post('/auth/register', d)
export const getMe        = ()       => api.get('/auth/me')

// Jobs
export const getJobs          = ()      => api.get('/jobs/')
export const createJob        = (d)     => api.post('/jobs/', d)
export const updateJob        = (id, d) => api.put(`/jobs/${id}`, d)
export const deleteJob        = (id)    => api.delete(`/jobs/${id}`)
export const toggleJob        = (id)    => api.post(`/jobs/${id}/toggle`)
export const runJobNow        = (id)    => api.post(`/jobs/${id}/run`)

// Executions
export const getExecutions    = ()      => api.get('/executions/')
export const getJobExecutions = (id)    => api.get(`/executions/job/${id}`)

// AI
export const generateCron = (text) => api.post('/ai/cron', { text })

// Status
export const getAllStatus = ()      => api.get('/status/jobs')
export const getBadgeUrl  = (id)    => `http://localhost:5000/api/status/badge/${id}`

// Backup
export const exportBackup = ()      => api.get('/backup/export')
export const importBackup = (d)     => api.post('/backup/import', d)

// Webhooks
export const generateWebhook = (id) => api.post(`/webhooks/generate/${id}`)
export const revokeWebhook   = (id) => api.delete(`/webhooks/revoke/${id}`)