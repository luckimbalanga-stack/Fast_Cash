import { request } from './http'

/** Accès aux données d'administration. Aucune règle d'écran ici. */
export function createAdminModel() {
  return {
    settings: () => request('/api/settings'),
    enter: (email, password) => request('/api/auth/admin/enter', { method: 'POST', body: { email, password } }),
    dashboard: (token) => request('/api/admin/dashboard', { token }),
    charts: (token, { from, to, network } = {}) => {
      const query = new URLSearchParams()
      if (from) query.set('date_from', from)
      if (to) query.set('date_to', to)
      if (network) query.set('network', network)
      const suffix = query.toString() ? `?${query}` : ''
      return request(`/api/admin/charts${suffix}`, { token })
    },
    users: (token) => request('/api/admin/users', { token }),
    pdrs: (token) => request('/api/pdr', { token }),
    team: (token) => request('/api/admin/admins', { token }),
    operations: (token) => request('/api/operations', { token }),
    reports: (token, from, to, network) => {
      const query = new URLSearchParams({ date_from: from, date_to: to })
      if (network) query.set('network', network)
      return request(`/api/admin/reports?${query}`, { token })
    },
    setUserStatus: (token, id, status) => request(`/api/users/${id}`, { method: 'PATCH', token, body: { status } }),
    importUsers: (token, users) => request('/api/admin/users/import', { method: 'POST', token, body: { users } }),
    createPdr: (token, body) => request('/api/pdr', { method: 'POST', token, body }),
    updatePdr: (token, id, body) => request(`/api/pdr/${id}`, { method: 'PATCH', token, body }),
    setAvailability: (token, id, body) => request(`/api/pdr/${id}/availability`, { method: 'POST', token, body }),
    deactivatePdr: (token, id) => request(`/api/pdr/${id}/deactivate`, { method: 'POST', token, body: {} }),
    resetPdrPassword: (token, id, body = {}) => request(`/api/pdr/${id}/reset-password`, { method: 'POST', token, body }),
    importPdrs: (token, pdrs) => request('/api/admin/pdrs/import', { method: 'POST', token, body: { pdrs } }),
    saveSettings: (token, body) => request('/api/settings', { method: 'PUT', token, body }),
    createMember: (token, body) => request('/api/admin/admins', { method: 'POST', token, body }),
    updateMember: (token, id, body) => request(`/api/admin/admins/${id}`, { method: 'PATCH', token, body }),
    carouselSlides: (token, audience) => {
      const query = audience ? `?audience=${encodeURIComponent(audience)}` : ''
      return request(`/api/admin/communication/carousel${query}`, { token })
    },
    createCarouselSlide: (token, body) => request('/api/admin/communication/carousel', { method: 'POST', token, body }),
    updateCarouselSlide: (token, id, body) => request(`/api/admin/communication/carousel/${id}`, { method: 'PATCH', token, body }),
    deleteCarouselSlide: (token, id) => request(`/api/admin/communication/carousel/${id}`, { method: 'DELETE', token }),
    resetCarouselSlides: (token, audience) => {
      const query = audience ? `?audience=${encodeURIComponent(audience)}` : ''
      return request(`/api/admin/communication/carousel/reset${query}`, { method: 'POST', token, body: {} })
    },
    vipOverview: (token) => request('/api/admin/vip/overview', { token }),
    searchVipUsers: (token, q) => request(`/api/admin/vip/search?q=${encodeURIComponent(q || '')}`, { token }),
    vipClients: (token) => request('/api/admin/vip/clients', { token }),
    addVipClient: (token, userId) => request('/api/admin/vip/clients', { method: 'POST', token, body: { user_id: userId } }),
    removeVipClient: (token, userId) => request(`/api/admin/vip/clients/${userId}`, { method: 'DELETE', token }),
    vipDeliverers: (token) => request('/api/admin/vip/deliverers', { token }),
    addVipDeliverer: (token, userId) => request('/api/admin/vip/deliverers', { method: 'POST', token, body: { user_id: userId } }),
    removeVipDeliverer: (token, userId) => request(`/api/admin/vip/deliverers/${userId}`, { method: 'DELETE', token }),
    vipOperations: (token) => request('/api/admin/vip/operations', { token }),
    assignVip: (token, operationId, deliveryUserId) =>
      request(`/api/admin/vip/operations/${operationId}/assign`, {
        method: 'POST',
        token,
        body: { delivery_user_id: deliveryUserId || null },
      }),
    completeVipDeposit: (token, operationId) =>
      request(`/api/admin/vip/operations/${operationId}/complete-deposit`, { method: 'POST', token, body: {} }),
    saveVipFees: (token, feeCdf) =>
      request('/api/admin/vip/fees', { method: 'PUT', token, body: { vip_service_fee_cdf: feeCdf } }),
    saveVipMinWithdrawal: (token, minUsd) =>
      request('/api/admin/vip/min-withdrawal', { method: 'PUT', token, body: { vip_min_withdrawal_usd: minUsd } }),
    addVipWithdrawalNumber: (token, body) =>
      request('/api/admin/vip/withdrawal-numbers', { method: 'POST', token, body }),
    removeVipWithdrawalNumber: (token, id) =>
      request(`/api/admin/vip/withdrawal-numbers/${id}`, { method: 'DELETE', token }),
  }
}
