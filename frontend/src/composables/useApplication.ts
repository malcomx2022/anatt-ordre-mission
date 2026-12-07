import { ref } from 'vue'
import { api } from '@/services/http'

/**
 * Validation OM par OM ouverte côté serveur (WORKFLOW_VALIDATION_PAR_OM) ? Ouverte
 * par défaut tant que la réponse n'est pas arrivée ; le serveur refuse de toute
 * façon (422) quand elle est fermée. Revue du 07/12/2026.
 */
export const validationParOm = ref(true)

/**
 * Réglages publics de l'application (Paramètres › Général et Paiements), lus par
 * la route `parametres/application`, ouverte à tout compte connecté — `settings`
 * reste réservée au SUPER_ADMIN.
 *
 * Le nom de l'application devient le titre de l'onglet du navigateur. Un échec
 * de lecture (401, 423, réseau) laisse le titre en place.
 */
export async function chargerApplication(): Promise<void>
{
  try {
    const { data } = await api.get('/api/admin/parametres/application')
    const nom = data?.data?.nom
    if (typeof nom === 'string' && nom.trim() !== '') document.title = nom
    if (typeof data?.data?.validation_par_om === 'boolean') validationParOm.value = data.data.validation_par_om
  } catch {
    // Titre par défaut (index.html) conservé.
  }
}
