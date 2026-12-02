import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

/*
 * public/.htaccess est copié dans dist/ et porte la CSP de production. Ni Vite ni
 * Playwright (vite preview) ne l'appliquent : une directive trop stricte ne se voit
 * qu'une fois en ligne. Relevé le 02/12/2026 : l'aperçu des preuves de mission
 * (URL blob: dans <img> et <iframe>) aurait été bloqué par img-src 'self' data:
 * et par default-src 'self' (pas de frame-src).
 */
function directives(): Record<string, string[]> {
  const htaccess = readFileSync(resolve(__dirname, '../../public/.htaccess'), 'utf-8')
  const csp = htaccess.match(/Content-Security-Policy "([^"]+)"/)?.[1] ?? ''
  return Object.fromEntries(
    csp.split(';').map((d) => d.trim().split(/\s+/)).filter((d) => d[0]).map(([nom, ...valeurs]) => [nom, valeurs]),
  )
}

describe('CSP de production (public/.htaccess)', () => {
  it('autorise les URL blob: de l’aperçu des preuves (image et PDF)', () => {
    const csp = directives()
    expect(csp['img-src']).toContain('blob:')
    expect(csp['frame-src']).toEqual(expect.arrayContaining(["'self'", 'blob:']))
  })

  it('garde les protections : aucun script inline, aucun plugin, aucun encadrement par un tiers', () => {
    const csp = directives()
    expect(csp['script-src']).toEqual(["'self'"])
    expect(csp['object-src']).toEqual(["'none'"])
    expect(csp['frame-ancestors']).toEqual(["'none'"])
    expect(csp['connect-src']).toContain('https://api-omsemo.anatt.bj')
  })
})
