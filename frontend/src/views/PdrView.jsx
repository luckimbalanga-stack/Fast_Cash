import { useEffect, useRef, useState } from 'react'
import { useAppController, useAppState } from '../controllers/context'
import { downloadPdrImportTemplate, exportExcel, parsePdrImportFile } from '../models/excel'
import { formatMoney, formatPhone } from '../models/format'
import { Icon, Modal, SearchField, StatusChip } from './ui'

const networks = [
  ['orange', 'Orange Money'],
  ['airtel', 'Airtel Money'],
  ['mpesa', 'M-Pesa (Vodacom)'],
  ['afrimoney', 'AfriMoney (Africell)'],
]

function blank(point) {
  return {
    id: point?.id || null,
    name: point?.name || '',
    managerName: point?.manager_name || '',
    phone: String(point?.phone || '').replace('+243', ''),
    password: point?.password || '',
    passwordVisible: point ? Boolean(point.password_visible ?? point.must_change_password) : false,
    mustChangePassword: point ? Boolean(point.must_change_password) : true,
    cdfAvailable: point != null ? String(point.cdf_available ?? point.cdf_declared ?? 0) : null,
    address: point?.address || '',
    commune: point?.commune || '',
    city: point?.city || 'Kinshasa',
    hours: point?.opening_hours || '07:00 - 20:00',
    lat: point ? String(point.lat) : '-4.3038',
    lng: point ? String(point.lng) : '15.3005',
    networks: point?.networks?.length ? [...point.networks] : networks.map(([key]) => key),
    active: point ? point.status !== 'inactive' : true,
    open: point ? Boolean(point.is_open) : false,
    deposits: point ? Boolean(point.accepts_deposits) : true,
  }
}

export function PdrView() {
  const state = useAppState()
  const controller = useAppController()
  if (state.section === 'pdr-form') return <PdrForm draft={state.pdrDraft} />
  return <PdrList />
}

function PdrList() {
  const { pdrs, revealedPdrPassword, revealedPdrName, busy } = useAppState()
  const controller = useAppController()
  const [query, setQuery] = useState('')
  const [importPreview, setImportPreview] = useState(null)
  const [importResult, setImportResult] = useState(null)
  const [importError, setImportError] = useState('')
  const fileRef = useRef(null)
  const needle = query.trim().toLowerCase()
  const rows = pdrs.filter((point) => !needle || `${point.name} ${point.code} ${point.commune} ${point.manager_name}`.toLowerCase().includes(needle))

  async function onPickFile(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setImportError('')
    try {
      const parsed = await parsePdrImportFile(file)
      setImportPreview(parsed)
    } catch (error) {
      setImportError(error?.message || 'Fichier illisible.')
    }
  }

  return (
    <div className="stack">
      <div className="toolbar">
        <SearchField label="Nom, code ou commune" value={query} onChange={setQuery} />
        <button type="button" className="ghost" onClick={() => exportExcel({
          filename: 'fastcash-points-de-retrait.xls',
          sheet: 'Points de retrait',
          headers: ['Code', 'Nom', 'Responsable', 'Téléphone', 'Adresse', 'Commune', 'Ville', 'Horaires', 'Solde CDF', 'Réseaux', 'Statut', 'Service', 'Dépôts', 'MDP à changer', 'Note', 'Avis'],
          rows: rows.map((point) => [
            point.code,
            point.name,
            point.manager_name,
            formatPhone(point.phone),
            point.address,
            point.commune,
            point.city,
            point.opening_hours,
            point.cdf_available,
            (point.network_labels || []).join(', '),
            point.status === 'active' ? 'Actif' : 'Inactif',
            point.is_open ? 'En service' : 'Fermé',
            point.accepts_deposits ? 'Oui' : 'Non',
            point.must_change_password ? 'Oui' : 'Non',
            point.rating_avg || 0,
            point.rating_count || 0,
          ]),
        })}
        >Exporter Excel</button>
        <button type="button" className="ghost" onClick={() => downloadPdrImportTemplate()}>
          Modèle Excel
        </button>
        <button type="button" className="ghost" disabled={busy} onClick={() => fileRef.current?.click()}>
          Importer Excel
        </button>
        <input
          ref={fileRef}
          type="file"
          accept=".xls,.csv,.txt,application/vnd.ms-excel,text/csv"
          hidden
          onChange={onPickFile}
        />
        <button type="button" className="primary" onClick={() => controller.openPdrForm(null)}>Nouveau</button>
      </div>
      <p className="muted">
        {rows.length} point{rows.length > 1 ? 's' : ''}. Création manuelle ou Excel : mot de passe temporaire 10 chiffres généré automatiquement, solde CDF à 0 (rechargé depuis l’app PDR).
      </p>
      {importError ? <p className="error">{importError}</p> : null}
      {rows.map((point) => (
        <button key={point.id} type="button" className="card row link" onClick={() => controller.openPdrForm(point)}>
          <div>
            <strong>{point.name}</strong>
            <span className="muted">{point.code} · {point.commune}</span>
            <span className="muted">{point.manager_name} · {formatPhone(point.phone)}</span>
            <b>{formatMoney(point.cdf_available, 'CDF')}</b>
          </div>
          <div className="end">
            <StatusChip positive={point.status === 'active'}>{point.status === 'active' ? 'Actif' : 'Inactif'}</StatusChip>
            <span className={point.is_open ? 'up' : 'down'}>{point.is_open ? 'En service' : 'Fermé'}</span>
          </div>
        </button>
      ))}
      {revealedPdrPassword ? (
        <Modal
          title="Mot de passe temporaire"
          text={`${revealedPdrName || 'Ce point'} — 10 chiffres à communiquer au responsable. Il devra le changer à la première connexion.\n\n${revealedPdrPassword}`}
          confirmLabel="J’ai noté le mot de passe"
          onClose={() => controller.clearRevealedPdrPassword()}
          onConfirm={() => controller.clearRevealedPdrPassword()}
        />
      ) : null}
      {importPreview ? (
        <Modal
          title={`Importer ${importPreview.length} point${importPreview.length > 1 ? 's' : ''} ?`}
          text="Chaque ligne créera un PDR avec mot de passe temporaire (10 chiffres) et solde CDF à 0. Les mots de passe générés seront listés après l’import."
          confirmLabel={busy ? 'Import…' : 'Confirmer l’import'}
          onClose={() => setImportPreview(null)}
          onConfirm={async () => {
            const result = await controller.importPdrs(importPreview)
            setImportPreview(null)
            if (result) setImportResult(result)
          }}
        />
      ) : null}
      {importResult ? (
        <Modal
          title="Résultat de l’import"
          text={[
            `${importResult.created_count || 0} créé(s)`,
            importResult.error_count ? `${importResult.error_count} erreur(s)` : null,
            ...(importResult.created || []).slice(0, 8).map((row) => `${row.code} · ${row.name} · MDP ${row.password}`),
            (importResult.created || []).length > 8 ? '…' : null,
            ...(importResult.errors || []).slice(0, 5).map((row) => `Ligne ${row.row} : ${row.detail}`),
          ].filter(Boolean).join('\n')}
          confirmLabel="Fermer"
          onClose={() => setImportResult(null)}
          onConfirm={() => setImportResult(null)}
        />
      ) : null}
    </div>
  )
}

