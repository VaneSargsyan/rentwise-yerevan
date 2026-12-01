const BASE = '/api/admin/real-inventory'

async function request(path = '') {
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
    const error = new Error('Inventory API request failed')
    error.status = response.status
    throw error
  }

  const data = await response.json()

  if (
    data.schema_version !== '1.0.0' ||
    data.input_kind !== 'wse_real_snapshot' ||
    data.mutable_via_api !== false
  ) {
    throw new Error('Unexpected inventory data source')
  }

  return data
}

export const inventoryApi = {
  list(status = '', offset = 0) {
    const params = new URLSearchParams({
      limit: '50',
      offset: String(offset)
    })

    if (status) {
      params.set('status', status)
    }

    return request(`?${params}`)
  },

  detail(id) {
    return request(`/${encodeURIComponent(id)}`)
  },

  history(id, offset = 0) {
    const params = new URLSearchParams({
      limit: '50',
      offset: String(offset)
    })

    return request(
      `/${encodeURIComponent(id)}/history?${params}`
    )
  }
}
