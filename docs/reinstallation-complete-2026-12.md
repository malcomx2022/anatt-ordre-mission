# Réinstallation complète de l'instance en ligne — décembre 2026

> **Objet** : repartir de zéro sur l'hébergement cPanel. On archive l'instance en place, on efface la base et
> les fichiers de l'application, puis on réinstalle `main` à neuf (commit de référence indiqué au §1) avec une base vide :
> super administrateur, 4 zones et barème officiel, **aucune donnée de démonstration**.
>
> **Contexte** : compte cPanel `anatt`, **pas d'accès SSH**, tâches Cron disponibles, PHP **8.4.x 64 bits**.
> SPA sur `https://omsemo.anatt.bj` (`public_html/`), API sur `https://api-omsemo.anatt.bj`
> (`/home/anatt/anatt-api/`, racine du sous-domaine `anatt-api/public`).
>
> Ce guide remplace, pour une réinstallation, les §1 à §9 de [`DEPLOY-CPANEL.md`](../DEPLOY-CPANEL.md) (première
> installation), auxquels il renvoie pour le détail. Il **ne s'applique pas** à une simple mise à jour
> ([`runbook-mise-a-jour-cron.md`](runbook-mise-a-jour-cron.md)). Cases à cocher, dans l'ordre.
> Version imprimable du jour J (3 pages A4) : [`checklist-jour-j-reinstallation-2026-12.pdf`](checklist-jour-j-reinstallation-2026-12.pdf)
> (source modifiable : `checklist-jour-j-reinstallation-2026-12.html`).
>
> **Revue préalable** : la version réinstallée intègre les correctifs de la revue du 07/12/2026
> ([`revue-projet-2026-12.md`](revue-projet-2026-12.md)) : verrous anti-double-paiement, validation OM par OM
> fermée en production, audit des agents, auto-modification des comptes bloquée, quota du portail des preuves.

---

## Ce que la réinstallation efface et ce qu'elle garde

