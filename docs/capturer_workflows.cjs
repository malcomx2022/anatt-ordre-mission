/*
 * Captures PAS À PAS des workflows de l'application, pour le guide utilisateur par profil
 * (docs/Guide-Utilisateur-Workflows-ANaTT.docx, produit par docs/generer_guide_workflows.py).
 *
 * À la différence de capturer_ecrans.cjs (une capture par écran), ce script JOUE le parcours
 * réel d'une mission dans l'interface, profil par profil : retranscription par le gestionnaire,
 * contrôle, visa DAF, validation DG, génération et confirmation des fichiers MTN / Moov, dépôt
 * des preuves par l'agent sur le portail, état des reliquats, amendement en trop-perçu,
 * régularisation, puis l'administration. Chaque capture est annotée : les zones sur lesquelles
 * l'utilisateur agit sont encadrées et numérotées (repères rouges), dans l'ordre des étapes.
 *
 * Prérequis : base fraîchement seedée (le scénario n'est pas rejouable tel quel) :
 *   cd backend && php artisan migrate:fresh --seed && php artisan db:seed --class=DemoCircuitSeeder
 *   php artisan serve                                   # http://localhost:8000
 *   cd frontend && VITE_API_URL=http://localhost:8000 npx vite build && npx vite preview --port 5173
 * Les captures enchaînent beaucoup d'appels : en local, CACHE_STORE=array lève les limites de débit.
 *
 * Usage : node docs/capturer_workflows.cjs  → docs/ecrans/workflows/*.jpg + index.json
 */
const fs = require('fs')
const path = require('path')
const { chromium } = require('playwright')

const API = process.env.API_URL || 'http://localhost:8000'
const APP = process.env.APP_URL || 'http://localhost:5173'
const SORTIE = path.join(__dirname, 'ecrans', 'workflows')
const DEMO = 'CircuitTest2026!'

const COMPTES = {
  superadmin: ['superadmin@anatt.bj', 'password'],
  admin: ['admin@anatt.bj', 'password'],
  gestion: ['gestion@anatt.bj', 'password'],
  finance: ['finance@anatt.bj', 'password'],
  controle: ['demo.controleur@anatt.bj', DEMO],
  daf: ['demo.daf@anatt.bj', DEMO],
  dg: ['demo.dg@anatt.bj', DEMO],
  lecteur: ['lecteur@anatt.bj', 'password'],
}

const jetons = {}
const index = []
const echecs = []
let navigateur

