# Guide de mise à jour de l'instance en ligne — 2 décembre 2026

> Mise à jour de l'instance de production (`https://omsemo.anatt.bj`, API `https://api-omsemo.anatt.bj`)
> vers l'état de `main` au 03/12/2026 (commit `8a31552`, PR #223 comprise). Elle livre les **preuves de mission** : le reliquat n'est payé que sur
> justificatif accepté, via un portail public pour les agents. Elle livre aussi les règles **signataire et payeur
> non bénéficiaire** (et, depuis le 03/12, **vérificateur non bénéficiaire**), l'**état général** avec ses colonnes d'exécution, et rattrape les livraisons non
> déployées des 9 et 11/11 : défauts de paiement, Symfony 7.4.23, redirection HTTPS du SPA.
> À suivre dans l'ordre, cases à cocher. Ce guide complète le runbook générique
> [`runbook-mise-a-jour-cron.md`](runbook-mise-a-jour-cron.md), auquel il renvoie pour les gestes communs.
>
> **Contexte** : compte cPanel `anatt`, **pas d'accès SSH**, tâches Cron disponibles, API dans
> `/home/anatt/anatt-api/`, SPA dans `public_html/`, PHP **8.4.0**.

---

## Ce que cette mise à jour change

| Élément | Change ? | Détail |
|---|---|---|
| Code de l'API | **Oui** | `app/` (4 fichiers nouveaux, une vingtaine modifiés), `config/profils.php`, `routes/api.php`, `resources/views/pdf/` (3 gabarits), `database/` |
| Base de données | **Oui, 2 migrations** | `2026_12_02_090000_create_om_preuves_table` (table `om_preuves` + colonne `etats_paiement.exclus`) et `2026_12_02_120000_add_agent_id_to_users_table` (colonne `users.agent_id`, facultative). Toutes deux **additives** : aucune donnée existante n'est modifiée |
| `vendor/` (dépendances PHP) | **Oui, sauf si le 11/11 est déjà en ligne** | Symfony 7.4.22 → **7.4.23** (`http-foundation`, `http-kernel`, `routing`, `console`, `finder`) ; Laravel reste en 12.71.0 ; 95 paquets |
| SPA (`public_html/`) | **Oui, à redéployer entièrement** | Nouveaux écrans (portail `/preuve`, *Preuves de mission*), `.htaccess` modifié : redirection vers `https://omsemo.anatt.bj` et CSP adaptée à l'aperçu des preuves |
| Réglages PHP du site | **À vérifier** | Dépôt de 5 fichiers de 5 Mo : `upload_max_filesize` ≥ 5M, `post_max_size` ≥ 30M, `max_file_uploads` ≥ 5 (étape 0.2) |
| `.env` | Non (à contrôler) | `FRONTEND_URL=https://omsemo.anatt.bj` doit y être, sinon l'adresse du portail imprimée sur le PDF de l'OM pointe vers l'API |
| Permissions | **Peut-être** | Nouvelle clé `paiements.preuves`, donnée par défaut à `AGENT_FINANCIER`. Si ce profil a été personnalisé dans la *Matrice des permissions*, la cocher à la main (étape 8) |
| `storage/` | Un dossier nouveau | `storage/app/private/preuves/`, créé automatiquement au premier dépôt. Cache des PDF d'OM **à vider** : le gabarit change |
| `settings.json`, paraphes | Non | Rien à modifier |

**Durée** : environ 1 h, dont 10 à 15 minutes de maintenance.

**Ce que les utilisateurs remarqueront** :

