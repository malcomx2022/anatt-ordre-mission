/*
 * Captures des écrans RÉELS de l'application, pour les maquettes de docs/ (refonte du 26/10/2026).
 *
 * Prérequis : l'API et le SPA tournent sur les données de démonstration.
 *   cd backend && php artisan migrate:fresh --seed && php artisan db:seed --class=DemoCircuitSeeder
 *   php artisan serve                                   # http://localhost:8000
 *   cd frontend && VITE_API_URL=http://localhost:8000 npm run build && npx vite preview --port 5173
 *   (build de production : pas de barre d'outils de développement sur les captures)
 *
 * Usage : node docs/capturer_ecrans.cjs
 *   API_URL / APP_URL pour d'autres adresses. Écrit docs/ecrans/*.jpg (bureau, 1440 px),
 *   docs/ecrans/mobile/*.jpg (téléphone tactile, 390 px) et docs/ecrans/ecrans.json, que lit docs/generer_maquettes.py.
 *
 * Le script fait d'abord avancer la mission DEMO-CIRCUIT dans le circuit (récapitulatif, contrôle,
 * visa, validation DG, amendement en trop-perçu, génération d'un lot MTN, dépôt d'une preuve de mission
 * par l'agent sur le portail public) pour que chaque écran
 * montre un état réaliste. À lancer sur une base fraîchement seedée : il n'est pas rejouable tel quel.
 */
const fs = require('fs')
const path = require('path')
const { chromium } = require('playwright')

const API = process.env.API_URL || 'http://localhost:8000'
const APP = process.env.APP_URL || 'http://localhost:5173'
const SORTIE = path.join(__dirname, 'ecrans')
const DEMO = 'CircuitTest2026!'

const COMPTES = {
  superadmin: ['superadmin@anatt.bj', 'password'],
  gestion: ['gestion@anatt.bj', 'password'],
  finance: ['finance@anatt.bj', 'password'],
  controle: ['demo.controleur@anatt.bj', DEMO],
  daf: ['demo.daf@anatt.bj', DEMO],
  dg: ['demo.dg@anatt.bj', DEMO],
}

const jetons = {}

/** Attestation de mission fictive, rendue en PNG (l'aperçu d'une image s'affiche, pas celui d'un PDF sans écran). */
async function imageAttestation(navigateur, reference, beneficiaire) {
  const page = await navigateur.newPage({ viewport: { width: 620, height: 820 } })
  await page.setContent(`<body style="margin:0;font:15px/1.6 Georgia,serif;color:#111;background:#fff">
    <div style="height:6px;background:linear-gradient(90deg,#1D9E4F 33%,#D4A843 33% 66%,#CE1126 66%)"></div>
    <div style="padding:48px 56px">
      <div style="font:700 13px Arial;letter-spacing:.08em;color:#14713A">RÉPUBLIQUE DU BÉNIN — SEMO</div>
      <h1 style="font:700 26px Arial;margin:28px 0 6px">Attestation de mission</h1>
      <div style="color:#555">Référence PDM-2026-000142</div>
      <p style="margin-top:36px">Nous attestons que <b>${beneficiaire}</b>, titulaire de l'ordre de mission
      n° <b>${reference}</b>, a effectivement accompli la mission qui lui a été confiée.</p>
      <p>Fait à Bohicon, le 30/11/2026.</p>
      <div style="margin-top:80px;text-align:right">Le chef de service<br><i style="font-size:22px">signé</i></div>
    </div></body>`)
  const png = await page.screenshot({ type: 'png' })
  await page.close()
  return png
}

async function api(compte, methode, chemin, corps) {
  const rep = await fetch(`${API}/api${chemin}`, {
    method: methode,
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      ...(jetons[compte] ? { Authorization: `Bearer ${jetons[compte]}` } : {}),
    },
    body: corps ? JSON.stringify(corps) : undefined,
  })
  const type = rep.headers.get('content-type') || ''
  const donnees = type.includes('json') ? await rep.json() : null
  if (!rep.ok) throw new Error(`${methode} ${chemin} → ${rep.status} ${JSON.stringify(donnees)}`)
  return donnees
}

async function connecter(compte) {
  const [email, password] = COMPTES[compte]
  for (;;) {
    try {
      const r = await api(compte, 'POST', '/auth/login', { email, password })
      jetons[compte] = r.data.token
      return
    } catch (e) {
      // Limite de 5 connexions par minute (throttle « login ») : on attend la minute suivante.
      if (!String(e.message).includes('→ 429')) throw e
      await new Promise((ok) => setTimeout(ok, 61000))
    }
  }
}

