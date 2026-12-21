// Audit responsive : mesure du débordement horizontal par écran et par largeur.
// Prérequis : SPA servi par Vite (cd frontend && npm run dev). API mockée au niveau réseau.
// Usage : cd docs && node audit_responsive.cjs [dossier_sortie]  →  mesures.json + captures 360 px
const { chromium } = require('playwright')
const fs = require('fs')
const OUT = process.argv[2] || 'ecrans/responsive'
const BASE = process.env.BASE_URL || 'http://localhost:5173'
const PERMS = ['dashboard.consulter','personnel.consulter','personnel.gerer','om.consulter','om.retranscrire','om.valider','om.numeroter','om.viser','om.approuver','om.rejeter','paiements.consulter','paiements.generer','paiements.confirmer','paiements.preuves','baremes.consulter','baremes.modifier','rapports.consulter','audit.consulter','utilisateurs.gerer','superadmins.gerer','parametres.gerer','roles.gerer']
const USER = { id: 1, name: 'Admin SUPER', email: 'superadmin@anatt.bj', role: 'SUPER_ADMIN', must_change_password: false }
const ROUTES = ['/login','/mot-de-passe-oublie','/preuve','/','/agents','/agents/nouveau','/agents/import','/mon-profil','/ordres','/ordres/nouveau','/missions','/etats','/paiements','/paiements/mtn','/paiements/statuts','/paiements/historique','/paiements/regularisations','/preuves','/taux','/taux/configurer','/rapports','/rapports/mensuel','/rapports/agents','/rapports/trop-percus','/rapports/export','/audit','/admin/utilisateurs','/admin/utilisateurs/nouveau','/admin/roles','/admin/signatures','/admin/parametres','/admin/email','/admin/sauvegardes','/403','/404-inexistante']
const WIDTHS = [360, 768, 1024, 1280]
const PUBLIC = new Set(['/login','/mot-de-passe-oublie','/preuve'])

;(async () => {
  const browser = await chromium.launch()
  const rows = []
  for (const w of WIDTHS) {
    for (const r of ROUTES) {
      const ctx = await browser.newContext({ viewport: { width: w, height: 800 }, deviceScaleFactor: 1 })
      if (!PUBLIC.has(r)) await ctx.addInitScript(() => localStorage.setItem('auth_token', 'x'))
      const page = await ctx.newPage()
      await page.route('**/api/**', (route) => {
        const u = route.request().url()
        let body = { data: [], meta: { current_page: 1, last_page: 1, per_page: 20, total: 0 } }
        if (u.endsWith('/api/auth/me')) body = { data: USER }
        else if (u.endsWith('/api/auth/me/permissions')) body = { data: PERMS }
        else if (u.includes('part-avance')) body = { data: 70 }
        else if (u.includes('parametres/application')) body = { data: { nom: 'ANaTT', operateurs: { MTN: true, MOOV: true } } }
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })
      })
      try { await page.goto(BASE + r, { waitUntil: 'networkidle', timeout: 15000 }) } catch {}
      await page.waitForTimeout(400)
      const m = await page.evaluate(() => {
        const vw = window.innerWidth
        const main = document.querySelector('main')
        const offenders = []
        for (const el of document.querySelectorAll('body *')) {
          const b = el.getBoundingClientRect()
          if (b.width === 0) continue
          if (b.right > vw + 1) {
            // ignorer ce qui est dans un conteneur qui défile déjà horizontalement
            let p = el.parentElement, scrolled = false
            while (p) { const s = getComputedStyle(p).overflowX; if ((s === 'auto' || s === 'scroll') && p.scrollWidth > p.clientWidth) { scrolled = true; break } p = p.parentElement }
            if (!scrolled) offenders.push({ tag: el.tagName.toLowerCase(), cls: (el.getAttribute('class') || '').slice(0, 70), right: Math.round(b.right) })
          }
        }
        const innerScroll = [...document.querySelectorAll('*')].filter(e => { const s = getComputedStyle(e).overflowX; return (s === 'auto' || s === 'scroll') && e.scrollWidth > e.clientWidth + 1 }).length
        return { url: location.pathname, vw, docW: document.documentElement.scrollWidth, mainW: main ? Math.round(main.getBoundingClientRect().width) : null, offenders: offenders.slice(-4), nOff: offenders.length, innerScroll }
      })
      rows.push({ route: r, width: w, ...m })
      if (w === 360 && ['/', '/ordres', '/paiements/mtn', '/login', '/preuve', '/admin/utilisateurs', '/ordres/nouveau', '/etats'].includes(r)) {
        await page.screenshot({ path: `${OUT}/360${r.replace(/\//g, '_')}.png`, fullPage: false })
      }
      await ctx.close()
    }
  }
  fs.writeFileSync(`${OUT}/mesures.json`, JSON.stringify(rows, null, 1))
  await browser.close()
})()
