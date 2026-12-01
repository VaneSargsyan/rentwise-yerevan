const BASE = '/api/admin/real-automation'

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
    const error = new Error('Automation API request failed')
    error.status = response.status
    throw error
  }

  const data = await response.json()

  if (
    data.schema_version !== '1.0.0' ||
    data.input_kind !== 'wse_real_workflow' ||
    data.mutable_via_api !== false ||
    data.source !== 'WSE.AM'
  ) {
    throw new Error('Unexpected automation data source')
  }

  return data
}

export const automationApi = {
  summary() {
    return request('/summary')
  },

  list(status = '', offset = 0) {
    const params = new URLSearchParams({
      limit: '50',
      offset: String(offset)
    })

    if (status) {
      params.set('status', status)
    }

    return request(`/attempts?${params}`)
  },

  detail(id) {
    return request(
      `/attempts/${encodeURIComponent(id)}`
    )
  }
}
