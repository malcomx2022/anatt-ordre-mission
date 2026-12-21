/*
 * Mesure responsive sur l'API RÉELLE et les données de démonstration (lot 3 de
 * docs/responsive-etat-des-lieux.md) : complète audit_responsive.cjs, dont l'API simulée
 * renvoie des listes vides et aucun écran détail.
 *
 * Prérequis (base fraîche, comme le job CI « Recette · API réelle ») :
 *   cd backend && php artisan migrate:fresh --seed && php artisan db:seed --class=DemoCircuitSeeder
 *   php artisan serve --host=127.0.0.1 --port=8000
 *   node scripts/recette/rejeu-scenario.cjs && node scripts/recette/recette-api.cjs   (données variées)
 *   cd frontend && VITE_API_URL=http://127.0.0.1:8000 npx vite --port 5173 --host 127.0.0.1
 *
 * Usage : node docs/audit_responsive_donnees.cjs [largeurs=360,768,1024] [filtre de route]
 *   Variables : API_URL, APP_URL, CAPTURES=<dossier> (captures pleine page des écrans en défaut).
 *
 * Pour chaque écran : largeur du document (doit rester ≤ écran) et textes COUPÉS par une carte
 * (`overflow: hidden`) sans troncature volontaire — invisibles, donc un défaut même sans débordement —,
 * et grilles aux colonnes INÉGALES (colonne implicite : `col-span-2` sans préfixe dans une grille à
 * une colonne) — toutes les grilles du projet ont des pistes égales ; sinon les cartes se superposent.
 * L'API limite à 60 requêtes par minute et par compte : un écran servi en erreur (429) est rejoué
 * après une pause d'une minute.
 */
const fs = require('fs')
const path = require('path')
const { chromium } = require(require.resolve('playwright', { paths: [path.join(__dirname, '..', 'frontend')] }))

const API = (process.env.API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '') + '/api'
const APP = (process.env.APP_URL || 'http://127.0.0.1:5173').replace(/\/+$/, '')
const LARGEURS = (process.argv[2] || '360,768,1024').split(',').map(Number)
const FILTRE = process.argv[3] || ''
const CAPTURES = process.env.CAPTURES

async function api(token, chemin) {
  const r = await fetch(API + chemin, { headers: { Accept: 'application/json', Authorization: `Bearer ${token}` } })
  if (!r.ok) throw new Error(`${chemin} : HTTP ${r.status}`)
  return (await r.json()).data
}

/** Mesure exécutée dans la page. */
function mesurer() {
  const vw = document.documentElement.clientWidth
  const defile = (el) => {
    for (let p = el.parentElement; p; p = p.parentElement) {
      const ox = getComputedStyle(p).overflowX
      if (['auto', 'scroll', 'hidden', 'clip'].includes(ox)) return p !== document.body && p !== document.documentElement
    }
    return false
  }
  const fautifs = []
  const coupes = []
  const ecrases = [] // grilles aux colonnes inégales : colonne implicite, cartes superposées
  for (const g of document.querySelectorAll('body *')) {
    if (getComputedStyle(g).display !== 'grid' || !g.getBoundingClientRect().width) continue
    const pistes = getComputedStyle(g).gridTemplateColumns.split(' ').map(parseFloat)
    if (pistes.length > 1 && Math.max(...pistes) - Math.min(...pistes) > 2) ecrases.push(`grille ${pistes.map(Math.round).join(' / ')} px « ${(g.textContent || '').trim().slice(0, 30)} »`)
  }
  for (const el of document.querySelectorAll('body *')) {
    const b = el.getBoundingClientRect()
    if (!b.width) continue
    if (b.right > vw + 1 && !defile(el)) {
      const enfant = [...el.children].some((c) => { const cb = c.getBoundingClientRect(); return cb.width && cb.right > vw + 1 && !defile(c) })
      if (!enfant) fautifs.push(`${el.tagName.toLowerCase()} « ${(el.textContent || '').trim().slice(0, 40)} » → ${Math.round(b.right)} px`)
    }
    if (el.children.length || !(el.textContent || '').trim() || getComputedStyle(el).textOverflow === 'ellipsis') continue
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const ox = getComputedStyle(p).overflowX
      if (ox === 'auto' || ox === 'scroll') break
      if (ox === 'hidden' || ox === 'clip') {
        if (b.right > p.getBoundingClientRect().right + 2) coupes.push(`« ${el.textContent.trim().slice(0, 30)} »`)
        break
      }
    }
  }
  return { vw, doc: document.documentElement.scrollWidth, fautifs: fautifs.slice(0, 5), coupes: coupes.slice(0, 5), ecrases: ecrases.slice(0, 5) }
}

