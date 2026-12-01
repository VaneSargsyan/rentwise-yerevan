const BASE = '/api/admin/settings'

async function request(path = '', options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    ...options,
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {
      'Accept': 'application/json',
      'Content-Type': 'application/json',
      'X-RentWise-Admin': '1'
    }
  })

  if (!response.ok) {
    const error = new Error('Settings API request failed')
    error.status = response.status
    throw error
  }

  return response.json()
}

export const settingsApi = {
  async get() {
    const data = await request()

    if (
      data.read_only !== true ||
      data.data?.input_kind !== 'synthetic_only' ||
      data.data?.operational_authorization !== false
    ) {
      throw new Error('Unexpected settings data contract')
    }

    return data
  },

  async changePassword(currentPassword, newPassword) {
    const data = await request('/password', {
      method: 'POST',
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword
      })
    })

    if (
      data.success !== true ||
      data.reauthentication_required !== true
    ) {
      throw new Error('Unexpected password response')
    }

    return data
  }
}