- **Agents en mission** : le PDF de leur OM (s'il reste un reliquat à payer) indique l'adresse du portail
  `https://omsemo.anatt.bj/preuve?om=<référence>`. Ils y déposent leurs preuves avec la référence de l'OM et leur matricule, sans compte.
- **Comptabilité** (`AGENT_FINANCIER`) : nouvel écran *Finances › Preuves de mission* (file de vérification,
  acceptation ou refus motivé, dépôt au guichet depuis la fiche OM).
- **⚠️ Reliquats** : un reliquat n'entre plus dans un fichier MTN/Moov sans **preuve acceptée**, ni avant le
  règlement de l'avance du même OM. **Les reliquats encore à payer au moment de la mise à jour sont bloqués**
  jusqu'au dépôt et à l'acceptation d'une preuve, y compris quand l'état des reliquats est déjà validé.
  L'avance n'est jamais concernée. Prévenir la comptabilité et les agents (§0.3).
- **Signataires** : personne ne peut plus contrôler, viser ni valider un état dont il est bénéficiaire, ni générer
  ou confirmer un lot où il est payé, ni accepter, refuser ou supprimer la preuve de son propre OM, à condition
  que son compte soit rattaché à sa fiche agent (étape 8).
- **Mission close** : l'état général (*Télécharger l'état général*, fiche de l'état) montre la colonne « Payé le », le versé, le reste
  à payer et les lots confirmés.

> **Prérequis : l'instance est au niveau du 04/11/2026** (guide [`mise-a-jour-2026-11-04.md`](mise-a-jour-2026-11-04.md)
> appliqué, Laravel 12.71.0). Elle peut aussi avoir reçu les correctifs du 09/11 ou du 11/11 : renvoyer les mêmes
> fichiers ne pose aucun problème. Si l'instance est plus ancienne, déroulez d'abord le guide du 04/11.

---

## 0 · Préparer (la veille ou avant l'opération)

### 0.1 Sur le poste de déploiement (Windows, WAMP)

- [ ] Récupérer `main` à jour (`git pull`), commit `8a31552` ou plus récent.
- [ ] **Savoir si `vendor/` est à renvoyer** : dans le Gestionnaire de fichiers de cPanel, ouvrir
      `anatt-api/vendor/symfony/http-kernel/Kernel.php` et lire `const VERSION`.
      `'7.4.23'` : la livraison du 11/11 est déjà en ligne, `vendor/` **ne change pas** (sautez la suite de 0.1
      jusqu'à « Préparer le code de l'API », ainsi que l'échange de `vendor/` à l'étape 4).
      `'7.4.22'` (ou autre) : `vendor/` est à renvoyer.
- [ ] *(Si `vendor/` change)* **PHP 8.4 en 64 bits** dans le terminal : `php -v` affiche `PHP 8.4.x`,
      `php -r "echo PHP_INT_SIZE;"` affiche `8`.
- [ ] *(Si `vendor/` change)* Construire le `vendor/` de production :

      ```powershell
      cd C:\wamp64\www\anatt-ordre-mission\backend
      php C:\composer\composer.phar install --no-dev --optimize-autoloader --prefer-dist
      php C:\composer\composer.phar audit
      ```

      `composer audit` doit afficher **« No security vulnerability advisories found. »**
- [ ] *(Si `vendor/` change)* Aucun dossier `.git` dans `vendor/` :
      `(Get-ChildItem vendor -Recurse -Directory -Force -Filter .git).Count` affiche `0`.
- [ ] *(Si `vendor/` change)* Contrôle de version : `vendor\symfony\http-kernel\Kernel.php` contient
      `const VERSION = '7.4.23';` et `vendor\laravel\framework\src\Illuminate\Foundation\Application.php`
      contient `const VERSION = '12.71.0';`.
- [ ] *(Si `vendor/` change)* Zipper et vérifier l'archive (`UPLOAD-VENDOR.md` §2) : `vendor/autoload.php`
      apparaît avec une barre **oblique** `/`. Sinon, recréer l'archive avec `tar -a -c -f vendor.zip vendor`.
- [ ] **Préparer le code de l'API** : les dossiers `backend/app/`, `backend/config/`, `backend/database/`,
      `backend/resources/` et `backend/routes/`, envoyés entiers (runbook, étape 4). Aucun fichier n'a été
      supprimé du dépôt depuis le 04/11 : rien à effacer sur le serveur. `database/seeders/` contient désormais
      `NiveauxDemoSeeder.php` (données de démonstration, 03/12) : il est envoyé avec le dossier mais n'est appelé
      par aucun autre seeder. **Ne jamais lancer `db:seed` sur la production**, ni ce seeder ni un autre.