;(async () => {
  const connexion = await fetch(API + '/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ email: 'superadmin@anatt.bj', password: 'password' }),
  }).then((r) => r.json())
  const token = connexion.data.token

  // Écrans détail : l'OM le plus chargé (amendé : versements + amendements), états signés.
  const ordres = await api(token, '/ordres?per_page=100')
  const missions = await api(token, '/missions?per_page=100')
  const preuves = await api(token, '/preuves')
  const audit = await api(token, '/audit')
  const agents = await api(token, '/agents')
  const utilisateurs = await api(token, '/admin/users')
  const om = ordres.find((o) => missions.some((m) => m.id === o.mission_id && /avenant/i.test(m.objet))) || ordres[0]
  const etats = missions.filter((m) => m.etat_statut).map((m) => `/missions/${m.id}/etat`)

  const routes = [
    '/', '/ordres', '/ordres/nouveau', `/ordres/${om.id}`, `/ordres/${om.id}/pdf`, `/ordres/${om.id}/historique`,
    '/missions', '/etats', ...etats,
    '/paiements', '/paiements/mtn', '/paiements/moov', '/paiements/statuts', '/paiements/reconciliation',
    '/paiements/historique', '/paiements/regularisations',
    '/preuves', preuves[0] && `/preuves/${preuves[0].id}`,
    '/rapports', '/rapports/mensuel', '/rapports/agents', '/rapports/trop-percus', '/rapports/export',
    '/agents', agents[0] && `/agents/${agents[0].id}`, '/audit', audit[0] && `/audit/${audit[0].id}`,
    '/taux', '/taux/configurer',
    // Administration (lot 4) et personnel
    '/agents/nouveau', '/agents/import', agents[0] && `/agents/${agents[0].id}/modifier`, '/mon-profil',
    '/admin/utilisateurs', '/admin/utilisateurs/nouveau', utilisateurs[1] && `/admin/utilisateurs/${utilisateurs[1].id}/permissions`,
    '/admin/roles', '/admin/signatures', '/admin/parametres', '/admin/email', '/admin/sauvegardes',
  ].filter(Boolean).filter((r) => r.includes(FILTRE))

  const navigateur = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE })
  let defauts = 0
  for (const largeur of LARGEURS) {
    const contexte = await navigateur.newContext({ viewport: { width: largeur, height: 800 } })
    await contexte.addInitScript((t) => localStorage.setItem('auth_token', t), token)
    const page = await contexte.newPage()
    for (const route of routes) {
      for (let essai = 0; essai < 3; essai++) {
        await page.goto(APP + route, { waitUntil: 'networkidle' })
        await page.waitForTimeout(300)
        if (!(await page.getByText('Erreur serveur').count())) break
        await page.waitForTimeout(61_000) // limite de 60 requêtes / minute
      }
      await page.evaluate(() => document.fonts.ready)
      const m = await page.evaluate(mesurer)
      const ok = m.doc <= m.vw && !m.coupes.length && !m.ecrases.length
      if (!ok) defauts++
      console.log(`${largeur} ${ok ? 'OK' : 'KO'} ${route} (document ${m.doc} px)`)
      for (const f of m.fautifs) console.log(`      déborde : ${f}`)
      if (m.coupes.length) console.log(`      coupé   : ${m.coupes.join(' | ')}`)
      if (m.ecrases.length) console.log(`      grille  : ${m.ecrases.join(' | ')}`)
      if (!ok && CAPTURES) {
        fs.mkdirSync(CAPTURES, { recursive: true })
        await page.screenshot({ path: path.join(CAPTURES, `${largeur}${route.replace(/\//g, '_')}.png`), fullPage: true })
      }
    }
    await contexte.close()
  }
  await navigateur.close()
  console.log(`\n${routes.length} écrans × ${LARGEURS.length} largeurs : ${defauts} en défaut.`)
  process.exitCode = defauts ? 1 : 0
})()
