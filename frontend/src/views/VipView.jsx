import { useEffect, useMemo, useState } from 'react'
import { useAppController, useAppState } from '../controllers/context'
import { formatDate, formatMoney, formatPhone } from '../models/format'
import { OPERATOR_OPTIONS } from '../models/operators'
import { Modal, SearchField, StatusChip } from './ui'

const TABS = [
  ['create', 'Créer un client VIP'],
  ['list', 'Liste VIP'],
  ['fees', 'Frais de services'],
  ['minimum', 'Montant minimum'],
  ['numbers', 'Numéros retraits'],
  ['withdrawal', 'Gestion retrait'],
  ['deposit', 'Gestion dépôt'],
  ['history', 'Historique'],
  ['deliverers', 'Livreurs'],
]

const WITHDRAWAL_FLOW = [
  ['withdrawal_requested', 'Retrait demandé'],
  ['user_confirmed', 'Retrait confirmé'],
  ['delivering', 'Livraison en cours'],
  ['completed', 'Livraison terminée'],
]

const DEPOSIT_FLOW = [
  ['pending', 'Dépôt demandé'],
  ['receiver_assigned', 'Receveur en cours'],
  ['deposit_in_progress', 'Dépôt en cours'],
  ['completed', 'Dépôt effectué'],
]

function vipStatus(op) {
  if (op.status === 'pin_required') return 'PIN en attente'
  if (op.status === 'withdrawal_requested') return 'Retrait demandé'
  if (op.status === 'user_confirmed') return 'Retrait confirmé par l’utilisateur'
  if (op.type === 'deposit') {
    if (op.status === 'pending') return 'Dépôt demandé'
    if (op.status === 'receiver_assigned' || op.status === 'delivering') return 'Receveur en cours'
    if (op.status === 'deposit_in_progress') return 'Dépôt en cours'
    if (op.status === 'completed') return 'Dépôt effectué'
  }
  if (op.status === 'pending') return 'Arrivée'
  if (op.status === 'delivering') return 'Livraison en cours'
  if (op.status === 'completed') return 'Livraison terminée'
  return op.status
}

function withdrawalBucket(op) {
  if (op.status === 'pin_required' || op.status === 'withdrawal_requested') return 'withdrawal_requested'
  if (op.status === 'pending') return 'user_confirmed'
  return op.status
}

function depositBucket(op) {
  if (op.status === 'delivering') return 'receiver_assigned'
  return op.status
}

function isVipAlert(op) {
  if (op.type === 'deposit') return op.status === 'pending' || op.status === 'deposit_in_progress'
  return ['withdrawal_requested', 'user_confirmed', 'pin_required', 'pending'].includes(op.status)
}

function canAssignVip(op) {
  if (op.type === 'deposit') return ['pending', 'receiver_assigned', 'delivering'].includes(op.status)
  return ['pending', 'user_confirmed', 'delivering'].includes(op.status)
}

function courierLabel(op) {
  return op.type === 'deposit' ? 'Receveur' : 'Livreur'
}

function CountBadge({ value }) {
  if (!value) return null
  return <span className="choice-count">{value}</span>
}

