import { useEffect, useMemo, useState } from 'react'
import { useAppController, useAppState } from '../controllers/context'
import { Modal } from './ui'

const EMPTY = {
  id: null,
  audience: 'user',
  title: '',
  body: '',
  image_data: '',
  sort_order: 0,
  is_active: true,
}

function slidePreview(slide) {
  const style = slide.image_data
    ? { backgroundImage: `linear-gradient(180deg, rgba(14,32,59,0), rgba(14,32,59,.18)), url(${slide.image_data})` }
    : { background: 'linear-gradient(135deg, #ff8a3d 0%, #ff6a00 55%, #0e203b 140%)' }
  return (
    <article key={slide.id || `${slide.audience}-${slide.title}`} className="carousel-slide" style={style}>
      <div className="carousel-caption">
        {slide.title ? <strong>{slide.title}</strong> : null}
        {slide.body ? <p>{slide.body}</p> : null}
        {!slide.title && !slide.body ? <p className="muted">Slide sans texte</p> : null}
      </div>
    </article>
  )
}

function readImageFile(file) {
  return new Promise((resolve, reject) => {
    if (!file) {
      resolve('')
      return
    }
    if (!String(file.type || '').startsWith('image/')) {
      reject(new Error('Choisissez une image (JPG, PNG, WebP…).'))
      return
    }
    if (file.size > 1_200_000) {
      reject(new Error('Image trop lourde (max ~1,2 Mo).'))
      return
    }
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result || ''))
    reader.onerror = () => reject(new Error('Impossible de lire l’image.'))
    reader.readAsDataURL(file)
  })
}