| Élément | Sort | Remarque |
|---|---|---|
| Base `anatt_missions` | **Effacée** (supprimée puis recréée) | Agents, missions, OM, états signés, lots, versements, preuves, audit, comptes, matrice des permissions |
| `anatt-api/` (code, `vendor/`, `.env`) | **Effacé** puis réinstallé | Nouvelle `APP_KEY` (voir l'encadré ci-dessous) |
| `anatt-api/storage/` | **Effacé** | Réglages (`settings.json`), paraphes, PDF, fichiers de paiement, pièces justificatives, sauvegardes, logs |
| `public_html/` | **Vidé** puis réinstallé | Sauf `.well-known/` et `cgi-bin/` |
| Tâches Cron | **Supprimées** puis recréées | |
| Domaines, sous-domaine, DNS, certificats AutoSSL, comptes FTP et e-mail | **Conservés** | Rien à refaire |

> ### ⚠️ Avant de commencer : les données en ligne sont-elles réelles ?
>
> Si l'instance a servi en **production réelle** (états signés par le DG, lots confirmés, retenues constatées),
> ces données sont des **pièces comptables** : l'archive de l'étape 2 est alors à conserver selon les règles
> d'archivage de la DAF, et la décision de repartir de zéro doit être validée par elle. Les fichiers de paiement
> déjà déposés chez MTN/Moov ne doivent **pas** être ressaisis dans la nouvelle instance comme s'ils étaient à payer.
>
> **Gardez l'ancien `.env` avec l'archive.** Son `APP_KEY` est indispensable pour relire l'archive :
> il signe les scellés HMAC des états de paiement et chiffre le mot de passe SMTP de `settings.json`.
> Restaurer un jour l'ancienne base avec une autre clé ferait apparaître tous les états signés comme altérés.

---

## 0. Préparer les artefacts (sur votre PC, avant le jour J)

Prérequis locaux : **PHP 8.4.x 64 bits** (pas 8.5), Composer, **Node 22** (ou 20.19+), Git.

### 0.1 Partir d'une copie propre de `main`

Ne construisez **pas** depuis votre dossier de travail : son `storage/` contient vos logs, vos sauvegardes et
votre `settings.json` de développement, et son `.env` partirait avec. Clonez `main` dans un dossier neuf :

```powershell
cd C:\
git clone --depth 1 --branch main https://github.com/malcomx2022/anatt-ordre-mission.git anatt-deploy
cd C:\anatt-deploy
git log -1 --format="%h %s"
```

- [ ] Le commit affiché est `788fc11 Merge pull request #225…` ou plus récent, avec une CI verte (§1). Notez-le.

### 0.2 Construire l'API

```powershell
cd C:\anatt-deploy\backend
composer install --no-dev --optimize-autoloader --no-interaction
php artisan key:generate --show
```

- [ ] `composer install` se termine sans erreur de plate-forme (il refuse PHP 8.5 : c'est voulu, cf. `DEPLOY-CPANEL.md` §4).
- [ ] La clé `base64:...` affichée est **copiée dans votre gestionnaire de mots de passe** : elle ira dans le `.env`
      (étape 5). Ne la mettez dans aucun fichier du dépôt.

Fabriquez l'archive de l'API avec le `tar` de Windows (il écrit des `/`, contrairement à certaines versions de
`Compress-Archive`, cf. `UPLOAD-VENDOR.md` §2) :

```powershell
cd C:\anatt-deploy\backend
tar -a -c -f ..\anatt-api.zip app bootstrap config database public resources routes storage vendor artisan composer.json composer.lock .env.production.example
```

- [ ] `anatt-api.zip` fait plusieurs dizaines de Mo et contient `vendor/autoload.php` :
      ```powershell
      tar -t -f ..\anatt-api.zip | Select-String -SimpleMatch "vendor/autoload.php"
      ```
- [ ] Il ne contient **ni** `.env` **ni** `tests/` (le clone neuf n'a pas de `.env` ; `tests/` n'est pas listé).

### 0.3 Construire le SPA

Au choix :

- **Build local** :
  ```powershell
  cd C:\anatt-deploy\frontend
  npm ci
  npm run build
  tar -a -c -f ..\spa.zip -C dist .
  ```
- **Artefact de la CI** : GitHub › *Actions* › dernier run **vert** de `main` sur le commit du §1 › artefact
  **`frontend-dist`**. Son contenu est celui de `dist/`.

- [ ] L'archive contient `index.html`, `assets/`, `runtime-config.js` **et `.htaccess`** (fichier caché) :
      ```powershell
      tar -t -f ..\spa.zip | Select-String "htaccess|runtime-config|index.html"
      ```

> Le `.htaccess` du SPA écrit en dur `https://omsemo.anatt.bj` (redirection HTTPS) et `https://api-omsemo.anatt.bj`
> (CSP `connect-src`). Si les domaines changent, modifiez ces deux lignes avant l'envoi.

### 0.4 Préparer les valeurs du `.env`

Réunissez, hors ligne : mot de passe MySQL (nouveau, étape 3.4), identifiants SMTP, adresse et **mot de passe du
super administrateur** (≥ 12 caractères, propre à ce compte), compte payeur MTN confirmé par la DAF (`MTN_COMPTE`).

---

## 1. Version livrée

| | |
|---|---|
| Commit de référence | `main` à `788fc11` ou plus récent, **fusion de la revue du 07/12/2026 comprise** (CI **verte** sur ce commit : Lint, Pest, Pest MySQL, Vitest, Playwright, Recette, Build) |
| Migrations | **36** (toutes jouées sur la base vide) |
| Seeders joués en production | `UserSeeder` (super admin seul), `ZoneSeeder` (4 zones), `BaremeSeeder` (45 taux) |
| Données de démonstration | **Aucune** : `DatabaseSeeder` ne les joue qu'en `local`/`testing` ; `NiveauxDemoSeeder` et `DemoCircuitSeeder` refusent la production |

- [ ] La CI de `main` est verte sur le commit cloné (GitHub › *Actions*, ou demander le résultat avant le jour J).
- [ ] `backend/.env.production.example` du clone contient `WORKFLOW_VALIDATION_PAR_OM=false` (sinon la revue
      n'est pas fusionnée : ne déployez pas).

---

## 2. Archiver l'instance en place (non négociable)

Tout se télécharge **sur votre PC** et sur un second support. Rien n'est effacé tant que cette étape n'est pas cochée.

- [ ] **Base** : phpMyAdmin › `anatt_missions` › *Exporter* › *Personnalisée* › cocher **« Ajouter DROP TABLE »**,
      compression **gzip** › *Exécuter*. Fichier `archive-anatt_missions-AAAA-MM-JJ.sql.gz`.
- [ ] **API complète** : Gestionnaire de fichiers › `/home/anatt/` › clic droit sur `anatt-api` › *Compress* (Zip) ›
      `archive-anatt-api-AAAA-MM-JJ.zip`, puis *Download*. Elle contient le `.env` (`APP_KEY`), `storage/`
      (réglages, paraphes, PDF, fichiers de paiement, **pièces justificatives** `storage/app/private/preuves/`,
      sauvegardes `storage/app/backups/`).
      Si l'archive est trop lourde, compressez au moins `anatt-api/.env` et `anatt-api/storage/`.
- [ ] **SPA** : `public_html/` › tout sélectionner › *Compress* › `archive-public_html-AAAA-MM-JJ.zip` › *Download*.
- [ ] **Tâches Cron** : cPanel › *Cron Jobs* › recopiez les lignes existantes dans un fichier texte de l'archive.
- [ ] **Gestionnaire PHP du sous-domaine** : ouvrez `anatt-api/public/.htaccess`. S'il contient un bloc
      `# php -- BEGIN cPanel-generated handler, do not edit`, notez-le : il fixe la version PHP du sous-domaine
      (*MultiPHP Manager*) et disparaîtra avec le dossier (voir étape 5.4).
- [ ] Les archives s'ouvrent sur le PC (au moins une vérification : le `.sql.gz` se décompresse, le zip se liste).

---

## 3. Mettre hors ligne et effacer

Prévenez les utilisateurs : l'application est indisponible de cette étape à la fin de l'étape 8.

### 3.1 Couper les tâches Cron

- [ ] cPanel › *Cron Jobs* : **supprimez toutes** les tâches visant `anatt-api` (planificateur, sauvegarde, file).
      Une tâche oubliée tournerait sur un dossier vide ou à moitié envoyé.

### 3.2 Vider le SPA

- [ ] Gestionnaire de fichiers › `public_html/` › *Settings* › cocher **Show Hidden Files**.
- [ ] Supprimez **tout sauf** `.well-known/` (validation AutoSSL) et `cgi-bin/` (s'il existe).
- [ ] `https://omsemo.anatt.bj` ne sert plus l'application (page vide ou 403) : les utilisateurs ne peuvent plus saisir.

### 3.3 Effacer l'API

- [ ] Gestionnaire de fichiers › `/home/anatt/` › supprimez le dossier **`anatt-api`** (et videz la corbeille
      si le Gestionnaire en propose une : `.trash/`).
- [ ] Supprimez aussi, dans `/home/anatt/`, les **logs des anciennes tâches** (`migration*.log`, `maintenance.log`,
      `restore.log`, `seed*.log`…) : certains peuvent contenir des mots de passe temporaires.
- [ ] Recréez un dossier **vide** `/home/anatt/anatt-api/` (la racine du sous-domaine `anatt-api/public`
      sera recréée par l'extraction ; le réglage du sous-domaine dans cPanel n'est pas touché).

### 3.4 Supprimer et recréer la base

- [ ] cPanel › *MySQL® Databases* › *Current Databases* : **Delete** `anatt_missions`.
- [ ] *Create New Database* : `missions` → `anatt_missions`.
- [ ] *Current Users* : changez le mot de passe de `anatt_oms` (*Change Password*, mot de passe fort, gardé
      pour l'étape 5). Supprimez les autres utilisateurs MySQL qui n'ont plus d'usage.
- [ ] *Add User To Database* : `anatt_oms` → `anatt_missions`, **ALL PRIVILEGES**.
- [ ] phpMyAdmin › `anatt_missions` : la base est **vide** (aucune table).

---

## 4. Contrôler l'hébergement

- [ ] cPanel › *Select PHP Version* (ou *MultiPHP Manager* pour `api-omsemo.anatt.bj`) : **PHP 8.4**, 64 bits.
- [ ] Extensions actives : `mbstring, openssl, pdo_mysql, tokenizer, xml, dom, simplexml, xmlreader, xmlwriter, ctype,
      json, iconv, fileinfo, gd, zip, zlib, bcmath, curl` (`DEPLOY-CPANEL.md` §4).
- [ ] *MultiPHP INI Editor* : `upload_max_filesize` ≥ **5M**, `post_max_size` ≥ **30M**, `max_file_uploads` ≥ **5**
      (dépôt des preuves), `memory_limit` ≥ 256M, `max_execution_time` ≥ 120.
- [ ] Tâche Cron de contrôle (« Once Per Five Minutes », supprimée après son passage) :
      ```bash
      /opt/cpanel/ea-php84/root/usr/bin/php -v > /home/anatt/install.log 2>&1
      ```
      `install.log` affiche `PHP 8.4.x`.
- [ ] *SSL/TLS Status* : certificats valides pour `omsemo.anatt.bj` **et** `api-omsemo.anatt.bj` (sinon *Run AutoSSL*).

---

## 5. Installer l'API

### 5.1 Envoyer et extraire

- [ ] FTP : déposez `anatt-api.zip` dans `/home/anatt/anatt-api/`.
- [ ] Gestionnaire de fichiers › clic droit › *Extract* › destination `/home/anatt/anatt-api/`.
- [ ] Vérifiez : `anatt-api/vendor/autoload.php`, `anatt-api/artisan`, `anatt-api/public/index.php`,
      `anatt-api/public/.htaccess` existent ; **aucun** fichier nommé `vendor\…` à la racine (`UPLOAD-VENDOR.md` §5).
- [ ] Supprimez `anatt-api.zip` du serveur.
- [ ] Droits en écriture (755 récursif) sur `anatt-api/storage/` et `anatt-api/bootstrap/cache/`.

### 5.2 Créer le `.env`

Gestionnaire de fichiers › `anatt-api/` › copiez `.env.production.example` en **`.env`**, puis *Edit* :

- [ ] `APP_KEY=` la clé de l'étape 0.2 ; `APP_ENV=production` ; `APP_DEBUG=false`.
- [ ] `APP_URL=https://api-omsemo.anatt.bj` ; `FRONTEND_URL=https://omsemo.anatt.bj` ; `APP_TIMEZONE=Africa/Porto-Novo`.
- [ ] `DB_DATABASE=anatt_missions`, `DB_USERNAME=anatt_oms`, `DB_PASSWORD=` (étape 3.4).
- [ ] `CORS_ALLOWED_ORIGINS=https://omsemo.anatt.bj` (sans `/` final).
- [ ] `DB_DUMP_BINARY` / `DB_RESTORE_BINARY` : chemins de `mysqldump` / `mysql` de l'hébergeur (souvent `/usr/bin/…`).
- [ ] Bloc `MAIL_*` (SMTP de l'hébergeur).
- [ ] `MTN_COMPTE=` valeur confirmée par la DAF ; `WORKFLOW_SEPARATION_TACHES=true`.
- [ ] **`WORKFLOW_VALIDATION_PAR_OM=false`** (valeur du modèle, à garder) : toute mission passe par l'état des
      avances (contrôle → visa DAF → validation DG). Le circuit OM par OM n'existe que pour la reprise de données
      anciennes ; une base neuve n'en a pas.
- [ ] `SUPERADMIN_NAME`, `SUPERADMIN_EMAIL` et **`SUPERADMIN_PASSWORD`** (décommentez la ligne). Sans ce mot de passe,
      le seeder échoue en production : c'est voulu.
- [ ] Aucun bloc `CONTROLEUR_*`, `DAF_*`, `DG_*` n'est nécessaire (comptes créés à l'écran, étape 7.3).
- [ ] Enregistrez, puis vérifiez que le fichier s'appelle bien `.env` (Show Hidden Files).

### 5.3 Créer le schéma et le socle

Une seule tâche Cron (« Once Per Five Minutes »), **supprimée dès son passage** :

```bash
/opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan optimize:clear > /home/anatt/install.log 2>&1 && /opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan migrate --force --seed >> /home/anatt/install.log 2>&1 && /opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan migrate:status >> /home/anatt/install.log 2>&1
```

- [ ] `install.log` : 36 migrations `DONE`, puis `UserSeeder`, `ZoneSeeder`, `BaremeSeeder` `DONE`, puis un
      `migrate:status` où **tout est `Ran`**. Aucune ligne `AgentSeeder` ni `MissionSeeder` (pas de démo en production).
- [ ] La tâche Cron est **supprimée**.
- [ ] phpMyAdmin : `users` = **1** ligne (le SUPER_ADMIN), `zones_geographiques` = 4, `baremes` = 45, `agents` = 0.
- [ ] **Retirez `SUPERADMIN_PASSWORD` du `.env`** (remettez la ligne en commentaire) : il n'est lu que par le seeder.

> Échec « SUPERADMIN_PASSWORD doit être défini » : le `.env` n'a pas été lu (nom du fichier, ligne restée en
> commentaire). Échec d'accès MySQL : identifiants ou privilèges (étape 3.4). Corrigez, **supprimez les tables
> créées** (phpMyAdmin › tout cocher › *Supprimer*) et relancez la tâche.

### 5.4 Vérifier l'API

- [ ] `https://api-omsemo.anatt.bj/up` → **200**.
- [ ] `https://api-omsemo.anatt.bj/api/auth/me` → **401** en JSON (`{"message":"Non authentifie."}`).
- [ ] `https://api-omsemo.anatt.bj/api/portail/ordre` → **401** en JSON.
- [ ] `https://api-omsemo.anatt.bj/.env` → **404** (le `.env` est hors de la racine web).
- [ ] Une page **500** avec « Your Composer dependencies require a PHP version ">= 8.4.0" » : la version PHP du
      sous-domaine est retombée. Réglez *MultiPHP Manager* › `api-omsemo.anatt.bj` › **PHP 8.4** : cPanel réécrit
      lui-même son bloc dans `public/.htaccess` (celui noté à l'étape 2).

---

## 6. Installer le SPA

- [ ] FTP : déposez `spa.zip` dans `public_html/` › *Extract* dans `public_html/` › supprimez `spa.zip`.
- [ ] Show Hidden Files : `public_html/.htaccess` est présent (sans lui : pas de redirection HTTPS, pas de CSP,
      et toute URL profonde comme `/ordres` répond 404).
- [ ] `public_html/runtime-config.js` contient `apiUrl: "https://api-omsemo.anatt.bj"` (sinon, éditez-le).
- [ ] `https://omsemo.anatt.bj` → écran de connexion (logo, favicon) ; `http://omsemo.anatt.bj` et
      `https://www.omsemo.anatt.bj` redirigent vers `https://omsemo.anatt.bj`.
- [ ] `https://omsemo.anatt.bj/preuve` → portail public des preuves (sans connexion).
- [ ] Rechargement (F5) sur `https://omsemo.anatt.bj/ordres` → l'application, pas un 404.

---

## 7. Paramétrer (super administrateur)

Connectez-vous avec le SUPER_ADMIN. Ordre conseillé : chaque étape s'appuie sur la précédente.

### 7.1 Paramètres système (*Administration › Paramètres*)

- [ ] Nom de l'application, **part de l'avance** (70 % par défaut), **exercice** (année, mois de début).
- [ ] Opérateurs MTN / Moov ouverts ; types de notifications.
- [ ] Sécurité : durée de session, tentatives de connexion, journal des connexions échouées.
      **HTTPS forcé** : à cocher seulement une fois l'étape 6 vérifiée en HTTPS.
- [ ] *Messagerie* : serveur SMTP (ou laisser vide pour le `MAIL_*` du `.env`), expéditeur, puis
      **« Envoyer un e-mail de test »** → reçu.

### 7.2 Signataires (*Administration › Signatures*)

- [ ] Nom et fonction du Contrôleur, du DAF et du DG ; **paraphe** de chacun (image).
      Les paraphes de l'ancienne instance sont dans l'archive (`storage/app/private/signatures/`) si on les réutilise.

### 7.3 Comptes utilisateurs (*Administration › Utilisateurs › Nouveau*)

- [ ] Un compte nominatif par personne et par profil (ADMIN, GESTIONNAIRE_OM, AGENT_FINANCIER, CONTROLEUR, DAF, DG,
      LECTEUR). Le mot de passe saisi est **temporaire** : son titulaire doit le changer à sa première connexion.
- [ ] Un **second SUPER_ADMIN** de secours (il en faut toujours un actif ; perdre l'unique compte bloque l'administration).
      Il sert aussi à corriger le premier : **personne ne modifie son propre profil**, ni la fiche agent déjà
      rattachée à son propre compte (refus 422, revue du 07/12/2026).
- [ ] Aucun compte de démonstration (`admin@`, `gestion@`… avec `password`) n'existe : la liste ne montre que vos comptes.
- [ ] *Matrice des permissions* : profils au défaut (aucune personnalisation héritée de l'ancienne instance).

### 7.4 Référentiels

- [ ] *Taux per diem* : le barème seedé (45 taux) est confronté au barème officiel en vigueur ; corrigez à l'écran si besoin.
- [ ] *Personnel › Importer* : référentiel des agents à partir du modèle `docs/modele-import-agents.xlsx`
      (matricule, catégorie, téléphone **national à 10 chiffres débutant par 01**, opérateur cohérent avec le numéro).
      Le rapport d'import doit être sans erreur ; sinon corrigez le fichier et réimportez (rollback complet en cas d'erreur).
- [ ] *Administration › Utilisateurs* : pour chaque compte qui est aussi un agent (signataires, comptables…), renseignez
      sa **fiche agent** (`agent_id`) : c'est elle qui applique la règle « on ne signe, ne paie ni ne vérifie pour
      soi-même ». Faites-le **depuis un autre compte administrateur** : une fiche rattachée par erreur à son propre
      compte ne peut plus être changée par soi-même.
- [ ] *Audit* : l'import des agents apparaît (`IMPORT_AGENTS`) ; chaque modification ultérieure d'une fiche
      (téléphone, opérateur…) y sera tracée (`UPDATE_AGENT`).

### 7.5 Tâches planifiées

- [ ] cPanel › *Cron Jobs* : **une** tâche chaque minute (sauvegarde quotidienne à 02:00 et purge des jetons) :
      ```bash
      * * * * *  /opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan schedule:run >> /dev/null 2>&1
      ```
- [ ] *Administration › Sauvegardes* › **Créer une sauvegarde** → un fichier `.sql.gz` apparaît. En cas d'échec
      (`exec()` désactivé, `mysqldump` introuvable), corrigez `DB_DUMP_BINARY` ou repliez-vous sur l'export
      phpMyAdmin régulier, et supprimez alors la tâche ci-dessus.
- [ ] Le lendemain : une sauvegarde datée de 02:00 existe dans l'écran *Sauvegardes*.

---

## 8. Recette de mise en service

Ne créez **pas** de mission fictive en production : la référence SEMO est unique, l'audit ne s'efface pas, et une
mission ne se supprime pas. La première mission **réelle** sert de recette, suivie pas à pas :

- [ ] Connexion de chaque profil : menu conforme (aucun lien menant à un 403), changement du mot de passe temporaire imposé.
- [ ] *Retranscription* (GESTIONNAIRE_OM) de la première mission SEMO : per diem calculé conforme au barème et à la règle
      des 12 h ; référence SEMO déjà utilisée refusée.
- [ ] *État des avances* : récapitulatif, numéro de registre, contrôle → visa DAF → validation DG ; les notifications
      arrivent (cloche et e-mail) ; PDF de l'état signé (paraphes) ; PDF de l'OM avec les mêmes signatures.
- [ ] *Paiements* (AGENT_FINANCIER) : aperçu, génération MTN `.txt` / Moov `.xlsx`, fichier **contrôlé à l'œil**
      (en-tête `HDR,{MTN_COMPTE},…`, numéros `229…`, montants) **avant** dépôt sur la plateforme ; confirmation après dépôt.
- [ ] *Preuves* : un agent dépose sur `https://omsemo.anatt.bj/preuve` (référence de l'OM + matricule) ; l'aperçu
      s'affiche dans *Preuves de mission* (image et PDF — sinon CSP, cf. `docs/checklist-post-deploiement.md`) ;
      acceptation ; état des reliquats ; fichiers reliquat.
- [ ] *Rapports* et *Audit* : la mission et les paiements y figurent.
- [ ] Fiche d'un OM `IMPORTE` : **aucun bouton « Valider »** (validation OM par OM fermée) ; seul l'état des
      avances fait passer les OM à `VALIDE`.

Checklist détaillée : [`checklist-post-deploiement.md`](checklist-post-deploiement.md) §01 à §05.

---

## 9. Après la mise en service

- [ ] Rangez l'archive de l'étape 2 (base, `anatt-api`, `public_html`, ancien `.env`) sur **deux supports**,
      hors du serveur, avec la date et le motif de la réinstallation.
- [ ] Supprimez `/home/anatt/install.log` (et tout autre log de tâche ponctuelle).
- [ ] Planifiez une copie régulière de `anatt-api/storage/` (cPanel › *Backup*, ou compression + téléchargement) :
      `db:backup` ne sauvegarde que la base ; réglages, paraphes, PDF et **pièces justificatives** vivent sur le disque.
- [ ] Notez dans le registre d'exploitation : date, commit déployé, nouvelle `APP_KEY` conservée où, comptes créés.

---

## Retour arrière

Tant que l'étape 2 a été faite, l'ancienne instance se remet en place :

1. Supprimez le nouveau `anatt-api/` et videz `public_html/` (sauf `.well-known/`, `cgi-bin/`).
2. Extrayez `archive-anatt-api-….zip` dans `/home/anatt/` (il recrée `anatt-api/` avec son **ancien `.env`**) et
   `archive-public_html-….zip` dans `public_html/`.
3. phpMyAdmin › `anatt_missions` › supprimez toutes les tables › *Importer* `archive-anatt_missions-….sql.gz`.
4. Remettez dans l'ancien `.env` le mot de passe MySQL actuel de `anatt_oms` (changé à l'étape 3.4).
5. Tâche Cron ponctuelle `artisan optimize:clear`, puis recréez les tâches Cron notées à l'étape 2.
6. Vérifiez `/up`, la connexion et un état signé (scellé intact).

---

## Dépannage

| Symptôme | Cause probable | Remède |
|---|---|---|
| `/up` en 500, « Composer dependencies require a PHP version » | PHP du sous-domaine ≠ 8.4 | *MultiPHP Manager* › 8.4 (étape 5.4) |
| `/up` en 500, « No application encryption key » | `APP_KEY` vide ou `.env` mal nommé | Étape 5.2, puis tâche `artisan optimize:clear` |
| `/up` en 500, « Permission denied » sur `storage/` | Droits | 755 récursif sur `storage/` et `bootstrap/cache/` |
| Connexion : erreur réseau / CORS dans la console | `CORS_ALLOWED_ORIGINS` ou `runtime-config.js` | Étapes 5.2 et 6, puis `optimize:clear` |
| Connexion refusée pour le SUPER_ADMIN | Mot de passe du seeder mal saisi | Corriger `SUPERADMIN_PASSWORD`, tâche `artisan db:seed --class=UserSeeder --force`, puis retirer la ligne |
| `/ordres` en 404 au rechargement | `.htaccess` du SPA absent | Étape 6 (fichier caché) |
| Aperçu des preuves vide | CSP du `.htaccess` ancienne ou modifiée | `img-src … blob:` et `frame-src 'self' blob:` (`docs/checklist-post-deploiement.md`) |
| Dépôt de preuve refusé, erreur 413 | Limites PHP d'envoi | Étape 4 (*MultiPHP INI Editor*) |
| Liens des e-mails vers `api-omsemo…` | `FRONTEND_URL` absent | Étape 5.2 |
| « La validation OM par OM est désactivée » | Comportement voulu en production | Établir l'état des avances de la mission |
| « Vous ne pouvez pas modifier votre propre profil » | Garde-fou (revue du 07/12) | Le faire depuis un autre compte administrateur (second SUPER_ADMIN) |
| Un onglet ouvert avant la mise en ligne se recharge seul | Fragments de l'ancienne version supprimés | Normal, une seule fois |
| Sauvegarde impossible depuis l'écran | `exec()` désactivé ou binaire introuvable | `DB_DUMP_BINARY` (chemin complet) ou export phpMyAdmin |