function UserSuggest({ query, onQuery, results, onPick, picked }) {
  return (
    <div className="vip-suggest">
      <label>
        Nom ou numéro du client
        <input value={query} onChange={(event) => onQuery(event.target.value)} placeholder="Tapez pour filtrer les clients" />
      </label>
      {!picked && query.trim() && results.length ? (
        <ul className="vip-suggest-list">
          {results.map((user) => (
            <li key={user.id}>
              <button type="button" onClick={() => onPick(user)}>
                <strong>{user.name}</strong>
                <span>{formatPhone(user.phone)}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {!picked && query.trim() && !results.length ? <p className="muted">Aucun client correspondant.</p> : null}
    </div>
  )
}

function feeUsd(feeCdf, rate) {
  const cdf = Number(String(feeCdf).replace(/\s/g, '').replace(',', '.'))
  const fx = Number(rate)
  if (!Number.isFinite(cdf) || cdf < 0 || !Number.isFinite(fx) || fx <= 0) return ''
  return String(Math.round((cdf / fx) * 100) / 100)
}

function mapSrc(op) {
  if (op.lat == null || op.lng == null) return ''
  const lat = Number(op.lat)
  const lng = Number(op.lng)
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return ''
  const delta = 0.01
  return `https://www.openstreetmap.org/export/embed.html?bbox=${lng - delta}%2C${lat - delta}%2C${lng + delta}%2C${lat + delta}&layer=mapnik&marker=${lat}%2C${lng}`
}

function routeHref(op) {
  if (op.lat == null || op.lng == null) return ''
  return `https://www.google.com/maps/dir/?api=1&destination=${op.lat},${op.lng}`
}

export function VipView() {
  const { vipClients, vipDeliverers, vipOperations, vipFees, vipWithdrawalNumbers, session, busy } = useAppState()
  const controller = useAppController()
  const [tab, setTab] = useState('create')
  const [flow, setFlow] = useState('withdrawal_requested')
  const [query, setQuery] = useState('')
  const [hits, setHits] = useState([])
  const [picked, setPicked] = useState(null)
  const [deliveryQuery, setDeliveryQuery] = useState('')
  const [deliveryHits, setDeliveryHits] = useState([])
  const [pickedDelivery, setPickedDelivery] = useState(null)
  const [assignOp, setAssignOp] = useState(null)
  const [detailOp, setDetailOp] = useState(null)
  const [removeVip, setRemoveVip] = useState(null)
  const [removeCourier, setRemoveCourier] = useState(null)
  const [removeNumber, setRemoveNumber] = useState(null)
  const [feeCdf, setFeeCdf] = useState(String(vipFees?.vip_service_fee_cdf ?? 2000))
  const [minUsd, setMinUsd] = useState(String(vipFees?.vip_min_withdrawal_usd ?? 500))
  const [numberNetwork, setNumberNetwork] = useState('orange')
  const [numberPhone, setNumberPhone] = useState('')
  const [numberName, setNumberName] = useState('')
  const isAdmin = ['superadmin', 'admin'].includes(session?.role)
  const rate = vipFees?.usd_cdf_rate || 2880

  useEffect(() => {
    const timer = setInterval(() => {
      controller.loadVip()
    }, 15000)
    return () => clearInterval(timer)
  }, [controller])

  useEffect(() => {
    if (vipFees?.vip_service_fee_cdf != null) setFeeCdf(String(vipFees.vip_service_fee_cdf))
    if (vipFees?.vip_min_withdrawal_usd != null) setMinUsd(String(vipFees.vip_min_withdrawal_usd))
  }, [vipFees])

  useEffect(() => {
    let alive = true
    const timer = setTimeout(async () => {
      if (!query.trim()) {
        setHits([])
        return
      }
      const rows = await controller.searchVipUsers(query)
      if (alive) setHits(rows.filter((user) => !user.is_vip))
    }, 280)
    return () => {
      alive = false
      clearTimeout(timer)
    }
  }, [controller, query])

  useEffect(() => {
    let alive = true
    const timer = setTimeout(async () => {
      if (!deliveryQuery.trim()) {
        setDeliveryHits([])
        return
      }
      const rows = await controller.searchVipUsers(deliveryQuery)
      if (alive) setDeliveryHits(rows.filter((user) => !user.is_delivery))
    }, 280)
    return () => {
      alive = false
      clearTimeout(timer)
    }
  }, [controller, deliveryQuery])

  const withdrawals = useMemo(() => (vipOperations || []).filter((item) => item.type === 'withdrawal'), [vipOperations])
  const deposits = useMemo(() => (vipOperations || []).filter((item) => item.type === 'deposit'), [vipOperations])
  const withdrawalAlerts = withdrawals.filter(isVipAlert).length
  const depositAlerts = deposits.filter(isVipAlert).length
  const withdrawalCounts = useMemo(() => {
    const counts = {}
    for (const [id] of WITHDRAWAL_FLOW) counts[id] = withdrawals.filter((item) => withdrawalBucket(item) === id).length
    return counts
  }, [withdrawals])
  const depositCounts = useMemo(() => {
    const counts = {}
    for (const [id] of DEPOSIT_FLOW) counts[id] = deposits.filter((item) => depositBucket(item) === id).length
    return counts
  }, [deposits])

  const kindOps = tab === 'deposit' ? deposits : withdrawals
  const flowOps = useMemo(() => {
    if (tab === 'deposit') return kindOps.filter((item) => depositBucket(item) === flow)
    return kindOps.filter((item) => withdrawalBucket(item) === flow)
  }, [kindOps, flow, tab])

  function openTab(id) {
    setTab(id)
    if (id === 'withdrawal') setFlow('withdrawal_requested')
    if (id === 'deposit') setFlow('pending')
  }

  return (
    <div className="stack">
      <div className="chips" role="tablist" aria-label="Gestion VIP">
        {TABS.map(([id, label]) => {
          const count = id === 'withdrawal' ? withdrawalAlerts : id === 'deposit' ? depositAlerts : 0
          return (
            <button
              key={id}
              type="button"
              role="tab"
              className={tab === id ? 'choice on' : 'choice'}
              aria-selected={tab === id}
              onClick={() => openTab(id)}
            >
              {label}
              <CountBadge value={count} />
            </button>
          )
        })}
      </div>

      {tab === 'create' ? (
        <article className="card stack">
          <h3>Ajouter un client VIP</h3>
          <p className="muted">Saisissez le nom ou le numéro : la liste propose les clients déjà inscrits dans l’application.</p>
          <UserSuggest
            query={query}
            onQuery={(value) => {
              setQuery(value)
              setPicked(null)
            }}
            results={hits}
            picked={picked}
            onPick={(user) => {
              setPicked(user)
              setQuery(`${user.name} · ${formatPhone(user.phone)}`)
              setHits([])
            }}
          />
          {picked ? (
            <div className="row">
              <div>
                <strong>{picked.name}</strong>
                <span className="muted">{formatPhone(picked.phone)}</span>
              </div>
              <button
                type="button"
                className="primary"
                disabled={busy}
                onClick={async () => {
                  await controller.addVipClient(picked.id)
                  setPicked(null)
                  setQuery('')
                  setTab('list')
                }}
              >
                Créer un VIP
              </button>
            </div>
          ) : null}
        </article>
      ) : null}

      {tab === 'list' ? (
        <div className="stack">
          <SearchField label="Rechercher un VIP" value={query} onChange={setQuery} />
          {(vipClients || [])
            .filter((user) => !query.trim() || `${user.name} ${user.phone}`.toLowerCase().includes(query.trim().toLowerCase()))
            .map((user) => (
              <article key={user.id} className="card row">
                <div>
                  <strong>{user.name}</strong>
                  <span className="muted">{formatPhone(user.phone)}</span>
                </div>
                <div className="end">
                  <StatusChip positive>VIP</StatusChip>
                  {isAdmin ? (
                    <button type="button" className="ghost danger-text" disabled={busy} onClick={() => setRemoveVip(user)}>
                      Retirer
                    </button>
                  ) : (
                    <span className="muted">Lecture seule</span>
                  )}
                </div>
              </article>
            ))}
          {!(vipClients || []).length ? <p className="muted">Aucun client VIP pour le moment.</p> : null}
        </div>
      ) : null}

      {tab === 'fees' ? (
        <form
          className="card form stack"
          onSubmit={(event) => {
            event.preventDefault()
            controller.saveVipFees({ feeCdf })
          }}
        >
          <h3>Frais de services VIP</h3>
          <p className="muted">Définissez le frais en francs. L’équivalent en dollars est calculé avec le taux des paramètres.</p>
          <label>
            Frais en CDF
            <input value={feeCdf} onChange={(event) => setFeeCdf(event.target.value)} />
            <small>Montant de référence, appliqué si le VIP retire en francs</small>
          </label>
          <label>
            Équivalent en USD
            <input readOnly value={feeUsd(feeCdf, rate)} />
            <small>Même frais converti au taux actuel : 1 USD = {rate} CDF</small>
          </label>
          <button type="submit" className="primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer les frais'}</button>
        </form>
      ) : null}

      {tab === 'minimum' ? (
        <form
          className="card form stack"
          onSubmit={(event) => {
            event.preventDefault()
            controller.saveVipMinWithdrawal({ minUsd })
          }}
        >
          <h3>Montant minimum de retrait VIP</h3>
          <p className="muted">Un VIP ne peut pas lancer un retrait en dessous de ce montant. Le minimum en francs est converti avec le taux des paramètres.</p>
          <label>
            Minimum en USD
            <input value={minUsd} onChange={(event) => setMinUsd(event.target.value)} />
            <small>Par défaut 500 USD</small>
          </label>
          <label>
            Équivalent en CDF
            <input
              readOnly
              value={(() => {
                const usd = Number(String(minUsd).replace(/\s/g, '').replace(',', '.'))
                if (!Number.isFinite(usd) || usd < 0) return ''
                return String(Math.round(usd * Number(rate || 2880)))
              })()}
            />
            <small>Même minimum converti au taux actuel : 1 USD = {rate} CDF</small>
          </label>
          <button type="submit" className="primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer le minimum'}</button>
        </form>
      ) : null}

      {tab === 'numbers' ? (
        <div className="stack">
          <form
            className="card form stack"
            onSubmit={async (event) => {
              event.preventDefault()
              await controller.addVipWithdrawalNumber({
                network: numberNetwork,
                phone: numberPhone,
                accountName: numberName,
              })
              setNumberPhone('')
              setNumberName('')
            }}
          >
            <h3>Numéros de retrait</h3>
            <p className="muted">Un ou plusieurs numéros par opérateur. Le VIP reçoit le numéro et le nom selon l’opérateur choisi.</p>
            <label>
              Opérateur
              <select value={numberNetwork} onChange={(event) => setNumberNetwork(event.target.value)}>
                {OPERATOR_OPTIONS.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label>
              Numéro
              <input value={numberPhone} onChange={(event) => setNumberPhone(event.target.value)} placeholder="0810 000 000" />
            </label>
            <label>
              Nom du numéro
              <input value={numberName} onChange={(event) => setNumberName(event.target.value)} placeholder="Fast-Cash Gombe" />
            </label>
            <button type="submit" className="primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Ajouter le numéro'}</button>
          </form>
          {(vipWithdrawalNumbers || []).map((item) => (
            <article key={item.id} className="card row">
              <div>
                <strong>{item.account_name}</strong>
                <span className="muted">{formatPhone(item.phone)} · {item.network_label}</span>
              </div>
              <div className="end">
                <StatusChip positive={item.is_active}>{item.is_active ? 'Actif' : 'Inactif'}</StatusChip>
                {isAdmin ? (
                  <button type="button" className="ghost danger-text" disabled={busy} onClick={() => setRemoveNumber(item)}>
                    Retirer
                  </button>
                ) : null}
              </div>
            </article>
          ))}
          {!(vipWithdrawalNumbers || []).length ? <p className="muted">Aucun numéro de retrait pour le moment.</p> : null}
        </div>
      ) : null}

      {tab === 'withdrawal' || tab === 'deposit' ? (
        <div className="stack">
          <div className="chips">
            {(tab === 'deposit' ? DEPOSIT_FLOW : WITHDRAWAL_FLOW).map(([id, label]) => {
              const counts = tab === 'deposit' ? depositCounts : withdrawalCounts
              return (
                <button key={id} type="button" className={flow === id ? 'choice on' : 'choice'} onClick={() => setFlow(id)}>
                  {label}
                  <CountBadge value={counts[id]} />
                </button>
              )
            })}
          </div>
          {flowOps.map((op) => (
            <article key={op.id} className="card row">
              <div>
                <strong>{op.user_name}</strong>
                <span className="muted">{formatPhone(op.phone)} · {op.network_label}</span>
                <span className="muted">{op.reference} · {formatMoney(op.amount, op.currency)} · {formatDate(op.created_at)}</span>
                <span className="muted">{op.delivery_name ? `${courierLabel(op)} : ${op.delivery_name}` : `Aucun ${courierLabel(op).toLowerCase()} assigné`}</span>
                {op.type === 'deposit' && op.location_ref ? <span className="muted">Position : {op.location_ref}</span> : null}
              </div>
              <div className="end">
                <StatusChip positive={op.status === 'completed'}>{vipStatus(op)}</StatusChip>
                <button type="button" className="ghost" onClick={() => setDetailOp(op)}>Ouvrir</button>
                {canAssignVip(op) ? (
                  <button type="button" className="ghost" disabled={busy} onClick={() => setAssignOp(op)}>
                    {op.delivery_name ? 'Réassigner' : `Assigner un ${courierLabel(op).toLowerCase()}`}
                  </button>
                ) : null}
                {op.type === 'deposit' && op.status === 'deposit_in_progress' ? (
                  <button type="button" className="primary" disabled={busy} onClick={() => controller.completeVipDeposit(op.id)}>
                    Dépôt effectué
                  </button>
                ) : null}
              </div>
            </article>
          ))}
          {!flowOps.length ? <p className="muted">Aucune demande dans cet onglet.</p> : null}
        </div>
      ) : null}

      {tab === 'history' ? (
        <div className="stack">
          {(vipOperations || []).map((op) => (
            <article key={op.id} className="card row">
              <div>
                <strong>{op.user_name}</strong>
                <span className="muted">{op.type === 'deposit' ? 'Dépôt' : 'Retrait'} · {formatMoney(op.amount, op.currency)} · {op.network_label} · {formatDate(op.created_at)}</span>
                <span className="muted">{op.location_ref || 'Position non confirmée'} · {op.reference}</span>
                <span className="muted">{op.delivery_name ? `${courierLabel(op)} : ${op.delivery_name}` : `Sans ${courierLabel(op).toLowerCase()}`}{op.rating_stars ? ` · ${op.rating_stars}/5` : ''}</span>
              </div>
              <div className="end">
                <StatusChip positive={op.status === 'completed'}>{vipStatus(op)}</StatusChip>
                <button type="button" className="ghost" onClick={() => setDetailOp(op)}>Détail</button>
              </div>
            </article>
          ))}
          {!(vipOperations || []).length ? <p className="muted">Aucune opération VIP dans l’historique.</p> : null}
        </div>
      ) : null}

      {tab === 'deliverers' ? (
        <div className="stack">
          <article className="card stack">
            <h3>Ajouter un livreur</h3>
            <p className="muted">Le livreur se connecte comme un client. Le menu Livraison apparaît sur son accueil. Pour un dépôt, il intervient comme receveur : il scanne le QR du client et repart avec l’argent.</p>
            <UserSuggest
              query={deliveryQuery}
              onQuery={(value) => {
                setDeliveryQuery(value)
                setPickedDelivery(null)
              }}
              results={deliveryHits}
              picked={pickedDelivery}
              onPick={(user) => {
                setPickedDelivery(user)
                setDeliveryQuery(`${user.name} · ${formatPhone(user.phone)}`)
                setDeliveryHits([])
              }}
            />
            {pickedDelivery ? (
              <button
                type="button"
                className="primary"
                disabled={busy}
                onClick={async () => {
                  await controller.addVipDeliverer(pickedDelivery.id)
                  setPickedDelivery(null)
                  setDeliveryQuery('')
                }}
              >
                Ajouter comme livreur
              </button>
            ) : null}
          </article>
          {(vipDeliverers || []).map((user) => (
            <article key={user.id} className="card row">
              <div>
                <strong>{user.name}</strong>
                <span className="muted">{formatPhone(user.phone)}</span>
                <span className="muted">{user.rating_count ? `Note ${user.rating_avg}/5 · ${user.rating_count} avis` : 'Pas encore noté'}</span>
              </div>
              <div className="end">
                <StatusChip positive>Livreur</StatusChip>
                {isAdmin ? (
                  <button type="button" className="ghost danger-text" disabled={busy} onClick={() => setRemoveCourier(user)}>
                    Retirer
                  </button>
                ) : null}
              </div>
            </article>
          ))}
        </div>
      ) : null}

      {detailOp ? (
        <div className="modal-back" role="presentation" onClick={() => setDetailOp(null)}>
          <div className="modal stack vip-detail" onClick={(event) => event.stopPropagation()}>
            <h3>{detailOp.type === 'withdrawal' ? 'Retrait VIP' : 'Dépôt VIP'}</h3>
            <p><b>{detailOp.user_name}</b> · {formatPhone(detailOp.phone)} · {detailOp.network_label}</p>
            <p>Montant : {formatMoney(detailOp.amount, detailOp.currency)}</p>
            {detailOp.service_fee ? <p>Frais de services : {formatMoney(detailOp.service_fee, detailOp.currency)}</p> : null}
            {detailOp.company_phone ? <p>Numéro de retrait : {formatPhone(detailOp.company_phone)} · {detailOp.company_name}</p> : null}
            {detailOp.token_code || detailOp.status !== 'withdrawal_requested' ? <p>Ticket : {detailOp.token_code || detailOp.reference}</p> : null}
            {detailOp.location_ref ? <p>Référence : {detailOp.location_ref}</p> : null}
            {detailOp.delivery_name ? <p>{courierLabel(detailOp)} : {detailOp.delivery_name}</p> : null}
            {detailOp.rating_stars ? <p>Note : {detailOp.rating_stars}/5{detailOp.rating_comment ? ` · ${detailOp.rating_comment}` : ''}</p> : null}
            {mapSrc(detailOp) ? (
              <>
                <iframe className="vip-map" title="Position du client VIP" src={mapSrc(detailOp)} />
                <a href={routeHref(detailOp)} target="_blank" rel="noreferrer">Itinéraire vers le client</a>
              </>
            ) : (
              <p className="muted">
                {detailOp.type === 'deposit'
                  ? 'La position s’affiche dès la demande de dépôt du client.'
                  : 'La position s’affiche après la confirmation du retrait par le client.'}
              </p>
            )}
            {canAssignVip(detailOp) ? (
              <button type="button" className="primary" disabled={busy} onClick={() => { setAssignOp(detailOp); setDetailOp(null) }}>
                {detailOp.delivery_name ? `Réassigner un ${courierLabel(detailOp).toLowerCase()}` : `Assigner un ${courierLabel(detailOp).toLowerCase()}`}
              </button>
            ) : null}
            {detailOp.type === 'deposit' && detailOp.status === 'deposit_in_progress' ? (
              <button
                type="button"
                className="primary"
                disabled={busy}
                onClick={async () => {
                  await controller.completeVipDeposit(detailOp.id)
                  setDetailOp(null)
                }}
              >
                Dépôt effectué
              </button>
            ) : null}
            <button type="button" className="text-button" onClick={() => setDetailOp(null)}>Fermer</button>
          </div>
        </div>
      ) : null}

      {assignOp ? (
        <div className="modal-back" role="presentation" onClick={() => setAssignOp(null)}>
          <div className="modal stack" onClick={(event) => event.stopPropagation()}>
            <h3>Assigner un {courierLabel(assignOp).toLowerCase()}</h3>
            <p className="muted">{assignOp.user_name} · {formatMoney(assignOp.amount, assignOp.currency)}</p>
            {assignOp.type === 'deposit' ? (
              <p className="muted">{formatPhone(assignOp.phone)} · {assignOp.location_ref || 'Position non renseignée'}</p>
            ) : null}
            <button
              type="button"
              className="primary"
              disabled={busy}
              onClick={async () => {
                await controller.assignVip(assignOp.id, null)
                setAssignOp(null)
              }}
            >
              Assigner automatiquement
            </button>
            {(vipDeliverers || []).map((user) => (
              <button
                key={user.id}
                type="button"
                className="ghost"
                disabled={busy}
                onClick={async () => {
                  await controller.assignVip(assignOp.id, user.id)
                  setAssignOp(null)
                }}
              >
                {user.name} · {formatPhone(user.phone)}{user.rating_count ? ` · ${user.rating_avg}/5` : ''}
              </button>
            ))}
            <button type="button" className="text-button" onClick={() => setAssignOp(null)}>Fermer</button>
          </div>
        </div>
      ) : null}

      {removeVip ? (
        <Modal
          title="Retirer ce client VIP ?"
          text={`${removeVip.name} ne verra plus le menu VIP.`}
          confirmLabel="Retirer"
          onClose={() => setRemoveVip(null)}
          onConfirm={async () => {
            const id = removeVip.id
            setRemoveVip(null)
            await controller.removeVipClient(id)
          }}
        />
      ) : null}

      {removeCourier ? (
        <Modal
          title="Retirer ce livreur ?"
          text={`${removeCourier.name} n’aura plus le menu Livraison.`}
          confirmLabel="Retirer"
          onClose={() => setRemoveCourier(null)}
          onConfirm={async () => {
            const id = removeCourier.id
            setRemoveCourier(null)
            await controller.removeVipDeliverer(id)
          }}
        />
      ) : null}

      {removeNumber ? (
        <Modal
          title="Retirer ce numéro ?"
          text={`${removeNumber.account_name} · ${formatPhone(removeNumber.phone)} ne sera plus proposé aux VIP.`}
          confirmLabel="Retirer"
          onClose={() => setRemoveNumber(null)}
          onConfirm={async () => {
            const id = removeNumber.id
            setRemoveNumber(null)
            await controller.removeVipWithdrawalNumber(id)
          }}
        />
      ) : null}
    </div>
  )
}