export function CommunicationView() {
  const { carouselSlides, busy } = useAppState()
  const controller = useAppController()
  const [tab, setTab] = useState('preview')
  const [audienceFilter, setAudienceFilter] = useState('user')
  const [draft, setDraft] = useState(null)
  const [confirmDelete, setConfirmDelete] = useState(null)
  const [confirmReset, setConfirmReset] = useState(null)
  const [formError, setFormError] = useState('')

  useEffect(() => {
    controller.loadCarouselSlides()
  }, [controller])

  const userSlides = useMemo(
    () => (carouselSlides || []).filter((item) => item.audience === 'user' && item.is_active !== false),
    [carouselSlides],
  )
  const pdrSlides = useMemo(
    () => (carouselSlides || []).filter((item) => item.audience === 'pdr' && item.is_active !== false),
    [carouselSlides],
  )
  const configRows = useMemo(
    () => (carouselSlides || []).filter((item) => item.audience === audienceFilter)
      .slice()
      .sort((a, b) => (a.sort_order - b.sort_order) || (a.id - b.id)),
    [carouselSlides, audienceFilter],
  )

  function openCreate() {
    setFormError('')
    setDraft({ ...EMPTY, audience: audienceFilter })
  }

  function openEdit(slide) {
    setFormError('')
    setDraft({
      id: slide.id,
      audience: slide.audience,
      title: slide.title || '',
      body: slide.body || '',
      image_data: slide.image_data || '',
      sort_order: slide.sort_order ?? 0,
      is_active: slide.is_active !== false,
    })
  }

  async function onPickImage(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file || !draft) return
    try {
      const data = await readImageFile(file)
      setDraft((current) => ({ ...current, image_data: data }))
      setFormError('')
    } catch (error) {
      setFormError(error?.message || 'Image invalide.')
    }
  }

  async function saveDraft(event) {
    event.preventDefault()
    if (!draft) return
    setFormError('')
    try {
      await controller.saveCarouselSlide(draft)
      setDraft(null)
    } catch (error) {
      setFormError(error?.message || 'Enregistrement impossible.')
    }
  }

  return (
    <div className="stack">
      <div className="chips" role="tablist" aria-label="Communication">
        <button type="button" role="tab" className={tab === 'preview' ? 'choice on' : 'choice'} aria-selected={tab === 'preview'} onClick={() => setTab('preview')}>
          Aperçu carrousels
        </button>
        <button type="button" role="tab" className={tab === 'config' ? 'choice on' : 'choice'} aria-selected={tab === 'config'} onClick={() => setTab('config')}>
          Configuration
        </button>
      </div>
      <p className="muted">
        {tab === 'preview'
          ? 'Ce que voient les clients et les PDR : proximité, PDR et cash rapide (charte Fast-Cash).'
          : 'Modifiez texte et image. Sans image, un visuel charte est appliqué. Réinitialiser restaure les 3 slides d’origine.'}
      </p>

      {tab === 'preview' ? (
        <div className="stack">
          <article className="card stack">
            <h3>Carrousel client</h3>
            {userSlides.length ? (
              <div className="carousel-track">{userSlides.map(slidePreview)}</div>
            ) : (
              <p className="muted">Aucun slide actif pour les clients.</p>
            )}
          </article>
          <article className="card stack">
            <h3>Carrousel PDR</h3>
            {pdrSlides.length ? (
              <div className="carousel-track">{pdrSlides.map(slidePreview)}</div>
            ) : (
              <p className="muted">Aucun slide actif pour les PDR.</p>
            )}
          </article>
        </div>
      ) : (
        <div className="stack">
          <div className="toolbar">
            <div className="chips">
              <button type="button" className={audienceFilter === 'user' ? 'choice on' : 'choice'} onClick={() => setAudienceFilter('user')}>Client</button>
              <button type="button" className={audienceFilter === 'pdr' ? 'choice on' : 'choice'} onClick={() => setAudienceFilter('pdr')}>PDR</button>
            </div>
            <div className="end">
              <button type="button" className="ghost" disabled={busy} onClick={() => setConfirmReset(audienceFilter)}>
                Réinitialiser {audienceFilter === 'pdr' ? 'PDR' : 'client'}
              </button>
              <button type="button" className="ghost" disabled={busy} onClick={() => setConfirmReset('all')}>
                Tout réinitialiser
              </button>
              <button type="button" className="primary" onClick={openCreate}>Nouveau slide</button>
            </div>
          </div>
          {configRows.map((slide) => (
            <article key={slide.id} className="card row">
              <div>
                <strong>{slide.title || 'Sans titre'}</strong>
                <span className="muted">{slide.body || 'Pas de texte'}</span>
                <span className="muted">Ordre {slide.sort_order} · {slide.is_active ? 'Actif' : 'Inactif'} · {slide.image_data ? 'Image OK' : 'Image défaut'}</span>
              </div>
              <div className="end">
                <button type="button" className="ghost" disabled={busy} onClick={() => openEdit(slide)}>Modifier</button>
                <button type="button" className="ghost danger-text" disabled={busy} onClick={() => setConfirmDelete(slide)}>Supprimer</button>
              </div>
            </article>
          ))}
          {!configRows.length ? <p className="muted">Aucun slide pour cette audience.</p> : null}
        </div>
      )}

      {draft ? (
        <div className="modal-back" role="presentation" onClick={() => setDraft(null)}>
          <form className="modal form stack" onClick={(event) => event.stopPropagation()} onSubmit={saveDraft}>
            <h3>{draft.id ? 'Modifier le slide' : 'Nouveau slide'}</h3>
            <label>
              Audience
              <select value={draft.audience} onChange={(event) => setDraft((current) => ({ ...current, audience: event.target.value }))}>
                <option value="user">Client</option>
                <option value="pdr">PDR</option>
              </select>
            </label>
            <label>Titre<input value={draft.title} onChange={(event) => setDraft((current) => ({ ...current, title: event.target.value }))} /></label>
            <label>Texte<textarea rows={3} value={draft.body} onChange={(event) => setDraft((current) => ({ ...current, body: event.target.value }))} /></label>
            <label>
              Ordre
              <input type="number" value={draft.sort_order} onChange={(event) => setDraft((current) => ({ ...current, sort_order: Number(event.target.value) || 0 }))} />
            </label>
            <label className="check">
              <input type="checkbox" checked={draft.is_active} onChange={(event) => setDraft((current) => ({ ...current, is_active: event.target.checked }))} />
              Actif (visible dans l’app)
            </label>
            <label>
              Image d’arrière-plan
              <input type="file" accept="image/*" onChange={onPickImage} />
              <small>Optionnel : sans image, une image Fast-Cash par défaut est générée. JPG / PNG / WebP · max ~1,2 Mo.</small>
            </label>
            <label>
              URL / data image
              <input value={draft.image_data} onChange={(event) => setDraft((current) => ({ ...current, image_data: event.target.value }))} placeholder="laisser vide = image par défaut" />
            </label>
            {draft.image_data ? (
              <div className="carousel-track">{slidePreview(draft)}</div>
            ) : (
              <p className="muted">Aperçu : image par défaut appliquée à l’enregistrement.</p>
            )}
            {formError ? <p className="error">{formError}</p> : null}
            <div className="modal-actions">
              <button type="button" className="ghost" onClick={() => setDraft(null)}>Annuler</button>
              <button type="submit" className="primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer'}</button>
            </div>
          </form>
        </div>
      ) : null}

      {confirmDelete ? (
        <Modal
          title="Supprimer ce slide ?"
          text={`${confirmDelete.title || 'Sans titre'} sera retiré du carrousel ${confirmDelete.audience === 'pdr' ? 'PDR' : 'client'}.`}
          confirmLabel="Supprimer"
          onClose={() => setConfirmDelete(null)}
          onConfirm={async () => {
            const id = confirmDelete.id
            setConfirmDelete(null)
            await controller.deleteCarouselSlide(id)
          }}
        />
      ) : null}

      {confirmReset ? (
        <Modal
          title="Réinitialiser le carrousel ?"
          text={
            confirmReset === 'all'
              ? 'Les slides client et PDR seront remplacés par les 3 slides d’origine (texte + images).'
              : `Les slides ${confirmReset === 'pdr' ? 'PDR' : 'client'} seront remplacés par les 3 slides d’origine.`
          }
          confirmLabel="Réinitialiser"
          onClose={() => setConfirmReset(null)}
          onConfirm={async () => {
            const scope = confirmReset
            setConfirmReset(null)
            await controller.resetCarouselSlides(scope === 'all' ? undefined : scope)
          }}
        />
      ) : null}
    </div>
  )
}
