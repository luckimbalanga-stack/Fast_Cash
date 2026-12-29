const STORAGE_KEY = 'fastcash-admin'

const emptyData = {
  dashboard: null,
  charts: null,
  users: [],
  pdrs: [],
  operations: [],
  team: [],
  reports: null,
  settings: null,
  carouselSlides: [],
  vipClients: [],
  vipDeliverers: [],
  vipOperations: [],
  vipFees: null,
  vipWithdrawalNumbers: [],
}

function readSession() {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

function amount(raw, label) {
  const text = String(raw ?? '').trim().replace(/\s/g, '').replace(',', '.')
  if (!text) return 0
  const value = Number(text)
  if (!Number.isFinite(value) || value < 0) throw new Error(`${label} est invalide.`)
  return value
}

/** Contrôleur d'application : orchestre la session et les actions d'administration. */
export class AppController {
  constructor(model) {
    this.model = model
    this.listeners = new Set()
    const saved = readSession()
    this.token = saved?.token || null
    this.reportFrom = null
    this.reportTo = null
    this.state = {
      ready: !this.token,
      busy: false,
      error: '',
      notice: '',
      banner: '',
      session: saved?.admin || null,
      section: 'dashboard',
      pdrDraft: null,
      ...emptyData,
    }
  }

  getState = () => this.state

  subscribe = (listener) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  setState(patch) {
    this.state = { ...this.state, ...patch }
    this.listeners.forEach((listener) => listener())
  }

  async run(action) {
    this.setState({ busy: true, error: '', notice: '' })
    try {
      await action()
      this.setState({ busy: false })
    } catch (error) {
      this.setState({ busy: false, error: error.message || 'Action impossible.' })
    }
  }

  async bootstrap() {
    try {
      const settings = await this.model.settings()
      this.setState({ banner: settings.banner || '', settings })
    } catch {
      /* La connexion reste possible même si le bandeau n'est pas chargé. */
    }
    if (!this.token) {
      this.setState({ ready: true })
      return
    }
    try {
      await this.refresh()
    } catch (error) {
      this.logout(error.message || 'Session expirée. Connectez-vous à nouveau.')
    }
  }

  async enter(email, password) {
    const cleaned = email.trim().toLowerCase()
    if (!cleaned.includes('@') || password.length < 8) {
      this.setState({ error: 'Indiquez l’e-mail et un mot de passe d’au moins 8 caractères.' })
      return
    }
    this.setState({ busy: true, error: '' })
    try {
      const result = await this.model.enter(cleaned, password)
      this.token = result.token
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ token: result.token, admin: result.admin }))
      this.setState({ session: result.admin, section: 'dashboard' })
      await this.refresh()
    } catch (error) {
      this.token = null
      sessionStorage.removeItem(STORAGE_KEY)
      this.setState({ session: null, busy: false, error: error.message })
    }
  }

  logout(message = '') {
    this.token = null
    this.reportFrom = null
    this.reportTo = null
    sessionStorage.removeItem(STORAGE_KEY)
    this.setState({
      ...emptyData,
      session: null,
      pdrDraft: null,
      section: 'dashboard',
      busy: false,
      ready: true,
      notice: '',
      error: message,
    })
  }

  open(section) {
    if (section !== 'reports') {
      this.reportFrom = null
      this.reportTo = null
    }
    this.setState({ section, pdrDraft: null, error: '', notice: '' })
    const key = section === 'pdr-form' ? 'pdr' : section
    return this.run(() => this.loadSection(key))
  }

  openPdrForm(pdr = null) {
    this.setState({ section: 'pdr-form', pdrDraft: pdr, error: '', notice: '' })
  }

  async loadDashboard(filters = {}) {
    const from = filters.from || this.pdrChartFrom || null
    const to = filters.to || this.pdrChartTo || null
    const network = filters.network ?? this.pdrChartNetwork ?? null
    this.pdrChartFrom = from
    this.pdrChartTo = to
    this.pdrChartNetwork = network
    const [dashboard, charts] = await Promise.all([
      this.model.dashboard(this.token),
      this.model.charts(this.token, { from, to, network }),
    ])
    this.setState({ dashboard, charts })
  }

  async loadPdrCharts(from, to, network) {
    this.pdrChartFrom = from
    this.pdrChartTo = to
    this.pdrChartNetwork = network || null
    await this.run(async () => {
      const charts = await this.model.charts(this.token, { from, to, network: this.pdrChartNetwork })
      this.setState({ charts })
    })
  }

  async loadUsers() {
    this.setState({ users: await this.model.users(this.token) })
  }

  async loadPdrs() {
    this.setState({ pdrs: await this.model.pdrs(this.token) })
  }

  async loadOperations() {
    this.setState({ operations: await this.model.operations(this.token) })
  }

  async loadTeam() {
    this.setState({ team: await this.model.team(this.token) })
  }

  async loadSettings() {
    const settings = await this.model.settings()
    this.setState({ settings, banner: settings.banner || '' })
  }

  async loadSection(section) {
    switch (section) {
      case 'dashboard':
        await this.loadDashboard()
        break
      case 'users':
        await this.loadUsers()
        break
      case 'pdr':
      case 'pdr-form':
        await this.loadPdrs()
        break
      case 'operations':
        await this.loadOperations()
        break
      case 'team':
        await this.loadTeam()
        break
      case 'settings':
        await this.loadSettings()
        break
      case 'communication':
        await this.loadCarouselSlides()
        break
      case 'vip':
        await this.loadVip()
        break
      case 'reports':
        break
      default:
        await this.loadDashboard()
    }
  }

  async loadVip() {
    if (this.vipLoad) return this.vipLoad
    this.vipLoad = this.model.vipOverview(this.token)
      .then((data) => {
        this.setState({
          vipClients: Array.isArray(data?.clients) ? data.clients : [],
          vipDeliverers: Array.isArray(data?.deliverers) ? data.deliverers : [],
          vipOperations: Array.isArray(data?.operations) ? data.operations : [],
          vipFees: data?.fees || null,
          vipWithdrawalNumbers: Array.isArray(data?.withdrawal_numbers) ? data.withdrawal_numbers : [],
        })
      })
      .finally(() => {
        this.vipLoad = null
      })
    return this.vipLoad
  }

  async searchVipUsers(query) {
    try {
      const rows = await this.model.searchVipUsers(this.token, query)
      return Array.isArray(rows) ? rows : []
    } catch {
      return []
    }
  }

  addVipClient(userId) {
    return this.run(async () => {
      await this.model.addVipClient(this.token, userId)
      await this.loadVip()
      this.setState({ notice: 'Client ajouté comme VIP.' })
    })
  }

  removeVipClient(userId) {
    return this.run(async () => {
      await this.model.removeVipClient(this.token, userId)
      await this.loadVip()
      this.setState({ notice: 'Client retiré de la liste VIP.' })
    })
  }

  addVipDeliverer(userId) {
    return this.run(async () => {
      await this.model.addVipDeliverer(this.token, userId)
      await this.loadVip()
      this.setState({ notice: 'Livreur ajouté.' })
    })
  }

  removeVipDeliverer(userId) {
    return this.run(async () => {
      await this.model.removeVipDeliverer(this.token, userId)
      await this.loadVip()
      this.setState({ notice: 'Livreur retiré.' })
    })
  }

  assignVip(operationId, deliveryUserId) {
    return this.run(async () => {
      await this.model.assignVip(this.token, operationId, deliveryUserId)
      await this.loadVip()
      this.setState({ notice: 'Assignation enregistrée.' })
    })
  }

  completeVipDeposit(operationId) {
    return this.run(async () => {
      await this.model.completeVipDeposit(this.token, operationId)
      await this.loadVip()
      this.setState({ notice: 'Dépôt VIP marqué comme effectué.' })
    })
  }

  saveVipMinWithdrawal(input) {
    const minUsd = Number(String(input.minUsd).replace(/\s/g, '').replace(',', '.'))
    if (!Number.isFinite(minUsd) || minUsd < 1) {
      this.setState({ error: 'Indiquez un montant minimum VIP valide.' })
      return Promise.resolve()
    }
    return this.run(async () => {
      await this.model.saveVipMinWithdrawal(this.token, minUsd)
      await this.loadVip()
      this.setState({ notice: 'Montant minimum de retrait VIP enregistré.' })
    })
  }

  saveServiceFlags(flags) {
    return this.run(async () => {
      const settings = await this.model.saveSettings(this.token, flags)
      this.setState({ settings, banner: settings.banner || '', notice: 'Disponibilité des services enregistrée.' })
    })
  }

  saveVipFees(input) {
    const feeCdf = Number(String(input.feeCdf).replace(/\s/g, '').replace(',', '.'))
    if (!Number.isFinite(feeCdf) || feeCdf < 0) {
      this.setState({ error: 'Indiquez des frais de services VIP valides.' })
      return Promise.resolve()
    }
    return this.run(async () => {
      await this.model.saveVipFees(this.token, feeCdf)
      await this.loadVip()
      this.setState({ notice: 'Frais de services VIP enregistrés.' })
    })
  }

  addVipWithdrawalNumber(input) {
    return this.run(async () => {
      await this.model.addVipWithdrawalNumber(this.token, {
        network: input.network,
        phone: input.phone,
        account_name: input.accountName,
      })
      await this.loadVip()
      this.setState({ notice: 'Numéro de retrait VIP ajouté.' })
    })
  }

  removeVipWithdrawalNumber(id) {
    return this.run(async () => {
      await this.model.removeVipWithdrawalNumber(this.token, id)
      await this.loadVip()
      this.setState({ notice: 'Numéro de retrait VIP retiré.' })
    })
  }

  async loadCarouselSlides() {
    const carouselSlides = await this.model.carouselSlides(this.token)
    this.setState({ carouselSlides: Array.isArray(carouselSlides) ? carouselSlides : [] })
  }

  saveCarouselSlide(input) {
    const body = {
      audience: input.audience === 'pdr' ? 'pdr' : 'user',
      title: String(input.title || '').trim(),
      body: String(input.body || '').trim(),
      image_data: String(input.image_data || '').trim(),
      sort_order: Number(input.sort_order) || 0,
      is_active: input.is_active !== false,
    }
    if (!body.title && !body.body) {
      return Promise.reject(new Error('Ajoutez au moins un titre ou un texte (l’image par défaut sera utilisée si besoin).'))
    }
    return this.run(async () => {
      if (input.id) {
        await this.model.updateCarouselSlide(this.token, input.id, body)
      } else {
        await this.model.createCarouselSlide(this.token, body)
      }
      await this.loadCarouselSlides()
      this.setState({ notice: input.id ? 'Slide mis à jour.' : 'Slide créé.' })
    })
  }

  deleteCarouselSlide(id) {
    return this.run(async () => {
      await this.model.deleteCarouselSlide(this.token, id)
      await this.loadCarouselSlides()
      this.setState({ notice: 'Slide supprimé.' })
    })
  }

  resetCarouselSlides(audience) {
    return this.run(async () => {
      await this.model.resetCarouselSlides(this.token, audience || undefined)
      await this.loadCarouselSlides()
      this.setState({
        notice: audience
          ? `Carrousel ${audience === 'pdr' ? 'PDR' : 'client'} réinitialisé.`
          : 'Carrousels client et PDR réinitialisés.',
      })
    })
  }

  async refresh() {
    const token = this.token
    const section = this.state.section === 'pdr-form' ? 'pdr' : this.state.section
    const settings = await this.model.settings()
    this.setState({ settings, banner: settings.banner || '' })
    await this.loadSection(section)
    if (section !== 'vip') {
      try {
        await this.loadVip()
      } catch {
        /* Les compteurs VIP restent facultatifs hors de la page VIP. */
      }
    }
    if (section === 'reports' && this.reportFrom) {
      const reports = await this.model.reports(token, this.reportFrom, this.reportTo, this.reportNetwork)
      this.setState({ reports })
    }
    this.setState({ ready: true, busy: false })
  }

  reload() {
    return this.run(() => this.refresh())
  }

  async loadReports(from, to, network = null) {
    this.reportFrom = from
    this.reportTo = to
    this.reportNetwork = network || null
    await this.run(async () => {
      const reports = await this.model.reports(this.token, from, to, this.reportNetwork)
      this.setState({ reports })
    })
  }

  setUserStatus(id, status) {
    return this.run(async () => {
      await this.model.setUserStatus(this.token, id, status)
      await this.loadUsers()
      this.setState({ notice: status === 'active' ? 'Compte réactivé.' : 'Compte suspendu.' })
    })
  }

  importUsers(rows) {
    if (!Array.isArray(rows) || !rows.length) {
      this.setState({ error: 'Aucune ligne à importer.' })
      return Promise.resolve(null)
    }
    return this.run(async () => {
      const result = await this.model.importUsers(this.token, rows.map((row) => ({
        name: String(row.name || '').trim(),
        phone: String(row.phone || '').trim(),
        network: String(row.network || '').trim() || null,
        status: String(row.status || 'actif').trim() || 'actif',
      })))
      await this.loadUsers()
      const created = result?.created_count || 0
      const failed = result?.error_count || 0
      this.setState({
        notice: failed
          ? `${created} utilisateur${created > 1 ? 's' : ''} importé${created > 1 ? 's' : ''}, ${failed} ligne${failed > 1 ? 's' : ''} en erreur.`
          : `${created} utilisateur${created > 1 ? 's' : ''} importé${created > 1 ? 's' : ''}.`,
        userImportResult: result,
      })
      return result
    })
  }

  savePdr(input) {
    return this.run(async () => {
      const name = input.name.trim()
      const manager = input.managerName.trim()
      const address = input.address.trim()
      const commune = input.commune.trim()
      const phone = input.phone.trim()
      const latitude = Number(String(input.lat).trim().replace(',', '.'))
      const longitude = Number(String(input.lng).trim().replace(',', '.'))
      if (name.length < 2 || manager.length < 2 || address.length < 3 || commune.length < 2) {
        throw new Error('Complétez le nom, le responsable, l’adresse et la commune.')
      }
      if (phone.length !== 9 || !Number.isFinite(latitude) || !Number.isFinite(longitude)) {
        throw new Error('Vérifiez le numéro et les coordonnées.')
      }
      if (!input.networks.length) throw new Error('Sélectionnez au moins un réseau Mobile Money.')
      const body = {
        name,
        manager_name: manager,
        phone,
        address,
        commune,
        city: input.city.trim() || 'Kinshasa',
        lat: latitude,
        lng: longitude,
        networks: input.networks,
        status: input.active ? 'active' : 'inactive',
        is_open: Boolean(input.id) && input.open,
        accepts_deposits: input.deposits,
        opening_hours: input.hours.trim() || '07:00 - 20:00',
      }
      let createdPassword = null
      let createdName = name
      if (!input.id) {
        const created = await this.model.createPdr(this.token, body)
        createdPassword = created?.password || null
        createdName = created?.name || name
      } else {
        await this.model.updatePdr(this.token, input.id, body)
        await this.model.setAvailability(this.token, input.id, {
          accepts_deposits: body.accepts_deposits,
          networks: body.networks,
          is_open: body.is_open,
        })
      }
      await this.loadPdrs()
      this.setState({
        section: 'pdr',
        pdrDraft: null,
        notice: input.id ? 'Point mis à jour.' : 'Point créé — mot de passe temporaire généré.',
        revealedPdrPassword: createdPassword,
        revealedPdrName: createdPassword ? createdName : null,
      })
    })
  }

  importPdrs(rows) {
    return this.run(async () => {
      const result = await this.model.importPdrs(this.token, rows)
      await this.loadPdrs()
      const created = result?.created_count || 0
      const errors = result?.error_count || 0
      this.setState({
        notice: errors
          ? `${created} point${created > 1 ? 's' : ''} créé${created > 1 ? 's' : ''} · ${errors} erreur${errors > 1 ? 's' : ''}.`
          : `${created} point${created > 1 ? 's' : ''} importé${created > 1 ? 's' : ''}.`,
      })
      return result
    })
  }

  async resetPdrPassword(id) {
    return this.run(async () => {
      const result = await this.model.resetPdrPassword(this.token, id, {})
      await this.loadPdrs()
      const nextPassword = result.password || null
      const draft = this.state.pdrDraft
      this.setState({
        notice: result.message || 'Mot de passe réinitialisé.',
        revealedPdrPassword: nextPassword,
        revealedPdrName: result.name || draft?.name || null,
        pdrDraft: draft && nextPassword ? { ...draft, password: nextPassword } : draft,
      })
      return result
    })
  }

  clearRevealedPdrPassword() {
    this.setState({ revealedPdrPassword: null, revealedPdrName: null })
  }

  deactivatePdr(id) {
    return this.run(async () => {
      await this.model.deactivatePdr(this.token, id)
      await this.loadPdrs()
      this.setState({ section: 'pdr', pdrDraft: null, notice: 'Point désactivé.' })
    })
  }

  saveSettings(input) {
    const minBalance = Number(String(input.minBalance).replace(/\s/g, '').replace(',', '.'))
    const minutes = Number(input.minutes)
    const rate = Number(String(input.rate).replace(/\s/g, '').replace(',', '.'))
    const searchRadius = Number(String(input.searchRadius).replace(/\s/g, '').replace(',', '.'))
    const pdrOfferSeconds = Number(String(input.pdrOfferSeconds).replace(/\s/g, '').replace(',', '.'))
    const appVersion = String(input.appVersion || '').trim()
    const appMinVersion = String(input.appMinVersion || '').trim()
    const appDownloadUrl = String(input.appDownloadUrl || '').trim()
    const appUpdateMessage = String(input.appUpdateMessage || '').trim()
    if (!Number.isFinite(minBalance) || !Number.isFinite(minutes) || !Number.isFinite(rate) || !Number.isFinite(searchRadius) || !Number.isFinite(pdrOfferSeconds)) {
      this.setState({ error: 'Vérifiez les valeurs numériques.' })
      return Promise.resolve()
    }
    if (!appVersion || !appMinVersion) {
      this.setState({ error: 'Indiquez la version publiée et la version minimale.' })
      return Promise.resolve()
    }
    return this.run(async () => {
      const settings = await this.model.saveSettings(this.token, {
        pdr_min_balance_cdf: minBalance,
        token_minutes: minutes,
        usd_cdf_rate: rate,
        search_radius_m: Math.round(searchRadius),
        pdr_offer_seconds: Math.round(pdrOfferSeconds),
        app_version: appVersion,
        app_min_version: appMinVersion,
        app_download_url: appDownloadUrl,
        app_update_message: appUpdateMessage,
      })
      this.setState({ settings, banner: settings.banner || '', notice: 'Paramètres enregistrés.' })
    })
  }

  saveClientFees(input) {
    const feeCdf = Number(String(input.feeCdf).replace(/\s/g, '').replace(',', '.'))
    if (!Number.isFinite(feeCdf) || feeCdf < 0) {
      this.setState({ error: 'Indiquez des frais de services valides.' })
      return Promise.resolve()
    }
    return this.run(async () => {
      const settings = await this.model.saveSettings(this.token, {
        client_service_fee_cdf: feeCdf,
      })
      this.setState({ settings, banner: settings.banner || '', notice: 'Frais de services clients enregistrés.' })
    })
  }

  saveCommissionRanges(rows) {
    const ranges = []
    for (let index = 0; index < rows.length; index += 1) {
      const row = rows[index]
      const minUsd = Number(String(row.min_usd ?? '').replace(/\s/g, '').replace(',', '.'))
      const maxUsd = Number(String(row.max_usd ?? '').replace(/\s/g, '').replace(',', '.'))
      const cutUsd = Number(String(row.cut_usd ?? '').replace(/\s/g, '').replace(',', '.'))
      const transactionType = row.transaction_type === 'deposit' ? 'deposit' : 'withdrawal'
      if (![minUsd, maxUsd, cutUsd].every(Number.isFinite) || minUsd <= 0 || maxUsd <= 0 || cutUsd <= 0) {
        this.setState({ error: `Plage ${index + 1} : indiquez X, Y et Z > 0.` })
        return Promise.resolve()
      }
      if (maxUsd <= minUsd) {
        this.setState({ error: `Plage ${index + 1} : Y doit être supérieur à X.` })
        return Promise.resolve()
      }
      ranges.push({ min_usd: minUsd, max_usd: maxUsd, cut_usd: cutUsd, transaction_type: transactionType })
    }
    if (!ranges.length) {
      this.setState({ error: 'Ajoutez au moins une plage de commission.' })
      return Promise.resolve()
    }
    for (const tx of ['withdrawal', 'deposit']) {
      const ordered = ranges
        .filter((row) => row.transaction_type === tx)
        .sort((a, b) => a.min_usd - b.min_usd || a.max_usd - b.max_usd)
      for (let i = 1; i < ordered.length; i += 1) {
        if (ordered[i].min_usd <= ordered[i - 1].max_usd) {
          const label = tx === 'deposit' ? 'dépôt' : 'retrait'
          this.setState({
            error: `Chevauchement (${label}) entre ${ordered[i - 1].min_usd}–${ordered[i - 1].max_usd} et ${ordered[i].min_usd}–${ordered[i].max_usd} USD.`,
          })
          return Promise.resolve()
        }
      }
    }
    return this.run(async () => {
      const settings = await this.model.saveSettings(this.token, { commission_ranges: ranges })
      this.setState({ settings, banner: settings.banner || '', notice: 'Plages de commission enregistrées.' })
    })
  }

  createMember(input) {
    const name = input.name.trim()
    const email = input.email.trim().toLowerCase()
    const password = input.password || ''
    if (name.length < 2 || !email.includes('@') || password.length < 8) {
      this.setState({ error: 'Indiquez un nom, un e-mail et un mot de passe d’au moins 8 caractères.' })
      return Promise.resolve()
    }
    return this.run(async () => {
      await this.model.createMember(this.token, { name, email, role: input.role, password })
      await this.loadTeam()
      this.setState({ notice: 'Administrateur ajouté.' })
    })
  }

  updateMember(id, body) {
    if (id === this.state.session?.id && body.status === 'suspended') {
      this.setState({ error: 'Vous ne pouvez pas suspendre votre propre accès.' })
      return Promise.resolve()
    }
    return this.run(async () => {
      await this.model.updateMember(this.token, id, body)
      await this.loadTeam()
      this.setState({ notice: 'Équipe mise à jour.' })
    })
  }
}