- [ ] **Récupérer le SPA** : l'archive `frontend-dist` du run CI de `main` (onglet *Actions*, run du commit
      déployé, section *Artifacts*), ou un build local :

      ```powershell
      cd C:\wamp64\www\anatt-ordre-mission\frontend
      npm ci
      npm run build
      ```

      Contrôle : `dist\.htaccess` existe et sa ligne `Content-Security-Policy` contient
      `img-src 'self' data: blob:; frame-src 'self' blob:`. Tout le contenu de `dist\assets\` est à envoyer :
      certains fragments (dont la bibliothèque PDF de « Imprimer l'état + preuves ») ne sont chargés qu'à la demande.

> Après le zip de `vendor/`, pour retravailler en local : `php C:\composer\composer.phar install`.

### 0.2 Sur l'instance

- [ ] **PHP 8.4.x, 64 bits** dans *Select PHP Version* (ni 8.3, ni 8.5).
- [ ] **Limites d'envoi de fichiers** : cPanel › *MultiPHP INI Editor* (ou *Select PHP Version › Options*),
      domaine de l'API. Régler au besoin :

      | Directive | Minimum | Pourquoi |
      |---|---|---|
      | `upload_max_filesize` | `5M` (`8M` conseillé) | Une preuve fait au plus 5 Mo |
      | `post_max_size` | `30M` | Jusqu'à 5 fichiers de 5 Mo dans un seul dépôt |
      | `max_file_uploads` | `5` (défaut PHP : 20) | 5 fichiers par dépôt |

      Avec des valeurs trop basses, un dépôt trop lourd échoue avec « Le fichier … n'a pas pu être téléversé. »
      (ou une erreur 413), alors que le fichier respecte la limite annoncée sur le portail.
- [ ] **`.env` de l'API** : `FRONTEND_URL=https://omsemo.anatt.bj` présent (en place depuis le déploiement
      initial, `DEPLOY-CPANEL.md` §5.1). Le corriger si besoin. La purge des caches de l'étape 5 le prend en compte.
- [ ] **Certificat du SPA** : `https://omsemo.anatt.bj` s'ouvre sans alerte. Le nouveau `.htaccess` redirige
      tout accès `http://` ou `www.` vers cette adresse : sans certificat valide, le SPA deviendrait inaccessible.
- [ ] **Aucun lot `GENERE` en attente de dépôt** sur `/paiements` : chaque lot généré est déposé et confirmé,
      ou passé en erreur. Un lot `GENERE` de **reliquat** confirmé après la mise à jour reste confirmable,
      mais ses versements, s'il fallait le passer en erreur, ne repartiraient qu'avec une preuve acceptée.
- [ ] **File vide** : en `QUEUE_CONNECTION=sync` (défaut cPanel), rien à vérifier ; en `database`,
      `SELECT COUNT(*) FROM jobs;` → `0`.
- [ ] **Profil `AGENT_FINANCIER` personnalisé ?** Dans phpMyAdmin :
      `SELECT COUNT(*) FROM role_permissions WHERE role = 'AGENT_FINANCIER';`
      `0` : le profil suit le défaut et recevra `paiements.preuves` tout seul. Plus de `0` : il a été
      personnalisé, il faudra cocher la permission à la main (étape 8).
- [ ] Heure creuse choisie, utilisateurs prévenus (10 à 15 minutes d'indisponibilité).

### 0.3 Prévenir les métiers (avant la mise en ligne)

- [ ] **Comptabilité** : les reliquats non encore payés attendront une preuve acceptée. Lister les missions
      concernées, à valider avec la comptabilité :

      ```sql
      SELECT m.objet, o.reference_semo, v.montant
      FROM versements v
      JOIN ordre_missions o ON o.id = v.ordre_mission_id
      JOIN missions m ON m.id = o.mission_id
      WHERE v.type = 'RELIQUAT' AND v.statut = 'EN_ATTENTE' AND v.montant > 0
      ORDER BY m.objet, o.reference_semo;
      ```

      Si un reliquat de cette liste doit être payé sans justificatif (dossier déjà contrôlé sur papier),
      la comptabilité **dépose la pièce au guichet** depuis la fiche OM puis l'accepte : c'est le chemin prévu,
      tracé à l'audit.
- [ ] **Agents** : message à diffuser après la mise en ligne, avec le lien `https://omsemo.anatt.bj/preuve`,
      la référence de l'OM et le matricule à saisir, les pièces acceptées (attestation V-SEMO, compte rendu,
      photos ; PDF, JPG, PNG, 5 fichiers de 5 Mo au plus).

