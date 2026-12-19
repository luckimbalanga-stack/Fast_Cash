import { useEffect, useMemo, useState } from 'react'
import { useAppController, useAppState } from '../controllers/context'
import { formatDate, formatMoney, formatPhone } from '../models/format'
import { Modal, SearchField, StatusChip } from './ui'

const TABS = [
  ['create', 'Créer un client VIP'],
  ['list', 'Liste VIP'],
  ['withdrawal', 'Retrait'],
  ['deposit', 'Dépôt'],
  ['deliverers', 'Livreurs'],
]

const FLOW = [
  ['pending', 'Arrivées'],
  ['delivering', 'En cours de livraison'],
  ['completed', 'Terminées'],
]

function vipStatus(op) {
  if (op.status === 'pin_required') return 'PIN en attente'
  if (op.status === 'pending') return 'Arrivée'
  if (op.status === 'delivering') return 'En cours de livraison'
  if (op.status === 'completed') return 'Terminée'
  return op.status
}

function isArriving(op) {
  return op.status === 'pin_required' || op.status === 'pending'
}

function isWaitingCourier(op) {
  return op.status === 'pending' && !op.delivery_user_id
}

function vipTabCounts(operations, type) {
  const rows = (operations || []).filter((item) => item.type === type)
  return {
    arriving: rows.filter(isArriving).length,
    waiting: rows.filter(isWaitingCourier).length,
  }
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

export function VipView() {
  const { vipClients, vipDeliverers, vipOperations, session, busy } = useAppState()
  const controller = useAppController()
  const [tab, setTab] = useState('create')
  const [flow, setFlow] = useState('pending')
  const [query, setQuery] = useState('')
  const [hits, setHits] = useState([])
  const [picked, setPicked] = useState(null)
  const [deliveryQuery, setDeliveryQuery] = useState('')
  const [deliveryHits, setDeliveryHits] = useState([])
  const [pickedDelivery, setPickedDelivery] = useState(null)
  const [assignOp, setAssignOp] = useState(null)
  const [removeVip, setRemoveVip] = useState(null)
  const [removeCourier, setRemoveCourier] = useState(null)
  const isAdmin = ['superadmin', 'admin'].includes(session?.role)

  useEffect(() => {
    const timer = setInterval(() => {
      controller.loadVip()
    }, 15000)
    return () => clearInterval(timer)
  }, [controller])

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

  const withdrawalCounts = useMemo(() => vipTabCounts(vipOperations, 'withdrawal'), [vipOperations])
  const depositCounts = useMemo(() => vipTabCounts(vipOperations, 'deposit'), [vipOperations])
  const kindOps = useMemo(
    () => (vipOperations || []).filter((item) => item.type === (tab === 'deposit' ? 'deposit' : 'withdrawal')),
    [vipOperations, tab],
  )
  const flowOps = useMemo(() => {
    if (flow === 'pending') {
      return kindOps.filter(isArriving)
    }
    return kindOps.filter((item) => item.status === flow)
  }, [kindOps, flow])
  const flowArriving = kindOps.filter(isArriving).length
  const flowWaiting = kindOps.filter(isWaitingCourier).length

  return (
    <div className="stack">
      <div className="chips" role="tablist" aria-label="Gestion VIP">
        {TABS.map(([id, label]) => {
          const counts = id === 'withdrawal' ? withdrawalCounts : id === 'deposit' ? depositCounts : null
          return (
            <button
              key={id}
              type="button"
              role="tab"
              className={tab === id ? 'choice on' : 'choice'}
              aria-selected={tab === id}
              aria-label={counts ? `${label}, ${counts.arriving} arrivée${counts.arriving > 1 ? 's' : ''}, ${counts.waiting} en attente de livreur` : label}
              onClick={() => setTab(id)}
            >
              {label}
              {counts ? <CountBadge value={counts.arriving} /> : null}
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

      {tab === 'withdrawal' || tab === 'deposit' ? (
        <div className="stack">
          <p className="vip-stats">
            <span><b>{flowArriving}</b> arrivée{flowArriving > 1 ? 's' : ''}</span>
            <span><b>{flowWaiting}</b> en attente de livreur</span>
          </p>
          <div className="chips">
            {FLOW.map(([id, label]) => (
              <button key={id} type="button" className={flow === id ? 'choice on' : 'choice'} onClick={() => setFlow(id)}>
                {label}
              </button>
            ))}
          </div>
          {flowOps.map((op) => (
            <article key={op.id} className="card row">
              <div>
                <strong>{op.user_name}</strong>
                <span className="muted">{formatPhone(op.phone)} · {op.network_label}</span>
                <span className="muted">{op.reference} · {formatMoney(op.amount, op.currency)} · {formatDate(op.created_at)}</span>
                <span className="muted">{op.delivery_name ? `Livreur : ${op.delivery_name}` : 'Aucun livreur assigné'}</span>
              </div>
              <div className="end">
                <StatusChip positive={op.status === 'completed'}>{vipStatus(op)}</StatusChip>
                {op.status === 'pending' || op.status === 'delivering' ? (
                  <button type="button" className="ghost" disabled={busy} onClick={() => setAssignOp(op)}>
                    {op.status === 'delivering' ? 'Réassigner' : 'Assigner un livreur'}
                  </button>
                ) : null}
              </div>
            </article>
          ))}
          {!flowOps.length ? <p className="muted">Aucune demande dans cet onglet.</p> : null}
        </div>
      ) : null}

      {tab === 'deliverers' ? (
        <div className="stack">
          <article className="card stack">
            <h3>Ajouter un livreur</h3>
            <p className="muted">Le livreur se connecte comme un client. Le menu Livraison apparaît sur son accueil.</p>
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

      {assignOp ? (
        <div className="modal-back" role="presentation" onClick={() => setAssignOp(null)}>
          <div className="modal stack" onClick={(event) => event.stopPropagation()}>
            <h3>Assigner un livreur</h3>
            <p className="muted">{assignOp.user_name} · {formatMoney(assignOp.amount, assignOp.currency)}</p>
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
                {user.name} · {formatPhone(user.phone)}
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
    </div>
  )
}