function PdrForm({ draft }) {
  const { busy, revealedPdrPassword, pdrs } = useAppState()
  const controller = useAppController()
  const live = draft?.id ? (pdrs.find((item) => item.id === draft.id) || draft) : draft
  const [form, setForm] = useState(() => blank(live))
  const [confirm, setConfirm] = useState(false)
  const [resetConfirm, setResetConfirm] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const set = (key, value) => setForm((current) => ({ ...current, [key]: value }))

  useEffect(() => {
    setForm(blank(live))
    setShowPassword(false)
  }, [live?.id, live?.password, live?.must_change_password, live?.cdf_available])

  useEffect(() => {
    if (revealedPdrPassword) {
      setForm((current) => ({
        ...current,
        password: revealedPdrPassword,
        passwordVisible: true,
        mustChangePassword: true,
      }))
      setShowPassword(false)
    }
  }, [revealedPdrPassword])

  function toggleNetwork(key) {
    setForm((current) => ({
      ...current,
      networks: current.networks.includes(key) ? current.networks.filter((item) => item !== key) : [...current.networks, key],
    }))
  }

  const canRevealPassword = Boolean(form.id && form.passwordVisible && form.password)

  return (
    <form className="stack card form" onSubmit={(event) => { event.preventDefault(); controller.savePdr(form) }}>
      <label>Nom du point<input value={form.name} onChange={(event) => set('name', event.target.value)} /></label>
      <label>Responsable<input value={form.managerName} onChange={(event) => set('managerName', event.target.value)} /></label>
      <label>Téléphone<input value={form.phone} inputMode="numeric" maxLength={9} onChange={(event) => set('phone', event.target.value.replace(/\D/g, '').slice(0, 9))} />
        <small>+243, 9 chiffres</small>
      </label>
      {form.id ? (
        <label>
          Mot de passe temporaire
          <div className={`password-field${canRevealPassword ? '' : ' password-locked'}`}>
            <input
              type={canRevealPassword && showPassword ? 'text' : 'password'}
              value={canRevealPassword ? form.password : '••••••••••'}
              readOnly
              autoComplete="off"
              className={canRevealPassword ? undefined : 'password-blurred'}
            />
            {canRevealPassword ? (
              <button
                type="button"
                className="password-toggle"
                aria-label={showPassword ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
                onClick={() => setShowPassword((current) => !current)}
              >
                <Icon name={showPassword ? 'eyeOff' : 'eye'} />
              </button>
            ) : (
              <span className="password-toggle muted" title="Mot de passe déjà changé par le PDR" aria-hidden>
                <Icon name="eyeOff" />
              </span>
            )}
          </div>
          <small>
            {canRevealPassword
              ? 'Masqué par défaut — œil pour lire. Le PDR doit le changer à la première connexion.'
              : 'Le PDR a déjà défini son mot de passe. Réinitialisez pour en générer un nouveau (10 chiffres).'}
          </small>
        </label>
      ) : (
        <p className="muted">
          Un mot de passe temporaire de <strong>10 chiffres</strong> sera généré automatiquement à la création (visible ensuite dans la fiche du point).
        </p>
      )}
      <label>Adresse<input value={form.address} onChange={(event) => set('address', event.target.value)} /></label>
      <div className="split">
        <label>Commune<input value={form.commune} onChange={(event) => set('commune', event.target.value)} /></label>
        <label>Ville<input value={form.city} onChange={(event) => set('city', event.target.value)} /></label>
      </div>
      <label>Horaires<input value={form.hours} onChange={(event) => set('hours', event.target.value)} /></label>
      <div className="split">
        <label>Latitude<input value={form.lat} onChange={(event) => set('lat', event.target.value)} /></label>
        <label>Longitude<input value={form.lng} onChange={(event) => set('lng', event.target.value)} /></label>
      </div>
      {form.id ? (
        <label>
          Solde disponible (CDF)
          <input value={formatMoney(Number(form.cdfAvailable) || 0, 'CDF')} readOnly />
          <small>Consultation seule — le solde se recharge depuis l’application mobile du PDR.</small>
        </label>
      ) : (
        <p className="muted">Le solde CDF démarre à 0. Le PDR l’alimente depuis l’app (Mobile Money → agrégateur → compte bancaire).</p>
      )}
      <fieldset>
        <legend>Réseaux acceptés</legend>
        <div className="chips">
          {networks.map(([key, label]) => (
            <label key={key} className={form.networks.includes(key) ? 'choice on' : 'choice'}>
              <input type="checkbox" checked={form.networks.includes(key)} onChange={() => toggleNetwork(key)} />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="check"><input type="checkbox" checked={form.active} onChange={(event) => set('active', event.target.checked)} /> Point actif</label>
      {form.id ? (
        <label className="check"><input type="checkbox" checked={form.open} onChange={(event) => set('open', event.target.checked)} /> En service maintenant</label>
      ) : null}
      <label className="check"><input type="checkbox" checked={form.deposits} onChange={(event) => set('deposits', event.target.checked)} /> Accepte les dépôts</label>
      <div className="modal-actions">
        <button type="button" className="ghost" onClick={() => controller.open('pdr')}>Retour</button>
        <button type="submit" className="primary" disabled={busy}>{busy ? 'Enregistrement…' : form.id ? 'Enregistrer' : 'Créer le point'}</button>
      </div>
      {form.id ? (
        <button type="button" className="ghost" disabled={busy} onClick={() => setResetConfirm(true)}>
          Réinitialiser le mot de passe
        </button>
      ) : null}
      {form.id && draft?.status === 'active' ? (
        <button type="button" className="ghost danger-text" disabled={busy} onClick={() => setConfirm(true)}>Désactiver ce point</button>
      ) : null}
      {confirm ? (
        <Modal
          title="Désactiver ce point ?"
          text={`${draft.name} n’apparaîtra plus dans la recherche et sera fermé.`}
          confirmLabel="Désactiver"
          onClose={() => setConfirm(false)}
          onConfirm={() => { setConfirm(false); controller.deactivatePdr(form.id) }}
        />
      ) : null}
      {resetConfirm ? (
        <Modal
          title="Réinitialiser le mot de passe ?"
          text="Un nouveau mot de passe temporaire (10 chiffres) sera généré. Le PDR devra le changer à sa prochaine connexion."
          confirmLabel="Réinitialiser"
          onClose={() => setResetConfirm(false)}
          onConfirm={() => {
            setResetConfirm(false)
            controller.resetPdrPassword(form.id)
          }}
        />
      ) : null}
      {revealedPdrPassword ? (
        <Modal
          title="Nouveau mot de passe temporaire"
          text={`Communiquez ces 10 chiffres au responsable du point :\n\n${revealedPdrPassword}`}
          confirmLabel="J’ai noté le mot de passe"
          onClose={() => controller.clearRevealedPdrPassword()}
          onConfirm={() => controller.clearRevealedPdrPassword()}
        />
      ) : null}
    </form>
  )
}