---

## 1 · Sauvegarder

Comme au runbook, étape 1 :

- [ ] **Base** : phpMyAdmin, export personnalisé, **« Ajouter DROP TABLE / VIEW »**, gzip. Deux migrations sont
      jouées : ce dump sert au retour arrière.
- [ ] **`.env`** téléchargé.
- [ ] **Code actuel de l'API** : `app/`, `config/`, `database/`, `resources/`, `routes/` téléchargés (zip par le
      Gestionnaire de fichiers, *Compress*, puis téléchargement).
- [ ] **SPA actuel** : `public_html/` compressé et téléchargé (dont `.htaccess` et `runtime-config.js`).
- [ ] **`storage/app/settings.json`** et `storage/app/private/signatures/` téléchargés (hors base).
- [ ] `vendor/` actuel : rien à télécharger, il sera conservé sur le serveur en `vendor_old/` (étape 4).

---

## 2 · Vérifier le binaire PHP du Cron

Runbook, étape 3 : tâche ponctuelle
`/opt/cpanel/ea-php84/root/usr/bin/php -v > /home/anatt/php-version.log 2>&1`.

- [ ] `php-version.log` affiche **`PHP 8.4.x`**.
- [ ] Tâche supprimée.

---

## 3 · Mettre en maintenance

Obligatoire : le code et la base changent, et `vendor/` le plus souvent. Tâche Cron ponctuelle, **avec
`--render`** :

```bash
/opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan down --render="errors::503" > /home/anatt/maintenance.log 2>&1
```

- [ ] `maintenance.log` affiche `Application is now in maintenance mode.`
- [ ] `https://api-omsemo.anatt.bj/api/auth/me` répond **503**, et le SPA affiche son écran *Maintenance*.
- [ ] Tâche supprimée.

---

## 4 · Envoyer le code de l'API (et `vendor/`)

- [ ] FTP : envoyer `app/`, `config/`, `database/`, `resources/`, `routes/` dans `/home/anatt/anatt-api/`, en
      écrasant. Ne pas toucher à `.env`, `storage/`, `bootstrap/cache/` (vidé plus bas) ni `public_html/`.
- [ ] Contrôle : `anatt-api/database/migrations/` contient les deux fichiers `2026_12_02_*` et
      `anatt-api/app/Http/Controllers/Api/` contient `PortailPreuveController.php` et `PreuveController.php`.
- [ ] *(Si `vendor/` change)* FTP : déposer `vendor.zip` dans `/home/anatt/anatt-api/`, puis dans le
      Gestionnaire de fichiers (`UPLOAD-VENDOR.md` §4, étapes 2 à 6) :
  - [ ] renommer `vendor/` en **`vendor_old/`** ;
  - [ ] extraire `vendor.zip` dans `anatt-api/` ;
  - [ ] vérifier que `anatt-api/vendor/autoload.php` existe et que
        `anatt-api/vendor/symfony/http-kernel/Kernel.php` contient `const VERSION = '7.4.23';` ;
  - [ ] supprimer `vendor.zip`.
- [ ] Supprimer `anatt-api/bootstrap/cache/packages.php` et `services.php`, en gardant le dossier.
- [ ] **Vider le cache des PDF d'OM** : sélectionner le **contenu** de `anatt-api/storage/app/private/ordres/`
      puis *Delete* (garder le dossier). Le gabarit de l'OM porte désormais l'adresse du portail : un PDF resté en
      cache ne l'aurait pas. Ce dossier n'est qu'un cache, les PDF se régénèrent au premier téléchargement.

---

## 5 · Migrer, purger les caches et sortir de maintenance

### 5a · Lister les migrations (ne modifie rien)

Tâche ponctuelle :

```bash
/opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan migrate:status > /home/anatt/migrate-status.log 2>&1
```

- [ ] `migrate-status.log` montre **exactement deux** lignes `Pending` :
      `2026_12_02_090000_create_om_preuves_table` et `2026_12_02_120000_add_agent_id_to_users_table`.
      Toute autre ligne `Pending` = l'instance n'était pas au niveau du 04/11 : voir le *Prérequis*.
