const BASE = '/api/admin/audit'

async function request(path) {
  const response = await fetch(`${BASE}${path}`, {
    method: 'GET',
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {
      'Accept': 'application/json',
      'X-RentWise-Admin': '1'
    }
  })

  if (!response.ok) {
    const error = new Error('Audit API request failed')
    error.status = response.status
    throw error
  }

  const data = await response.json()

  if (data.read_only !== true) {
    throw new Error('Unexpected audit data contract')
  }

  return data
}

export const auditApi = {
  summary() {
    return request('/summary')
  },

  list(action = '', offset = 0) {
    const params = new URLSearchParams({
      limit: '50',
      offset: String(offset)
    })

    if (action) {
      params.set('action', action)
    }

    return request(`/logs?${params}`)
  }
}