// ─────────────────────────────────────────────────────────────── API
async function api(compte, methode, chemin, corps, entetes = {}) {
  const rep = await fetch(`${API}/api${chemin}`, {
    method: methode,
    headers: {
      Accept: 'application/json',
      ...(corps instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(jetons[compte] ? { Authorization: `Bearer ${jetons[compte]}` } : {}),
      ...entetes,
    },
    body: corps ? (corps instanceof FormData ? corps : JSON.stringify(corps)) : undefined,
  })
  const type = rep.headers.get('content-type') || ''
  const donnees = type.includes('json') ? await rep.json() : null
  if (!rep.ok) throw new Error(`${methode} ${chemin} → ${rep.status} ${JSON.stringify(donnees)}`)
  return donnees
}

async function connecter(compte, email, password) {
  ;[email, password] = email ? [email, password] : COMPTES[compte]
  const r = await api(null, 'POST', '/auth/login', { email, password })
  jetons[compte] = r.data.token
  return r.data
}

// ─────────────────────────────────────────────────────────────── Navigateur
const pages = {}

/** Page connectée au compte (contexte réutilisé), ou anonyme si compte = null. */
async function page(compte) {
  const cle = compte ?? '_anonyme'
  if (pages[cle]) return pages[cle]
  const contexte = await navigateur.newContext({
    viewport: { width: 1440, height: 900 }, locale: 'fr-FR', timezoneId: 'Africa/Porto-Novo',
    acceptDownloads: true,
  })
  if (compte && jetons[compte]) await contexte.addInitScript((j) => localStorage.setItem('auth_token', j), jetons[compte])
  const p = await contexte.newPage()
  p.on('dialog', (d) => d.accept())
  pages[cle] = p
  return p
}

async function aller(p, route) {
  await p.goto(APP + route, { waitUntil: 'networkidle' })
  await p.waitForTimeout(700)
}

async function calme(p, ms = 900) {
  await p.waitForLoadState('networkidle').catch(() => {})
  await p.waitForTimeout(ms)
}

/** Encadre et numérote les éléments sur lesquels l'utilisateur agit. */
async function marquer(p, cibles) {
  let n = 0
  for (const cible of cibles) {
    n += 1
    const loc = cible.first()
    try {
      await loc.waitFor({ state: 'visible', timeout: 4000 })
      await loc.evaluate((el, num) => {
        const r = el.getBoundingClientRect()
        const cadre = document.createElement('div')
        cadre.className = 'guide-repere'
        const fixe = getComputedStyle(el).position === 'fixed' || !!el.closest('[role="dialog"], .fixed')
        Object.assign(cadre.style, {
          position: fixe ? 'fixed' : 'absolute',
          left: `${r.left + (fixe ? 0 : window.scrollX) - 5}px`,
          top: `${r.top + (fixe ? 0 : window.scrollY) - 5}px`,
          width: `${r.width + 10}px`, height: `${r.height + 10}px`,
          border: '3px solid #CE1126', borderRadius: '10px', zIndex: 2147483647, pointerEvents: 'none',
          boxShadow: '0 0 0 4px rgba(206,17,38,.18)',
        })
        const pastille = document.createElement('div')
        pastille.textContent = String(num)
        Object.assign(pastille.style, {
          position: 'absolute', left: '-15px', top: '-15px', width: '26px', height: '26px',
          borderRadius: '50%', background: '#CE1126', color: '#fff', font: '700 14px Sora, Arial, sans-serif',
          display: 'flex', alignItems: 'center', justifyContent: 'center', border: '2px solid #fff',
        })
        cadre.appendChild(pastille)
        document.body.appendChild(cadre)
      }, n)
    } catch (e) {
      console.warn(`   repère ${n} introuvable : ${e.message.split('\n')[0]}`)
    }
  }
}

/** Capture (pleine page, hauteur plafonnée) ou écran visible seulement (fenêtres modales). */
async function capturer(p, id, titre, { marques = [], pleine = true, hauteurMax = 2000 } = {}) {
  await calme(p, 600)
  await p.evaluate(async () => {
    await Promise.all([document.fonts.load('700 16px Sora'), document.fonts.load('400 16px "DM Sans"')]).catch(() => {})
    await document.fonts.ready
  })
  const cible = path.join(SORTIE, `${id}.jpg`)
  if (pleine) {
    // Fenêtre agrandie à la hauteur de la page : la barre latérale (fixe) couvre toute la capture.
    await p.evaluate(() => window.scrollTo(0, 0))
    const h = await p.evaluate(() => document.documentElement.scrollHeight)
    await p.setViewportSize({ width: 1440, height: Math.max(900, Math.min(h, hauteurMax)) })
    await p.waitForTimeout(400)
  }
  await marquer(p, marques)
  await p.screenshot({ path: cible, type: 'jpeg', quality: 82 })
  await p.evaluate(() => document.querySelectorAll('.guide-repere').forEach((e) => e.remove()))
  if (pleine) await p.setViewportSize({ width: 1440, height: 900 })
  index.push({ id, titre, url: p.url().replace(APP, ''), reperes: marques.length })
  console.log(`✓ ${id}  ${titre}`)
}

/** Exécute une étape ; un échec est consigné sans interrompre le scénario. */
async function etape(nom, fn) {
  try {
    await fn()
  } catch (e) {
    echecs.push(`${nom} : ${e.message.split('\n')[0]}`)
    console.error(`✗ ${nom} : ${e.message.split('\n').slice(0, 3).join(' | ')}`)
  }
}

const bouton = (p, nom) => p.getByRole('button', { name: nom })

/** Attestation de mission fictive, rendue en PNG pour le dépôt sur le portail. */
async function imageAttestation(reference, beneficiaire, lieu) {
  const pg = await navigateur.newPage({ viewport: { width: 620, height: 820 } })
  await pg.setContent(`<body style="margin:0;font:15px/1.6 Georgia,serif;color:#111;background:#fff">
    <div style="height:6px;background:linear-gradient(90deg,#1D9E4F 33%,#D4A843 33% 66%,#CE1126 66%)"></div>
    <div style="padding:48px 56px">
      <div style="font:700 13px Arial;letter-spacing:.08em;color:#14713A">RÉPUBLIQUE DU BÉNIN — SEMO</div>
      <h1 style="font:700 26px Arial;margin:28px 0 6px">Attestation de mission</h1>
      <div style="color:#555">Référence PDM-2026-000318</div>
      <p style="margin-top:36px">Nous attestons que <b>${beneficiaire}</b>, titulaire de l'ordre de mission
      n° <b>${reference}</b>, a effectivement accompli la mission qui lui a été confiée à ${lieu}.</p>
      <p>Fait à ${lieu}, le 16/12/2026.</p>
      <div style="margin-top:80px;text-align:right">Le chef de service<br><i style="font-size:22px">signé</i></div>
    </div></body>`)
  const fichier = path.join(SORTIE, '..', '..', `.attestation-${reference}.png`)
  await pg.screenshot({ path: fichier, type: 'png' })
  await pg.close()
  return fichier
}

// ─────────────────────────────────────────────────────────────── Scénario
const MISSION = {
  objet: 'Contrôle des auto-écoles du Nord',
  destination: 'Natitingou',
  depart: '2026-12-14',
  retour: '2026-12-16',
  imputation: '62.3.1 — Missions intérieures',
}
const ctx = {}

async function premiersPas() {
  const p = await page(null)
  await etape('connexion', async () => {
    await aller(p, '/login')
    await capturer(p, 'c01_connexion_vide', 'Écran de connexion')
    await p.getByPlaceholder('votre.email@anatt.bj').fill('gestion@anatt.bj')
    await p.locator('input[type="password"]').fill('password')
    await capturer(p, 'c02_connexion_saisie', 'Saisie des identifiants', {
      marques: [p.getByPlaceholder('votre.email@anatt.bj'), p.locator('input[type="password"]'), bouton(p, /Se connecter/)],
    })
  })
  await etape('mot de passe oublié', async () => {
    await aller(p, '/mot-de-passe-oublie')
    await p.locator('input[type="email"]').fill('gestion@anatt.bj')
    await capturer(p, 'c03_mot_de_passe_oublie', 'Demande de réinitialisation du mot de passe', {
      marques: [p.locator('input[type="email"]'), p.locator('form button[type="submit"]')],
    })
  })
}

async function gestionnaireAgents() {
  const p = await page('gestion')
  await etape('agents liste', async () => {
    await aller(p, '/agents')
    await capturer(p, 'g01_agents_liste', 'Référentiel des agents', {
      marques: [p.getByPlaceholder(/Rechercher/).first(), p.getByRole('link', { name: /Nouvel agent|Ajouter/ }).or(bouton(p, /Nouvel agent|Ajouter/)), p.getByRole('link', { name: /Import/ }).or(bouton(p, /Import/))],
    })
  })
  await etape('agent création', async () => {
    await aller(p, '/agents/nouveau')
    const champ = (libelle) => p.locator('label', { hasText: libelle }).locator('xpath=following-sibling::*[1]')
    await champ('Nom').first().fill('BIO')
    await champ('Prénoms').fill('Moussa')
    await champ('Matricule').fill('ANT-1009')
    await champ('Grade').fill('Conducteur principal')
    await champ('Indice').fill('520')
    await p.locator('input[type="tel"], input[placeholder*="01"]').first().fill('0196457812').catch(async () => {
      await champ('Téléphone').fill('0196457812')
    })
    await p.waitForTimeout(400)
    await capturer(p, 'g02_agent_creation', 'Création d’un agent', {
      marques: [champ('Indice'), p.locator('input[type="tel"], input[placeholder*="01"]').first(), bouton(p, /Créer l'agent/)],
    })
    await bouton(p, /Créer l'agent/).click()
    await calme(p, 1200)
    await capturer(p, 'g03_agent_fiche', 'Fiche de l’agent créé')
  })
  await etape('agents import', async () => {
    await aller(p, '/agents/import')
    await capturer(p, 'g04_agents_import', 'Import d’agents par fichier CSV / Excel')
  })
}

async function choisirAgent(p, carte, nom) {
  await carte.getByRole('button', { name: /Nom, matricule ou IFU/ }).click()
  await p.getByPlaceholder('Nom, matricule ou IFU…').fill(nom)
  await p.waitForTimeout(900)
  await p.getByRole('listbox').getByRole('option').first().click()
  await p.waitForTimeout(500)
}

async function gestionnaireRetranscription() {
  const p = await page('gestion')
  await etape('retranscription', async () => {
    await aller(p, '/ordres/nouveau')
    const champ = (libelle) => p.locator('label', { hasText: libelle }).locator('xpath=following-sibling::*[1]')
    await champ('Objet').fill(MISSION.objet)
    await champ('Destination').fill(MISSION.destination)
    await champ('Date de départ').fill(MISSION.depart)
    await champ('Date de retour').fill(MISSION.retour)
    await champ('Imputation').fill(MISSION.imputation)
    await champ('Observations').fill('OM SEMO reçus le 10/12/2026 — 2 participants et 1 conducteur.')
    await capturer(p, 'g05_wizard_etape1', 'Retranscription — étape 1 : contexte de la mission', {
      marques: [champ('Objet'), champ('Zone'), champ('Date de départ'), champ('Date de retour'), bouton(p, /Suivant/)],
    })
    await bouton(p, /Suivant/).click()
    await p.waitForTimeout(600)

    // Trois bénéficiaires : deux participants et le conducteur (CAV).
    const beneficiaires = [
      ['GANDONOU', '0541409101', 'PARTICIPANT'],
      ['TOSSOU', '0541409102', 'PARTICIPANT'],
      ['BIO', '0541409103', 'CAV'],
    ]
    for (let i = 0; i < beneficiaires.length; i++) {
      if ((await p.getByPlaceholder('ex. 0541405636').count()) <= i) await bouton(p, /Ajouter un bénéficiaire/).click()
      await p.waitForTimeout(300)
    }
    for (let i = 0; i < beneficiaires.length; i++) {
      const [nom, ref, role] = beneficiaires[i]
      const refChamp = p.getByPlaceholder('ex. 0541405636').nth(i)
      const carte = refChamp.locator('xpath=ancestor::div[.//select][2]')
      if (i === 0) {
        await carte.getByRole('button', { name: /Nom, matricule ou IFU/ }).click()
        await p.getByPlaceholder('Nom, matricule ou IFU…').fill(nom)
        await p.waitForTimeout(1000)
        await capturer(p, 'g06_wizard_recherche_agent', 'Recherche d’un agent dans le référentiel', {
          pleine: false, marques: [p.getByPlaceholder('Nom, matricule ou IFU…'), p.getByRole('listbox').getByRole('option').first()],
        })
        await p.getByRole('listbox').getByRole('option').first().click()
        await p.waitForTimeout(500)
      } else {
        await choisirAgent(p, carte, nom)
      }
      await refChamp.fill(ref)
      const selectRole = carte.locator('select').first()
      await selectRole.selectOption(role)
      const selectType = carte.locator('label', { hasText: 'Type de prise en charge' }).locator('xpath=following-sibling::*[1]')
      if (await selectType.count()) await selectType.selectOption('JOURNEE_COMPLETE').catch(() => {})
    }
    await p.waitForTimeout(800)
    await capturer(p, 'g07_wizard_etape2', 'Retranscription — étape 2 : bénéficiaires et per diem en temps réel', {
      hauteurMax: 2600,
      marques: [bouton(p, /Ajouter un bénéficiaire/), p.getByRole('button', { name: /Nom, matricule ou IFU|GANDONOU/ }).first(), p.getByPlaceholder('ex. 0541405636').first(), bouton(p, /Suivant/)],
    })
    await bouton(p, /Suivant/).click()
    await p.waitForTimeout(700)
    await capturer(p, 'g08_wizard_etape3', 'Retranscription — étape 3 : récapitulatif avant enregistrement', {
      marques: [p.locator('tfoot'), bouton(p, /Enregistrer la mission/)],
    })
    await bouton(p, /Enregistrer la mission/).click()
    await calme(p, 1500)
    await capturer(p, 'g09_wizard_succes', 'Mission enregistrée', { pleine: false })
    await p.locator('div.fixed.inset-0').getByRole('button').last().click().catch(() => {})
    await calme(p)
  })

  const missions = (await api('gestion', 'GET', '/missions?per_page=100')).data
  const m = missions.find((x) => x.objet === MISSION.objet)
  if (!m) throw new Error('mission du scénario introuvable : la retranscription a échoué')
  ctx.mission = m.id
  const ordres = (await api('gestion', 'GET', `/ordres?per_page=100`)).data.filter((o) => (o.mission_id ?? o.mission?.id) === m.id)
  for (const o of ordres) {
    const d = (await api('gestion', 'GET', `/ordres/${o.id}`)).data
    ctx[d.agent.nom] = { id: d.id, ref: d.reference_semo, matricule: d.agent.matricule, nom: `${d.agent.nom} ${d.agent.prenoms}` }
  }

  await etape('missions liste', async () => {
    await aller(p, '/missions')
    await capturer(p, 'g10_missions_liste', 'Liste des missions et avancement des deux états', {
      marques: [p.getByRole('row', { name: new RegExp(MISSION.objet) }).or(p.getByText(MISSION.objet)).first()],
    })
  })
  await etape('ordres liste', async () => {
    await aller(p, '/ordres')
    await capturer(p, 'g11_ordres_liste', 'Liste des ordres de mission (filtres statut, zone, opérateur)')
  })
  await etape('ordre fiche', async () => {
    await aller(p, `/ordres/${ctx.GANDONOU.id}`)
    await capturer(p, 'g12_ordre_fiche', 'Fiche d’un ordre de mission retranscrit (statut Importé)', { hauteurMax: 2400 })
  })
  await etape('récapitulatif avances', async () => {
    await aller(p, `/missions/${ctx.mission}/etat`)
    await capturer(p, 'g13_etat_sans_recap', 'État des avances : aucun récapitulatif encore établi', {
      marques: [bouton(p, /Établir le récapitulatif/)],
    })
    await bouton(p, /Établir le récapitulatif/).click()
    await calme(p, 1400)
    await capturer(p, 'g14_etat_brouillon', 'État des avances établi en brouillon', {
      hauteurMax: 2600, marques: [bouton(p, /Télécharger le brouillon/)],
    })
  })
}

async function circuitAvances() {
  const pc = await page('controle')
  await etape('controleur', async () => {
    await aller(pc, '/etats')
    await capturer(pc, 'k01_file_etats', 'File de travail des états de paiement', {
      marques: [pc.getByRole('row', { name: new RegExp(MISSION.objet) }).or(pc.getByText(MISSION.objet)).first()],
    })
    await aller(pc, `/missions/${ctx.mission}/etat`)
    await pc.getByPlaceholder('0069/ANaTT/DAF/C-SFC').fill('0142/ANaTT/DAF/C-SFC')
    await capturer(pc, 'k02_etat_a_controler', 'État à contrôler : numéro de registre et contrôle', {
      hauteurMax: 2600,
      marques: [pc.getByPlaceholder('0069/ANaTT/DAF/C-SFC'), bouton(pc, /^Enregistrer$/), bouton(pc, /^Contrôler$/), bouton(pc, /^Rejeter$/)],
    })
    await bouton(pc, /^Enregistrer$/).click()
    await calme(pc)
    await bouton(pc, /^Contrôler$/).click()
    await calme(pc, 1400)
    await capturer(pc, 'k03_etat_controle', 'État contrôlé : en attente du visa DAF', { pleine: false })
  })

  // Exemple de rejet motivé, sur une autre mission (récapitulatif établi par le gestionnaire).
  await etape('rejet', async () => {
    const autre = 1
    await api('gestion', 'POST', `/missions/${autre}/etat/recapituler`, { tranche: 'AVANCE' })
    ctx.missionRejet = autre
    await aller(pc, `/missions/${autre}/etat`)
    await bouton(pc, /^Rejeter$/).click()
    await pc.getByPlaceholder('Motif du rejet (10 caractères minimum)').fill('Imputation budgétaire absente : à compléter avant contrôle.')
    await capturer(pc, 'k04_rejet_modale', 'Rejet motivé d’un état de paiement', {
      pleine: false, marques: [pc.getByPlaceholder('Motif du rejet (10 caractères minimum)'), bouton(pc, /Confirmer le rejet/)],
    })
    await bouton(pc, /Confirmer le rejet/).click()
    await calme(pc, 1200)
    const pg = await page('gestion')
    await aller(pg, `/missions/${autre}/etat`)
    await capturer(pg, 'g15_etat_rejete', 'État rejeté, vu par le gestionnaire : refaire le récapitulatif', {
      hauteurMax: 1600, marques: [bouton(pg, /Refaire le récapitulatif/)],
    })
  })

  const pd = await page('daf')
  await etape('daf', async () => {
    await aller(pd, `/missions/${ctx.mission}/etat`)
    await capturer(pd, 'd01_etat_a_viser', 'État contrôlé, prêt pour le visa du DAF', {
      hauteurMax: 2600, marques: [bouton(pd, /Apposer le visa DAF/), bouton(pd, /^Rejeter$/)],
    })
    await bouton(pd, /Apposer le visa DAF/).click()
    await calme(pd, 1400)
    await capturer(pd, 'd02_etat_vise', 'Visa du DAF apposé : en attente de la validation du DG', { pleine: false })
  })

  const pdg = await page('dg')
  await etape('dg', async () => {
    await aller(pdg, `/missions/${ctx.mission}/etat`)
    const valider = pdg.locator('[data-test="valider-definitivement"]')
    await capturer(pdg, 'dg01_etat_a_valider', 'État visé, prêt pour la validation finale du DG', {
      hauteurMax: 2600, marques: [valider, bouton(pdg, /^Rejeter$/)],
    })
    await valider.click()
    await pdg.waitForTimeout(500)
    await capturer(pdg, 'dg02_validation_modale', 'Confirmation de la validation définitive', {
      pleine: false, marques: [pdg.locator('[data-test="valider-definitivement-ok"]')],
    })
    await pdg.locator('[data-test="valider-definitivement-ok"]').click()
    await calme(pdg, 1600)
    await capturer(pdg, 'dg03_etat_valide', 'État des avances validé : paiement de l’avance ouvert', {
      hauteurMax: 2800, marques: [bouton(pdg, /Télécharger l’état/)],
    })
  })
}

async function choisirMission(p, cle = 'auto-écoles') {
  await bouton(p, /Rechercher une mission/).click()
  await p.getByPlaceholder(/Rechercher une mission/).fill(cle)
  await p.waitForTimeout(900)
  await p.getByRole('listbox').getByRole('option').first().click()
  await calme(p, 1000)
}

async function paiementsAvance() {
  const p = await page('finance')
  await etape('mtn avance', async () => {
    await aller(p, '/paiements/mtn')
    await capturer(p, 'f01_mtn_vide', 'Génération MTN : choix de la mission et de la tranche', {
      marques: [bouton(p, /Rechercher une mission/), p.locator('select').first()],
    })
    await choisirMission(p)
    await capturer(p, 'f02_mtn_apercu', 'Aperçu des bénéficiaires éligibles avant génération', {
      hauteurMax: 2400, marques: [bouton(p, /Générer le fichier/)],
    })
    await bouton(p, /Générer le fichier/).click()
    await calme(p, 1800)
    await capturer(p, 'f03_mtn_genere', 'Fichier MTN généré (.txt) : lot en attente de dépôt', {
      hauteurMax: 2400, marques: [bouton(p, /Marquer en erreur/), bouton(p, 'Confirmer le paiement')],
    })
    await bouton(p, 'Confirmer le paiement').click()
    await p.waitForTimeout(500)
    await capturer(p, 'f04_confirmation_modale', 'Confirmation manuelle après dépôt réussi sur la plateforme', {
      pleine: false, marques: [p.locator('[data-test="confirmer-paiement-ok"]')],
    })
    await p.locator('[data-test="confirmer-paiement-ok"]').click()
    await calme(p, 1500)
    await capturer(p, 'f05_mtn_confirme', 'Lot MTN confirmé', { hauteurMax: 2400 })
  })
  await etape('moov avance', async () => {
    await aller(p, '/paiements/moov')
    await choisirMission(p)
    await bouton(p, /[ée]n[ée]rer le fichier/).click()
    await calme(p, 1800)
    await bouton(p, /Marquer en erreur/).click()
    await calme(p, 1400)
    await capturer(p, 'f06_moov_erreur', 'Lot Moov marqué en erreur (dépôt échoué) : régénération possible', {
      hauteurMax: 2400, marques: [bouton(p, /[ée]n[ée]rer le fichier/)],
    })
    await bouton(p, /[ée]n[ée]rer le fichier/).click()
    await calme(p, 1800)
    await bouton(p, 'Confirmer le paiement').click()
    await p.locator('[data-test="confirmer-paiement-ok"]').click()
    await calme(p, 1400)
  })
  await etape('lots', async () => {
    await aller(p, '/paiements')
    await capturer(p, 'f07_lots', 'Liste des lots de paiement et re-téléchargement des fichiers', { hauteurMax: 1500 })
  })
}

async function amendement() {
  const p = await page('gestion')
  await etape('amendement', async () => {
    await aller(p, `/ordres/${ctx.TOSSOU.id}`)
    await bouton(p, /Amender/).click()
    await p.waitForTimeout(500)
    const dlg = p.locator('div.fixed.inset-0').filter({ hasText: 'Amender l’ordre de mission' })
    await dlg.locator('input[type="number"]').first().fill('1')
    await dlg.locator('textarea').fill('Retour anticipé de l’agent le 14/12 au soir, constaté par la direction (avenant n° 1).')
    await capturer(p, 'g16_amendement_modale', 'Amendement d’un OM après paiement de l’avance', {
      pleine: false, marques: [dlg.locator('input[type="number"]').first(), dlg.locator('textarea'), bouton(p, /Enregistrer l’amendement/)],
    })
    await bouton(p, /Enregistrer l’amendement/).click()
    await calme(p, 1500)
    await capturer(p, 'g17_ordre_amende', 'OM amendé : reliquat négatif (trop-perçu à recouvrer)', { hauteurMax: 2800 })
  })
}

async function preuves() {
  const p = await page(null)
  await etape('portail', async () => {
    await aller(p, '/preuve')
    await p.fill('#ref-om', ctx.GANDONOU.ref)
    await p.fill('#matricule', ctx.GANDONOU.matricule)
    await capturer(p, 'p01_portail_identification', 'Portail public : identification de l’agent', {
      marques: [p.locator('#ref-om'), p.locator('#matricule'), p.locator('form button[type=submit]')],
    })
    await p.locator('form button[type=submit]').first().click()
    await calme(p, 1200)
    await capturer(p, 'p02_portail_ordre', 'Portail : l’ordre de mission de l’agent et le suivi de son reliquat', { hauteurMax: 2600 })
    const fichier = await imageAttestation(ctx.GANDONOU.ref, ctx.GANDONOU.nom, 'Natitingou')
    await p.locator('input[type="file"]').setInputFiles(fichier)
    await p.fill('#ref-preuve', 'PDM-2026-000318')
    await p.fill('#date-real', '2026-12-16')
    await p.fill('#lieu', 'Natitingou')
    await p.locator('input[type="checkbox"]').check()
    await capturer(p, 'p03_portail_depot', 'Portail : dépôt d’une preuve (fichier, référence, date, lieu, certification)', {
      hauteurMax: 2600,
      marques: [p.getByText(/attestation-0541/).first(), p.locator('#ref-preuve'), p.locator('input[type="checkbox"]'), p.getByRole('button', { name: /Envoyer|Déposer/ }).last()],
    })
    await p.getByRole('button', { name: /Envoyer|Déposer/ }).last().click()
    await calme(p, 1500)
    await capturer(p, 'p04_portail_depose', 'Portail : preuve déposée, en attente de vérification', { hauteurMax: 2600 })
  })
  // Le conducteur dépose une pièce qui sera refusée (exemple de refus).
  await etape('portail CAV', async () => {
    const acces = await api(null, 'POST', '/portail/acces', { reference_semo: ctx.BIO.ref, matricule: ctx.BIO.matricule })
    const f = new FormData()
    const png = fs.readFileSync(await imageAttestation('0541405645', ctx.BIO.nom, 'Abomey'))
    f.append('fichiers[]', new Blob([png], { type: 'image/png' }), 'photo-attestation.png')
    f.append('certification', '1')
    await api(null, 'POST', '/portail/preuves', f, { 'X-Jeton-Preuve': acces.data.jeton })
  })

  const pf = await page('finance')
  await etape('vérification', async () => {
    await aller(pf, '/preuves')
    await capturer(pf, 'f08_preuves_file', 'File de vérification des preuves de mission')
    const liste = (await api('finance', 'GET', '/preuves?per_page=20')).data
    const pG = liste.find((x) => JSON.stringify(x).includes(ctx.GANDONOU.ref))
    const pB = liste.find((x) => JSON.stringify(x).includes(ctx.BIO.ref))
    await aller(pf, `/preuves/${pG.id}`)
    await capturer(pf, 'f09_preuve_verification', 'Vérification d’une preuve : aperçu, contrôles automatiques, décision', {
      hauteurMax: 2400, marques: [pf.locator('#v-ref'), pf.locator('#v-date'), bouton(pf, /^Accepter$/), bouton(pf, /^Refuser$/)],
    })
    await bouton(pf, /^Accepter$/).click()
    await calme(pf, 1400)
    await capturer(pf, 'f10_preuve_acceptee', 'Preuve acceptée : l’écran enchaîne sur la preuve suivante de la file', { pleine: false })
    await aller(pf, `/preuves/${pB.id}`)
    await bouton(pf, /^Refuser$/).click()
    await pf.locator('#motif-refus').fill('Attestation d’une autre mission (Abomey) : déposez celle de la mission à Natitingou.')
    await capturer(pf, 'f11_preuve_refus', 'Refus motivé d’une preuve (motif affiché à l’agent)', {
      pleine: false, marques: [pf.locator('#motif-refus'), bouton(pf, 'Refuser').last()],
    })
    await bouton(pf, 'Refuser').last().click()
    await calme(pf, 1200)
  })
  await etape('portail refus', async () => {
    const pp = await page('_portail_cav')
    await aller(pp, '/preuve')
    await pp.fill('#ref-om', ctx.BIO.ref)
    await pp.fill('#matricule', ctx.BIO.matricule)
    await pp.locator('form button[type=submit]').first().click()
    await calme(pp, 1200)
    await capturer(pp, 'p05_portail_refus', 'Portail : preuve refusée, motif et nouveau dépôt', { hauteurMax: 2600 })
  })
}

async function circuitReliquats() {
  const p = await page('gestion')
  await etape('récap reliquats', async () => {
    await aller(p, `/missions/${ctx.mission}/etat`)
    await bouton(p, /^Reliquats/).click()
    await p.waitForTimeout(600)
    await capturer(p, 'g18_reliquats_a_etablir', 'État des reliquats : établi après validation de l’état des avances', {
      marques: [bouton(p, /^Reliquats/), bouton(p, /Établir le récapitulatif/)],
    })
    await bouton(p, /Établir le récapitulatif/).click()
    await calme(p, 1500)
    await capturer(p, 'g19_reliquats_brouillon', 'État des reliquats en brouillon : OM justifiés, exclus et trop-perçus', { hauteurMax: 3000 })
  })
  await etape('circuit reliquats (API)', async () => {
    const etat = (await api('gestion', 'GET', `/missions/${ctx.mission}/etat`)).data.reliquat
    await api('controle', 'PUT', `/etats/${etat.id}/numero`, { numero: '0143/ANaTT/DAF/C-SFC' })
    await api('controle', 'POST', `/etats/${etat.id}/controler`)
    await api('daf', 'POST', `/etats/${etat.id}/viser`)
    await api('dg', 'POST', `/etats/${etat.id}/approuver`)
  })
  const pf = await page('finance')
  await etape('mtn reliquat', async () => {
    await aller(pf, '/paiements/mtn')
    await choisirMission(pf)
    await pf.locator('select').first().selectOption('RELIQUAT')
    await calme(pf, 1200)
    await capturer(pf, 'f12_mtn_reliquat_apercu', 'Fichier du reliquat : seuls les OM justifiés sont payables', {
      hauteurMax: 2400, marques: [pf.locator('select').first(), bouton(pf, /Générer le fichier/)],
    })
    await bouton(pf, /Générer le fichier/).click()
    await calme(pf, 1800)
    await bouton(pf, 'Confirmer le paiement').click()
    await pf.locator('[data-test="confirmer-paiement-ok"]').click()
    await calme(pf, 1200)
  })
  await etape('régularisations', async () => {
    await aller(pf, '/paiements/regularisations')
    await capturer(pf, 'f13_regularisations', 'Régularisations : trop-perçus à recouvrer par retenue sur salaire', {
      marques: [pf.locator('[title="Document de retenue (PDF)"]'), bouton(pf, 'Marquer recouvré')],
    })
    await bouton(pf, 'Marquer recouvré').first().click()
    await calme(pf, 1300)
    await capturer(pf, 'f14_regularisation_recouvree', 'Trop-perçu constaté recouvré', { pleine: false })
  })
  await etape('statuts historique', async () => {
    await aller(pf, '/paiements/statuts')
    await capturer(pf, 'f15_statuts', 'Synthèse des versements par opérateur et par statut')
    await aller(pf, '/paiements/historique')
    await capturer(pf, 'f16_historique', 'Historique des versements confirmés', { hauteurMax: 1500 })
    await aller(pf, '/paiements/reconciliation')
    await capturer(pf, 'f17_reconciliation', 'Réconciliation : le cycle de confirmation manuelle')
  })
  await etape('pdf om', async () => {
    await aller(p, `/ordres/${ctx.GANDONOU.id}/pdf`)
    await capturer(p, 'g20_ordre_pdf', 'Aperçu imprimable de l’OM, signé par l’état des avances', { hauteurMax: 2400 })
    await aller(p, `/ordres/${ctx.TOSSOU.id}/historique`)
    await capturer(p, 'g21_ordre_historique', 'Historique (journal d’audit) d’un ordre de mission')
  })
}

async function administration() {
  const pa = await page('admin')
  await etape('utilisateurs', async () => {
    await aller(pa, '/admin/utilisateurs')
    await capturer(pa, 'a01_utilisateurs', 'Gestion des utilisateurs', {
      marques: [pa.locator('header').getByRole('link', { name: /Nouvel utilisateur/ }).or(pa.locator('header').getByRole('button', { name: /Nouvel utilisateur/ })), pa.locator('[title^="Modifier le rôle"]').first(), pa.locator('[title^="Réinitialiser"]').first()],
    })
    await aller(pa, '/admin/utilisateurs/nouveau')
    await pa.getByPlaceholder('Nom de famille').fill('AHOUANSOU')
    await pa.getByPlaceholder('Prénom(s)').fill('Koffi')
    await pa.getByPlaceholder('prenom.nom@anatt.bj').fill('koffi.ahouansou@anatt.bj')
    await pa.getByPlaceholder('Intitulé du poste').fill('Chargé d’études')
    const radio = pa.locator('label', { hasText: 'Consultation seule' }).first()
    await radio.click()
    ctx.nouveauMdp = 'Bienvenue@ANaTT2026'
    const mdp = pa.locator('input[type="password"]').first()
    await mdp.fill(ctx.nouveauMdp)
    await pa.waitForTimeout(400)
    await capturer(pa, 'a02_utilisateur_creation', 'Création d’un compte utilisateur', {
      hauteurMax: 2400, marques: [pa.getByPlaceholder('prenom.nom@anatt.bj'), radio, mdp, bouton(pa, /Créer l'utilisateur/)],
    })
    await bouton(pa, /Créer l'utilisateur/).click()
    await calme(pa, 1400)
    await capturer(pa, 'a03_utilisateur_cree', 'Compte créé', { pleine: false })
    await aller(pa, '/admin/utilisateurs')
    await pa.locator('[title^="Modifier le rôle"]').first().click()
    await pa.waitForTimeout(600)
    await capturer(pa, 'a04_utilisateur_modifier', 'Modifier le rôle et la fiche agent d’un compte', { pleine: false })
  })
  await etape('première connexion', async () => {
    await connecter('nouveau', 'koffi.ahouansou@anatt.bj', ctx.nouveauMdp)
    const pn = await page('nouveau')
    await aller(pn, '/')
    await capturer(pn, 'c04_premiere_connexion', 'Première connexion : changement de mot de passe obligatoire', {
      marques: [pn.locator('input[type="password"]').first(), pn.locator('button[type="submit"]').first()],
    })
  })
  await etape('barème', async () => {
    await aller(pa, '/taux')
    await capturer(pa, 'a05_bareme', 'Barème officiel du per diem')
    await aller(pa, '/taux/configurer')
    await capturer(pa, 'a06_bareme_modifier', 'Mise à jour des taux journaliers', { hauteurMax: 2600 })
  })
  await etape('audit', async () => {
    await aller(pa, '/audit')
    await capturer(pa, 'a07_audit', 'Journal d’audit filtrable')
    const a = (await api('admin', 'GET', '/audit?per_page=30')).data.find((x) => /ETAT|APPROUV|VALID/.test(x.action)) ?? (await api('admin', 'GET', '/audit?per_page=1')).data[0]
    await aller(pa, `/audit/${a.id}`)
    await capturer(pa, 'a08_audit_detail', 'Détail d’une action : qui, quoi, quand, d’où')
  })

  const ps = await page('superadmin')
  await etape('super admin', async () => {
    await aller(ps, '/admin/roles')
    await capturer(ps, 's01_matrice_roles', 'Matrice des permissions par rôle (éditable à chaud)', { pleine: false })
    const lecteur = (await api('superadmin', 'GET', '/admin/users?search=lecteur')).data[0]
    await aller(ps, `/admin/utilisateurs/${lecteur.id}/permissions`)
    await capturer(ps, 's02_permissions_utilisateur', 'Droits individuels d’un utilisateur (accords et retraits)', { hauteurMax: 1500 })
    await aller(ps, '/admin/parametres')
    await capturer(ps, 's03_parametres', 'Paramètres système', { hauteurMax: 3000 })
    await aller(ps, '/admin/signatures')
    await capturer(ps, 's04_signatures', 'Signataires du circuit et paraphes')
    await aller(ps, '/admin/email')
    await capturer(ps, 's05_messagerie', 'Messagerie (SMTP) et e-mail de test', { hauteurMax: 2600 })
    await aller(ps, '/admin/sauvegardes')
    await capturer(ps, 's06_sauvegardes', 'Sauvegardes et restauration de la base')
  })
}

async function rapportsEtTableaux() {
  const pl = await page('lecteur')
  await etape('rapports', async () => {
    await aller(pl, '/rapports')
    await capturer(pl, 'r01_rapports', 'Tableau de bord analytique')
    await aller(pl, '/rapports/mensuel')
    await capturer(pl, 'r02_rapport_mensuel', 'Rapport mensuel des missions et paiements')
    await aller(pl, '/rapports/agents')
    await capturer(pl, 'r03_rapport_agents', 'Rapport par agent')
    await aller(pl, '/rapports/trop-percus')
    await capturer(pl, 'r04_trop_percus', 'Synthèse des trop-perçus')
    await aller(pl, '/rapports/export')
    await capturer(pl, 'r05_export', 'Export Excel / PDF personnalisé', {
      marques: [pl.locator('select').first(), bouton(pl, /Exporter|Générer|Télécharger/).first()],
    })
    await aller(pl, '/agents')
    await capturer(pl, 'l02_acces_refuse', 'Accès refusé : écran hors des droits du profil', { pleine: false })
  })
  // Espace de chaque profil : tableau de bord et menu latéral filtré par les droits.
  const profils = [
    ['superadmin', 'e01_espace_superadmin', 'Super administrateur'],
    ['admin', 'e02_espace_admin', 'Administrateur'],
    ['gestion', 'e03_espace_gestionnaire', 'Gestionnaire OM'],
    ['controle', 'e04_espace_controleur', 'Contrôleur'],
    ['daf', 'e05_espace_daf', 'DAF'],
    ['dg', 'e06_espace_dg', 'Directeur Général'],
    ['finance', 'e07_espace_financier', 'Agent financier'],
    ['lecteur', 'e08_espace_lecteur', 'Lecteur'],
  ]
  for (const [compte, id, libelle] of profils) {
    await etape(`espace ${compte}`, async () => {
      const p = await page(compte)
      await aller(p, '/')
      await capturer(p, id, `Espace du profil ${libelle} : tableau de bord et menu`, { pleine: false })
    })
  }
  await etape('notifications', async () => {
    const p = await page('controle')
    await aller(p, '/')
    await p.getByRole('button', { name: 'Notifications' }).click()
    await p.waitForTimeout(700)
    await capturer(p, 'c05_notifications', 'Cloche des notifications', {
      pleine: false, marques: [p.getByRole('button', { name: 'Notifications' })],
    })
    await aller(p, '/mon-profil')
    await capturer(p, 'c06_mon_profil', 'Mon profil : identité et permissions')
  })
}

async function main() {
  fs.mkdirSync(SORTIE, { recursive: true })
  navigateur = await chromium.launch({ args: ['--lang=fr-FR'], env: { ...process.env, LANG: 'fr_FR.UTF-8', LANGUAGE: 'fr' } })
  for (const c of Object.keys(COMPTES)) await connecter(c)

  const seule = process.env.SEULEMENT // pour la mise au point : SEULEMENT=premiersPas
  const parties = { premiersPas, gestionnaireAgents, gestionnaireRetranscription, circuitAvances, paiementsAvance, amendement, preuves, circuitReliquats, administration, rapportsEtTableaux }
  for (const [nom, fn] of Object.entries(parties)) {
    if (seule && !seule.split(',').includes(nom)) continue
    console.log(`\n── ${nom}`)
    await etape(nom, fn)
  }
  await navigateur.close()
  for (const f of fs.readdirSync(path.join(SORTIE, '..', '..')).filter((x) => x.startsWith('.attestation-'))) {
    fs.unlinkSync(path.join(SORTIE, '..', '..', f))
  }
  const precedent = fs.existsSync(path.join(SORTIE, 'index.json')) && seule
    ? JSON.parse(fs.readFileSync(path.join(SORTIE, 'index.json'), 'utf8')).captures.filter((c) => !index.some((i) => i.id === c.id))
    : []
  const toutes = [...precedent, ...index].sort((a, b) => a.id.localeCompare(b.id))
  fs.writeFileSync(path.join(SORTIE, 'index.json'), JSON.stringify({ capture_le: new Date().toISOString(), captures: toutes }, null, 2) + '\n')
  console.log(`\n${index.length} capture(s), ${echecs.length} échec(s)`)
  echecs.forEach((e) => console.log(`  ✗ ${e}`))
  if (echecs.length) process.exitCode = 1
}

main().catch((e) => { console.error(e); process.exit(1) })
