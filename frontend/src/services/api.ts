import axios from 'axios';

const API_BASE = '/api/v1';

const api = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add auth token to requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('session_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auth APIs
export const authApi = {
  requestOtp: (data: { phone?: string; email?: string }) =>
    api.post('/auth/request-otp', data),

  verifyOtp: (data: { phone?: string; email?: string; otp: string }) =>
    api.post('/auth/verify-otp', data),
};

// Chat APIs
export const chatApi = {
  sendMessage: (message: string) =>
    api.post('/chat/message', { message }),

  getHistory: () =>
    api.get('/chat/history'),

  endSession: () =>
    api.post('/chat/end-session'),
};

// Status APIs
export const statusApi = {
  getApplication: () =>
    api.get('/status/application'),

  getInterviews: () =>
    api.get('/status/interviews'),

  getOffers: () =>
    api.get('/status/offers'),

  getSummary: () =>
    api.get('/status/summary'),
};

// Documents APIs
export const documentsApi = {
  upload: (docType: string, file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post(`/documents/upload?doc_type=${docType}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },

  list: () =>
    api.get('/documents/list'),

  getRequirements: () =>
    api.get('/documents/requirements'),

  delete: (documentId: number) =>
    api.delete(`/documents/${documentId}`),
};

// Jobs APIs
export const jobsApi = {
  search: (query: string, limit = 5) =>
    api.post('/jobs/search', { query, limit }),

  getOpen: (limit = 20, offset = 0) =>
    api.get(`/jobs/open?limit=${limit}&offset=${offset}`),

  getDetails: (jobId: string) =>
    api.get(`/jobs/${jobId}`),
};

// Survey APIs
export const surveyApi = {
  getTypes: () =>
    api.get('/survey/types'),

  getQuestions: (surveyType: string) =>
    api.get(`/survey/${surveyType}`),

  submit: (surveyType: string, responses: Array<{ question_id: string; answer: string }>) =>
    api.post(`/survey/${surveyType}/submit`, { survey_type: surveyType, responses }),

  getStatus: (surveyType: string) =>
    api.get(`/survey/${surveyType}/status`),
};

export default api;