- [ ] Tâche supprimée.

### 5b · Migrer et sortir de maintenance

Tâche ponctuelle (même commande qu'au runbook, étape 5b) :

```bash
/opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan optimize:clear > /home/anatt/migration-run.log 2>&1 && /opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan migrate --force >> /home/anatt/migration-run.log 2>&1 && /opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan optimize:clear >> /home/anatt/migration-run.log 2>&1 && /opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan up >> /home/anatt/migration-run.log 2>&1
```

- [ ] `migration-run.log` liste les **deux migrations** en `DONE`.
- [ ] Le log se termine par **`Application is now live.`** S'il s'arrête avant, l'application reste en
      maintenance : lire l'erreur. Une `Class … not found` vient d'un `vendor/` incomplet (refaire l'étape 4).
      Un échec de migration : voir le *Retour arrière*.
- [ ] **Tâche supprimée** (sinon elle se rejoue toutes les cinq minutes).

> `optimize:clear` vide aussi le cache de la matrice des permissions : `paiements.preuves` est visible dès la
> prochaine connexion.

---

## 6 · Vérifier l'API avant de toucher au SPA

- [ ] `https://api-omsemo.anatt.bj/up` → **200**.
- [ ] `https://api-omsemo.anatt.bj/api/auth/me` → **401 en JSON** (`{"message":"Non authentifie."}`).
      Un 503 = toujours en maintenance (étape 5b) ; un 500 = voir `UPLOAD-VENDOR.md` §5.
- [ ] **Portail public** : `https://api-omsemo.anatt.bj/api/portail/ordre` (sans jeton) → **401 en JSON**,
      et non 404 : les nouvelles routes sont chargées.

---

## 7 · Mettre à jour le SPA

Runbook, étape 7 :

- [ ] **Supprimer** l'ancien `public_html/assets/` et `public_html/index.html`.
- [ ] Envoyer le contenu de `dist/` dans `public_html/`, **y compris `.htaccess`**, qui change. Dans le
      Gestionnaire de fichiers, *Settings › Show Hidden Files* pour le voir. Certains clients FTP masquent les
      fichiers commençant par un point : vérifier qu'il est bien envoyé.
- [ ] **Ne pas écraser `public_html/runtime-config.js`** : celui de `dist/` contient `apiUrl: ""`.
- [ ] `http://omsemo.anatt.bj` et `https://www.omsemo.anatt.bj` redirigent vers `https://omsemo.anatt.bj`.
- [ ] <kbd>Ctrl</kbd>+<kbd>F5</kbd> + navigation privée ; purger le cache LiteSpeed/Cloudflare le cas échéant.
- [ ] Onglet Réseau : les `assets/*.js` chargés portent les **nouveaux** hachages.

---

## 8 · Paramétrer (super administrateur)

- [ ] **Permission `paiements.preuves`** : *Administration › Matrice des permissions*, profil `AGENT_FINANCIER`.
      La case *Vérifier les preuves de mission (reliquat)* est cochée. Si le profil était personnalisé (étape 0.2), la
      cocher puis enregistrer (audit `ROLE_PERM_UPDATE`). Faire de même pour tout **rôle personnalisé** chargé
      de la vérification.
- [ ] **Rattacher les signataires et payeurs à leur fiche agent** : *Administration › Utilisateurs*, modifier
      le compte, champ *Fiche agent (facultatif)*, pour chaque compte `CONTROLEUR`, `DAF`, `DG` et `AGENT_FINANCIER` dont le titulaire peut être
      bénéficiaire d'une mission. Sans ce rattachement, l'application ne peut pas reconnaître la personne, et
      les règles « signataire », « payeur » et « vérificateur non bénéficiaire » ne s'appliquent pas à son compte.
- [ ] Les comptes `AGENT_FINANCIER` se déconnectent puis se reconnectent : le menu *Finances* affiche
      **Preuves de mission**.

---

## 9 · Recette (en lecture seule sur la production)

- [ ] Connexion en super administrateur, tableau de bord chargé ; parcours de fumée de la checklist (§05) :
      `/ordres`, `/missions`, `/etats`, `/paiements`, `/preuves` sans page blanche.
- [ ] **Portail** : ouvrir `https://omsemo.anatt.bj/preuve` en navigation privée : formulaire « Référence de
      l'OM » + « Matricule ». Saisir une référence existante avec un **mauvais** matricule : message unique
      d'identification erronée, sans dire lequel des deux est faux.
- [ ] **PDF de l'OM** : télécharger le PDF d'un OM dont le reliquat reste à payer : l'encadré « Preuve de
      mission — paiement du reliquat » donne l'adresse `https://omsemo.anatt.bj/preuve?om=…`. Une adresse en `api-omsemo` signale un `FRONTEND_URL` manquant (§0.2).
- [ ] **Aperçu des preuves avec la CSP de production** (dès qu'une preuve réelle est déposée) : *Preuves de
      mission › ouvrir une preuve* : l'image ou le PDF s'affiche dans le cadre. Un cadre vide avec, dans la
      console, `Refused to load … blob:` ou `violates the following Content Security Policy directive` = ancien
      `.htaccess` resté en place (étape 7).
- [ ] **Génération d'un lot de reliquat** (aperçu seulement, sans générer) : sur une mission dont les reliquats
      attendent une preuve, l'aperçu affiche « … reliquat(s) retenu(s) faute de preuve de mission acceptée » et ne les compte pas.
- [ ] **État général** : sur une mission dont les deux états sont validés, *Télécharger l'état général* : colonne
      « Payé le », versé, reste à payer et lots confirmés.
- [ ] Console du navigateur sans erreur rouge.

**Sur l'instance de recette uniquement** (ces contrôles créent ou modifient des données) :

- [ ] **Parcours complet d'une preuve** : sur le portail, s'identifier avec un OM et son matricule, déposer une
      image et un PDF (moins de 5 Mo chacun), certifier, puis noter le numéro de dépôt. Côté comptabilité :
      la preuve apparaît dans *À vérifier* ; l'accepter (référence, date, lieu). Le portail affiche alors
      l'étape suivante du reliquat.
- [ ] **Dépôt lourd** : déposer 5 fichiers de 4 à 5 Mo d'un coup : accepté. Un échec « n'a pas pu être
      téléversé » ou 413 = limites PHP trop basses (§0.2).
- [ ] **Refus** : refuser une preuve avec un motif ; le portail de l'agent l'affiche en tête.
- [ ] **Verrou du reliquat** : un reliquat sans preuve acceptée n'apparaît pas dans l'aperçu du lot ; après
      acceptation (et avance confirmée), il y entre.
- [ ] **Signataire non bénéficiaire** : rattacher un compte `CONTROLEUR` de test à la fiche d'un agent
      bénéficiaire d'un état en brouillon ; « Contrôler » est refusé avec un motif explicite.
- [ ] **Payeur non bénéficiaire** : même chose avec un compte `AGENT_FINANCIER` payé dans un lot : le bandeau
      « Vous êtes bénéficiaire de ce lot » s'affiche et la génération est refusée.
- [ ] **Vérificateur non bénéficiaire** : le même compte `AGENT_FINANCIER`, rattaché à sa fiche, ouvre une preuve
      de **son propre** OM et clique « Accepter » : refus « Vous êtes bénéficiaire de cet ordre de mission (OM …) :
      l’acceptation de sa preuve revient à une autre personne. » Même refus pour « Refuser » et « Supprimer ».
- [ ] **Imprimer l'état + preuves** sur un état des reliquats : un seul PDF, état puis pièces (A-1, A-2…).
- [ ] *(Facultatif)* Recette automatisée `scripts/recette/` (jamais contre la production) : la CI la joue déjà
      à chaque PR (297 contrôles au 02/12).

Checklist complète : [`checklist-post-deploiement.md`](checklist-post-deploiement.md), section
*06 › Preuves de mission et non-bénéficiaire (02/12/2026)*.

---

## 10 · Ménage

- [ ] Tout est bon → **supprimer `anatt-api/vendor_old/`** (s'il existe).
- [ ] Tâches Cron temporaires supprimées (étapes 2, 3, 5a, 5b) ; tâches permanentes (`schedule:run` ou
      `db:backup`, `queue:work` le cas échéant) toujours présentes.
- [ ] `/home/anatt/php-version.log`, `maintenance.log`, `migrate-status.log`, `migration-run.log` supprimés.
- [ ] Sauvegardes de l'étape 1 archivées hors du serveur.
- [ ] **Sauvegarde des fichiers** : `storage/app/private/preuves/` contient désormais des pièces
      justificatives. Comme les paraphes et les fichiers de paiement, elles **ne sont pas dans `db:backup`** :
      les inclure dans la sauvegarde régulière de `storage/` (cPanel › *Backup* ou copie périodique).
- [ ] Message aux agents envoyé (§0.3).
- [ ] Noter la date de mise à jour et le commit déployé (`8a31552` ou plus récent).

---

## Retour arrière

1. **Maintenance** : tâche ponctuelle `artisan down --render="errors::503"` (étape 3).
2. **Base** : les deux migrations sont additives. Tâche ponctuelle
   `artisan migrate:rollback --step=2 --force` (chemins complets, comme à l'étape 5b). Elle retire `om_preuves`,
   `etats_paiement.exclus` et `users.agent_id`. **Les preuves déposées entre-temps sont perdues** : n'y recourir
   que si l'application est inutilisable. Le dump de l'étape 1 n'est à réimporter qu'en cas d'échec du rollback.
3. **Code** : renvoyer `app/`, `config/`, `database/`, `resources/`, `routes/` sauvegardés. Le rollback doit
   être joué **avant**, car il a besoin des nouveaux fichiers de migration.
4. **`vendor/`** (s'il a été échangé) : supprimer `vendor/`, renommer `vendor_old/` en `vendor/`, supprimer
   `bootstrap/cache/packages.php` et `services.php`.
5. **SPA** : remettre le `public_html/` sauvegardé (dont `.htaccess`), sans toucher à `runtime-config.js`.
6. **Caches et sortie de maintenance** : tâche ponctuelle `artisan optimize:clear && artisan up`, puis vider à
   nouveau `storage/app/private/ordres/`.

> Revenir en arrière rouvre les défauts de paiement corrigés le 11/11 (confirmation d'un versement non payé) et
> la faille Symfony corrigée par la 7.4.23. À ne faire que pour rétablir le service.

---

## Dépannage propre à cette mise à jour

| Symptôme | Cause probable | Correction |
|---|---|---|
| Aperçu d'une preuve vide (image ou PDF), message CSP dans la console | Ancien `public_html/.htaccess` (CSP sans `blob:`) | Renvoyer le `.htaccess` du nouveau `dist/` (étape 7) |
| Dépôt refusé « n'a pas pu être téléversé », ou erreur 413 | `upload_max_filesize` / `post_max_size` trop bas | *MultiPHP INI Editor* (§0.2) |
| Portail : « Trop de tentatives : patientez une minute… » | 10 requêtes par minute et par IP (protection contre le balayage des références) | Attendre une minute. Plusieurs agents derrière la même connexion (même IP) se partagent ce quota |
| Le PDF de l'OM indique `api-omsemo…/preuve` | `FRONTEND_URL` absent du `.env` | Le renseigner, puis tâche `artisan optimize:clear` et vider `storage/app/private/ordres/` |
| Le PDF de l'OM ne mentionne pas le portail | PDF resté en cache (l'encadré n'apparaît que si le reliquat est positif) | Vider `storage/app/private/ordres/` (étape 4) |
| *Preuves de mission* absent du menu de la comptabilité | Profil `AGENT_FINANCIER` personnalisé, ou session ouverte avant la mise à jour | Cocher `paiements.preuves` (étape 8), puis se reconnecter |
| Un reliquat attendu n'apparaît pas dans l'aperçu du lot | Pas de preuve acceptée, OM absent de l'état des reliquats, ou avance non confirmée | Comportement voulu : l'aperçu en donne le motif. Accepter la preuve ou déposer au guichet |
| SPA inaccessible, redirections sans fin | Certificat absent sur `omsemo.anatt.bj` (nouvelle redirection HTTPS du `.htaccess`) | Relancer AutoSSL ; en attendant, remettre l'ancien `.htaccess` |
