const API_BASE = '/api/admin'

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {
      'Content-Type': 'application/json',
      'X-RentWise-Admin': '1',
      ...options.headers
    }
  })

  if (!response.ok) {
    const error = new Error('Admin API request failed')
    error.status = response.status
    throw error
  }

  return response.json()
}

export const adminApi = {
  login(username, password) {
    return request('/login', {
      method: 'POST',
      body: JSON.stringify({ username, password })
    })
  },

  me() {
    return request('/me')
  },

  logout() {
    return request('/logout', {
      method: 'POST'
    })
  },

  health() {
    return request('/health')
  }
}
