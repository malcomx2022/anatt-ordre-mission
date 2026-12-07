# Revue complète du projet — décembre 2026

> **Date** : 07/12/2026 · **Base** : `main` au commit `7dbde38` (fusion de la PR #224, CI verte 7/7).
> **Motif** : la revue précède la réinstallation complète de l'instance en ligne
> ([`reinstallation-complete-2026-12.md`](reinstallation-complete-2026-12.md)). Le but est de repartir de zéro
> sur une version dont les failles connues sont corrigées.
> **Périmètre** : backend (paiements, circuits, amendement, preuves, administration), frontend (écrans de
> paiement et d'état, session, déploiement) et documentation d'installation. La règle d'or est inchangée : aucune
> API SEMO ni opérateur, et l'application génère des fichiers sans payer.

---

## 1. Résultats

| Contrôle | Avant | Après |
|---|---|---|
| Pest (SQLite) | 745 + 9 MySQL ignorés | **751** + 12 MySQL ignorés (**763** tests, 82 fichiers) |
| Pest groupe `mysql` (MariaDB 10.11 réel) | 9 | **12** (dont 2 courses de génération de lot, reproduites **avant** correctif) |
| Vitest | 285 tests, 52 fichiers | **294** tests, **53** fichiers |
| `vue-tsc`, ESLint, oxlint, Pint | verts | verts |
| Migrations | 36 | 36 (**aucune nouvelle** : la réinstallation joue le même schéma) |

---

## 2. Défauts corrigés

### 2.1 Intégrité des paiements (backend)

| # | Défaut | Correctif |
|---|---|---|
| R1 | **Double paiement possible par concurrence** : un lot généré pendant la confirmation du lot précédent de la même mission, tranche et opérateur pouvait réinclure des versements déjà confirmés. Sous REPEATABLE READ, la première lecture fixait un instantané antérieur à la confirmation. Course reproduite sur MariaDB. | `FileGenerator` verrouille d'abord la **mission** (`lockForUpdate`), puis les versements éligibles. Le rattachement au lot ne touche que les statuts encore payables et **compte** les lignes : un écart annule la génération (422 « relancez-la »). Tests `tests/Mysql/VerrouGenerationLotTest.php`. |
| R2 | **Amendement concurrent d'une génération** : l'amendement lisait les versements sans verrou. | `MissionService::amender` verrouille les versements de l'OM après l'OM. Test ajouté à `VerrouAmendementTest`. |
| R3 | **OM exonéré rejeté passé à `SOLDE`** à la validation de l'état des avances. | La mise à `SOLDE` des OM exonérés exclut `SOLDE`, `ANNULE` et `REJETE` (`EtatPaiementService`). |

### 2.2 Contrôle interne et administration (backend)

| # | Défaut | Correctif |
|---|---|---|
| R4 | **Circuit par OM ouvert en production** : une mission sans état pouvait être validée OM par OM par le seul contrôleur, sans visa du DAF ni validation du DG. | Nouveau réglage **`WORKFLOW_VALIDATION_PAR_OM`** (`config/workflow.php`, `Workflow::validationParOm()`). Il vaut `true` par défaut (tests, reprise de données) et **`false` dans `.env.production.example`**. Quand il est fermé, `valider` répond 422 `circuit`. Le **rejet** reste possible. La route publique `parametres/application` expose `validation_par_om` (OpenAPI à jour). |
| R5 | **Modifications d'agents non auditées** : création, modification, désactivation et import n'étaient pas tracés. Or le téléphone et l'opérateur décident où part l'argent. | `AgentService` audite `CREATE_AGENT`, `UPDATE_AGENT` (champs avant/après et nombre de versements en attente recalés), `DEACTIVATE_AGENT` et `IMPORT_AGENTS`. |
| R6 | **Un ADMIN pouvait modifier son propre compte** : se donner le profil DG ou AGENT_FINANCIER, ou détacher sa fiche agent pour échapper à la règle « signataire non bénéficiaire ». | `UserController::update` répond 422 sur son propre compte quand le **profil** change ou quand une fiche agent **déjà rattachée** change. Rattacher une première fiche reste permis, car cela ajoute un contrôle. |
| R7 | **Saturation du disque par le portail public** : chaque accès valide permettait des dépôts sans plafond. | Au plus **10 pièces `SOUMISE`** par OM (`OmPreuve::EN_ATTENTE_MAX`). Au-delà, le dépôt est refusé (422 `fichiers`) jusqu'à la vérification. |

### 2.3 Frontend

| # | Défaut | Correctif |
|---|---|---|
| R8 | **Confirmation d'un lot périmé** : sur l'écran de génération, changer de mission, de tranche ou d'opérateur laissait affiché le lot précédent. Le bouton « Confirmer » visait alors un autre lot que celui à l'écran, et une réponse lente pouvait écraser la plus récente. | `PaiementGeneration.vue` vide l'aperçu et le lot à chaque changement, ignore les réponses périmées (compteur de requêtes) et bloque les boutons pendant un chargement. La confirmation passe par une **modale récapitulative** (lot, opérateur, montant, bénéficiaires) et n'est proposée qu'avec `paiements.confirmer`. |
| R9 | **Écran d'état** : la réponse d'une action pouvait remplacer l'état de l'autre tranche, et le motif de rejet était perdu quand le serveur refusait. La validation finale partait sans confirmation. | Le remplacement se fait par la tranche **de la réponse**. La modale de rejet ne se ferme qu'en cas de succès. Les onglets sont bloqués pendant une action. La validation du DG passe par une **modale de confirmation**. |
| R10 | **Boucle sur 401** : à l'expiration de session, l'intercepteur rappelait `POST /auth/logout`, qui répondait 401 à son tour. La page de retour était aussi écrasée. | La session est purgée **localement** (`oublierSession`). La redirection vers la connexion garde la page demandée avec ses filtres, sans l'écraser si l'écran de connexion est déjà affiché. Test `session-expiree-401.spec.ts`. |
| R11 | **Écran figé après un déploiement** : un onglet resté ouvert réclamait des fragments supprimés. Le `.htaccess` lui servait `index.html` à la place, d'où une erreur de type MIME silencieuse. | Les fichiers `assets/` absents répondent **404** (`public/.htaccess`). `main.ts` recharge la page une fois sur `vite:preloadError` (drapeau de session anti-boucle). |
| R12 | **Tableau de bord** : des appels `rapports` et `ordres` partaient pour des profils sans ces droits, d'où des 403 en console et des toasts d'erreur. | Les appels sont conditionnés à `can()`. |
| R13 | **Bouton « Valider » affiché alors que le serveur le refuse** (suite de R4). | La fiche OM masque « Valider » quand `validation_par_om` vaut `false`. « Rejeter » reste affiché. |

---

## 3. Décisions à prendre (non corrigées, consignées)

Ce sont des points mineurs, ou des choix d'organisation qui ne relèvent pas du code seul.

1. **Fiche agent obligatoire pour les signataires et les payeurs** : la règle « on ne signe, ne paie ni ne vérifie
   pour soi-même » ne s'applique qu'aux comptes rattachés à une fiche agent. Faut-il **exiger** ce rattachement pour
   les profils CONTROLEUR, DAF, DG et AGENT_FINANCIER ? En attendant, la procédure est de le saisir pour chaque
   compte (guide de réinstallation, §7.4).
2. **Guichet des preuves** : faut-il un contrôle à quatre yeux quand la comptabilité dépose **et** accepte la même
   pièce ? Quels documents de remplacement sont admis à défaut d'attestation V-SEMO ?
3. **Paramètres système** : l'écriture de `settings.json` n'est ni typée clé par clé ni atomique (écriture
   concurrente de deux super administrateurs). Le risque est faible, car l'écriture est réservée au SUPER_ADMIN.
4. **Sauvegardes** : la création et la suppression ne sont pas auditées (la restauration l'est). Le mot de passe
   MySQL passe en `-p` sur la ligne de commande de `mysqldump`, visible dans la liste des processus de l'hébergeur
   mutualisé. Préférer un fichier d'options temporaire.
5. **Portail public** : le limiteur est par IP et non par référence d'OM. Le jeton (2 h) n'est pas révocable avant
   son expiration.
6. **Aperçu des preuves** (`PreuveApercu`) : un changement rapide de pièce peut afficher brièvement la précédente.
   C'est cosmétique.
7. **`trustProxies`** : à régler seulement si l'hébergement passe derrière un mandataire (Cloudflare). Sinon, la
   limite par IP vise l'adresse du mandataire.

---

## 4. Conséquences pour la réinstallation

- `.env` : **`WORKFLOW_VALIDATION_PAR_OM=false`** (déjà dans `.env.production.example`) et
  `WORKFLOW_SEPARATION_TACHES=true`.
- Aucune migration nouvelle : schéma identique (36 migrations).
- Un administrateur ne modifie ni son propre profil ni sa fiche agent déjà rattachée. Le **second SUPER_ADMIN**
  sert à corriger le premier.
- Après la mise en ligne, un onglet ouvert sur l'ancienne version se recharge seul à la première navigation.

Le déroulé complet figure dans [`reinstallation-complete-2026-12.md`](reinstallation-complete-2026-12.md).