/** Fait avancer la mission de démonstration pour peupler les écrans. */
async function preparer(navigateur) {
  for (const c of Object.keys(COMPTES)) await connecter(c)

  const missions = (await api('gestion', 'GET', '/missions?per_page=100')).data
  const demo = missions.find((m) => (m.objet || '').includes('DEMO-CIRCUIT') || (m.imputation_budgetaire || '').includes('DEMO-CIRCUIT'))
    ?? missions[missions.length - 1]
  // Mission la plus ancienne (OM retranscrits, non validés) : récapitulatif en attente de contrôle.
  const aTraiter = missions.filter((m) => m.id !== demo.id && !m.etat_statut).sort((a, b) => a.id - b.id)[0]

  // Mission DEMO : état des avances jusqu'à la validation DG.
  const etat = (await api('gestion', 'POST', `/missions/${demo.id}/etat/recapituler`, { tranche: 'AVANCE' })).data
  await api('controle', 'PUT', `/etats/${etat.id}/numero`, { numero: 'EP-2026-0142' })
  await api('controle', 'POST', `/etats/${etat.id}/controler`)
  await api('daf', 'POST', `/etats/${etat.id}/viser`)
  await api('dg', 'POST', `/etats/${etat.id}/approuver`)

  // Un OM réduit après paiement de l'avance → trop-perçu (écran Régularisations).
  const ordres = (await api('gestion', 'GET', '/ordres?per_page=100')).data
  const omDemo = ordres.filter((o) => (o.mission_id ?? o.mission?.id) === demo.id)
  const reduit = omDemo[0]
  await api('gestion', 'POST', `/ordres/${reduit.id}/amender`, {
    nb_jours: 1, motif: 'Retour anticipé constaté par la direction (avenant).',
  })

  // Lot MTN de l'avance, laissé GENERE (en attente de dépôt).
  await fetch(`${API}/api/paiements/lots/generer`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${jetons.finance}`, 'Content-Type': 'application/json', Accept: '*/*' },
    body: JSON.stringify({ mission_id: demo.id, tranche: 'AVANCE', operateur: 'MTN' }),
  })

  // Une autre mission : récapitulatif établi, en attente de contrôle (file de travail).
  if (aTraiter) {
    try { await api('gestion', 'POST', `/missions/${aTraiter.id}/etat/recapituler`, { tranche: 'AVANCE' }) } catch (e) { console.warn(e.message) }
  }

  // Preuve de mission déposée par un agent sur le portail public (sans compte), laissée à vérifier.
  const justifie = omDemo.find((o) => o.id !== reduit.id) ?? reduit
  const detail = (await api('gestion', 'GET', `/ordres/${justifie.id}`)).data
  const portail = { reference: detail.reference_semo, matricule: detail.agent.matricule }
  const acces = await api('portail', 'POST', '/portail/acces', { reference_semo: portail.reference, matricule: portail.matricule })
  const formulaire = new FormData()
  const png = await imageAttestation(navigateur, portail.reference, `${detail.agent.nom} ${detail.agent.prenoms}`)
  formulaire.append('fichiers[]', new Blob([png], { type: 'image/png' }), 'attestation-v-semo.png')
  formulaire.append('reference', 'PDM-2026-000142')
  formulaire.append('lieu', 'Bohicon')
  formulaire.append('certification', '1')
  const depot = await fetch(`${API}/api/portail/preuves`, {
    method: 'POST', body: formulaire,
    headers: { Accept: 'application/json', 'X-Jeton-Preuve': acces.data.jeton },
  })
  if (!depot.ok) throw new Error(`POST /portail/preuves → ${depot.status} ${await depot.text()}`)
  const preuve = (await api('finance', 'GET', '/preuves?per_page=5')).data[0]

  const agent = (await api('superadmin', 'GET', '/agents?per_page=5')).data[0]
  const audit = (await api('superadmin', 'GET', '/audit?per_page=5')).data[0]
  const lecteur = (await api('superadmin', 'GET', '/admin/users?search=lecteur')).data[0]
  return { demo: demo.id, om: reduit.id, agent: agent.id, audit: audit.id, user: lecteur.id, preuve: preuve.id, portail }
}

/** Écran de génération : sélectionne la mission de démonstration pour afficher l'aperçu et le lot. */
async function choisirMission(page) {
  await page.getByRole('button', { name: /Rechercher une mission/ }).click()
  await page.getByPlaceholder(/Rechercher une mission/).fill('Essai')
  await page.getByRole('listbox').getByRole('option').first().click()
  await page.waitForLoadState('networkidle')
}

/** Portail public : l'agent s'identifie (référence de l'OM + matricule) et voit le suivi de son reliquat. */
function identifierAgent(portail) {
  return async (page) => {
    await page.fill('#ref-om', portail.reference)
    await page.fill('#matricule', portail.matricule)
    await page.locator('form button[type=submit]').first().click()
    await page.waitForLoadState('networkidle')
  }
}

/** Écrans capturés : [fichier, route, compte, action facultative avant la capture]. */
function ecrans(ids) {
  return [
    ['01_login', '/login', null],
    ['02_mot_de_passe_oublie', '/mot-de-passe-oublie', null],
    ['03_reinitialisation_mdp', '/reinitialiser/demo?email=agent%40anatt.bj', null],
    ['04_dashboard', '/', 'superadmin'],
    ['05_personnel_liste', '/agents', 'gestion'],
    ['06_formulaire_personnel', '/agents/nouveau', 'gestion'],
    ['07_detail_personnel', `/agents/${ids.agent}`, 'gestion'],
    ['08_modification_personnel', `/agents/${ids.agent}/modifier`, 'gestion'],
    ['09_import_personnel', '/agents/import', 'gestion'],
    ['11_liste_ordres_mission', '/ordres', 'gestion'],
    ['12_om_creation', '/ordres/nouveau', 'gestion'],
    ['15_detail_om', `/ordres/${ids.om}`, 'gestion'],
    ['17_etat_paiement', `/missions/${ids.demo}/etat`, 'controle'],
    ['18_file_etats', '/etats', 'controle'],
    ['19_generation_mtn', '/paiements/mtn', 'finance', choisirMission],
    ['20_lots_paiement', '/paiements', 'finance'],
    ['22_reconciliation', '/paiements/reconciliation', 'finance'],
    ['23_consultation_baremes', '/taux', 'superadmin'],
    ['24_modification_baremes', '/taux/configurer', 'superadmin'],
    ['25_rapports', '/rapports', 'superadmin'],
    ['26_rapport_mensuel', '/rapports/mensuel', 'superadmin'],
    ['27_rapport_personnel', '/rapports/agents', 'superadmin'],
    ['28_export_rapports', '/rapports/export', 'superadmin'],
    ['29_journal_audit', '/audit', 'superadmin'],
    ['30_detail_action_audit', `/audit/${ids.audit}`, 'superadmin'],
    ['31_gestion_utilisateurs', '/admin/utilisateurs', 'superadmin'],
    ['32_formulaire_utilisateur', '/admin/utilisateurs/nouveau', 'superadmin'],
    ['33_gestion_roles', '/admin/roles', 'superadmin'],
    ['34_parametres', '/admin/parametres', 'superadmin'],
    ['35_profil_utilisateur', '/mon-profil', 'gestion'],
    ['38_page_404', '/page-inexistante', 'gestion'],
    ['39_page_403', '/403', 'gestion'],
    ['40_page_500', '/500', 'gestion'],
    ['41_page_maintenance', '/maintenance', null],
    // Écrans sans maquette d'origine
    ['42_missions', '/missions', 'gestion'],
    ['43_pdf_om', `/ordres/${ids.om}/pdf`, 'gestion'],
    ['44_historique_om', `/ordres/${ids.om}/historique`, 'gestion'],
    ['45_paiements_statuts', '/paiements/statuts', 'finance'],
    ['46_paiements_historique', '/paiements/historique', 'finance'],
    ['47_regularisations', '/paiements/regularisations', 'finance'],
    ['48_rapport_trop_percus', '/rapports/trop-percus', 'superadmin'],
    ['49_permissions_utilisateur', `/admin/utilisateurs/${ids.user}/permissions`, 'superadmin'],
    ['50_signatures', '/admin/signatures', 'superadmin'],
    ['51_config_email', '/admin/email', 'superadmin'],
    ['52_sauvegardes', '/admin/sauvegardes', 'superadmin'],
    ['53_moov', '/paiements/moov', 'finance', choisirMission],
    ['54_portail_preuve', '/preuve', null, identifierAgent(ids.portail)],
    ['55_preuves_liste', '/preuves', 'finance'],
    ['56_preuve_verification', `/preuves/${ids.preuve}`, 'finance'],
  ]
}

/** Vue mobile (téléphone de 390 px, écran tactile), capturée en plus de la vue bureau (1440 px). */
const MOBILE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }

/** Contexte de navigation, connecté au compte s'il y en a un (jeton posé avant le chargement du SPA). */
async function nouveauContexte(navigateur, compte, mobile = false) {
  const contexte = await navigateur.newContext({
    ...(mobile ? MOBILE : { viewport: { width: 1440, height: 900 } }),
    locale: 'fr-FR',
    timezoneId: 'Africa/Porto-Novo',
  })
  if (compte) {
    await contexte.addInitScript((jeton) => localStorage.setItem('auth_token', jeton), jetons[compte])
  }
  return contexte
}

/** Ouvre l'écran, joue l'action éventuelle, capture la page entière ; renvoie l'URL finale. */
async function capturer(navigateur, fichier, route, compte, action, mobile) {
  const attendre = (ms) => new Promise((ok) => setTimeout(ok, ms))
  // Écran servi en erreur : limite de 60 requêtes/min par compte. Un 429 au rechargement déconnecte
  // le SPA (qui révoque le jeton) ou l'envoie sur /500 : nouvel essai après la minute, avec un
  // nouveau jeton. Sans ce contrôle, la galerie montrait l'écran d'erreur à la place de l'écran.
  for (let essai = 1; ; essai++) {
    const contexte = await nouveauContexte(navigateur, compte, mobile)
    const page = await contexte.newPage()
    await page.goto(APP + route, { waitUntil: 'networkidle' })
    const perdu = (compte && page.url().includes('/login')) || (route !== '/500' && page.url().includes('/500'))
    if (perdu) {
      await contexte.close()
      if (essai === 3) throw new Error(`${fichier} : écran servi en erreur trois fois (${page.url()})`)
      await attendre(61000)
      if (compte) await connecter(compte)
      continue
    }
    if (action) await action(page)
    await page.waitForTimeout(1200) // animations d'entrée (fadeUp) et graphiques
    // Polices Google (Sora, DM Sans) : sans elles, la capture montre la police de repli.
    const polices = await page.evaluate(async () => {
      await Promise.all([document.fonts.load('700 16px Sora'), document.fonts.load('400 16px "DM Sans"')])
      await document.fonts.ready
      const chargee = (nom) => [...document.fonts].some((f) => f.family.includes(nom) && f.status === 'loaded')
      return chargee('Sora') && chargee('DM Sans')
    })
    if (!polices) throw new Error(`${fichier} : polices Sora / DM Sans non chargées`)
    const cible = path.join(SORTIE, mobile ? 'mobile' : '', `${fichier}.jpg`)
    await page.screenshot({ path: cible, type: 'jpeg', quality: mobile ? 70 : 80, fullPage: true })
    const url = page.url().replace(APP, '')
    await contexte.close()
    return url
  }
}

async function main() {
  fs.mkdirSync(path.join(SORTIE, 'mobile'), { recursive: true })
  // LANG / LANGUAGE : sans eux, le Chromium sans écran ignore --lang pour les champs date (« mm/dd/yyyy »).
  const navigateur = await chromium.launch({
    executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE, // Chromium déjà installé (facultatif)
    args: ['--lang=fr-FR'],
    env: { ...process.env, LANG: 'fr_FR.UTF-8', LANGUAGE: 'fr' },
  })
  const ids = await preparer(navigateur)
  const index = []

  for (const [fichier, route, compte, action] of ecrans(ids)) {
    const url = await capturer(navigateur, fichier, route, compte, action, false)
    await capturer(navigateur, fichier, route, compte, action, true)
    index.push({ fichier, route, compte: compte ? COMPTES[compte][0] : (fichier.includes('portail') ? 'portail' : null), url, mobile: `mobile/${fichier}.jpg` })
    console.log(`✓ ${fichier}  ${route}`)
  }

  await navigateur.close()
  fs.writeFileSync(path.join(SORTIE, 'ecrans.json'), JSON.stringify({ capture_le: new Date().toISOString(), ecrans: index }, null, 2) + '\n')
}

main().catch((e) => { console.error(e); process.exit(1) })
