const BASE = '/api/admin/real-reviews'

async function request(path = '', options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    ...options,
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {
      'Content-Type': 'application/json',
      'X-RentWise-Admin': '1'
    }
  })

  if (!response.ok) {
    const error = new Error('Review API request failed')
    error.status = response.status
    throw error
  }

  const data = await response.json()

  if (data.input_kind !== 'wse_real_snapshot') {
    throw new Error('Unexpected review data source')
  }

  return data
}

export const reviewsApi = {
  list(status = '') {
    const params = new URLSearchParams({ limit: '50' })

    if (status) {
      params.set('status', status)
    }

    return request(`?${params}`)
  },

  detail(id) {
    return request(`/${encodeURIComponent(id)}`)
  },

  history(id) {
    return request(
      `/${encodeURIComponent(id)}/history?limit=50`
    )
  },

  update(id, payload) {
    return request(`/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    })
  }
}
