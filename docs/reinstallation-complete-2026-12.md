# Réinstallation complète de l'instance en ligne — décembre 2026

> **Objet** : repartir de zéro sur l'hébergement cPanel. On archive l'instance en place, on efface la base et
> les fichiers de l'application, puis on réinstalle `main` à neuf (commit de référence indiqué au §1) avec une base vide :
> super administrateur, 4 zones et barème officiel, **aucune donnée de démonstration**.
>
> **Contexte** (constaté sur le serveur lors de la réinstallation du 10/12/2026) : compte cPanel `anatt`
> **partagé** (85 sous-domaines, 12 bases), **pas d'accès SSH**, tâches Cron disponibles. PHP **8.4.28** CLI
> (CloudLinux, **sans MultiPHP**), binaire des tâches Cron **`/usr/local/bin/php`**.
> SPA sur `https://omsemo.anatt.bj` (racine **`/home/anatt/omsemo.anatt.bj/`**), API sur `https://api-omsemo.anatt.bj`
> (`/home/anatt/anatt-api/`, racine du sous-domaine `anatt-api/public`). Base `anatt_missions`, utilisateur MySQL
> **dédié** `anatt_oms` (droits sur cette seule base).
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
>
> *Corrigé le 10/12/2026 après la réinstallation* : la première version de ce guide visait `public_html/` pour le SPA
> et faisait changer le mot de passe d'un utilisateur MySQL ; suivies à la lettre, ces deux consignes auraient cassé
> d'autres sites du compte. Elles ont été évitées sur le terrain et sont corrigées ci-dessous.

> ### ⛔ Compte partagé : ce qu'on ne touche jamais
>
> - **Ne jamais vider ni modifier `public_html/`** : c'est la racine du site principal `anatt.bj` et de 8 autres
>   sous-domaines. Le SPA n'y est pas : il vit dans `/home/anatt/omsemo.anatt.bj/`.
> - **Ne jamais changer le mot de passe de `anatt_ulrichs`** : cet utilisateur MySQL sert 11 autres bases. Ne supprimez
>   aucun utilisateur MySQL ni aucune base autre que `anatt_missions`.
> - **Ne toucher à aucune tâche Cron qui ne vise pas `anatt-api`** (la sauvegarde Softaculous d'un autre site, par exemple).
> - **Ne pas changer la version de *Sélectionner une version de PHP*** sans vérifier les autres sites : sans MultiPHP,
>   ce réglage n'est pas propre au sous-domaine de l'API.

---

## Ce que la réinstallation efface et ce qu'elle garde

| Élément | Sort | Remarque |
|---|---|---|
| Base `anatt_missions` | **Effacée** (supprimée puis recréée) | Agents, missions, OM, états signés, lots, versements, preuves, audit, comptes, matrice des permissions |
| `anatt-api/` (code, `vendor/`, `.env`) | **Effacé** puis réinstallé | Nouvelle `APP_KEY`, générée sur le serveur (étape 5.3 ; voir l'encadré ci-dessous) |
| `anatt-api/storage/` | **Effacé** | Réglages (`settings.json`), paraphes, PDF, fichiers de paiement, pièces justificatives, sauvegardes, logs |
| `/home/anatt/omsemo.anatt.bj/` (SPA) | **Vidé** puis réinstallé | Sauf `.well-known/` et `cgi-bin/` |
| `public_html/` | **Jamais touché** | Site `anatt.bj` et 8 autres sous-domaines |
| Tâches Cron visant `anatt-api` | **Supprimées** puis recréées | Les autres tâches du compte restent en place |
| Utilisateur MySQL `anatt_oms` | **Conservé** (créé s'il n'existe pas) | Son mot de passe ne change pas ; `anatt_ulrichs` n'est jamais touché |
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

> **Deux contraintes du serveur** fixent la forme des envois :
>
> - son **antivirus rejette tout zip contenant du JavaScript** (signature `Sanesecurity.Foxhole.JS_Zip_20.UNOFFICIAL`) :
>   le SPA ne s'envoie **pas** en zip, mais fichier par fichier (étape 6) ;
> - une archive téléversée ne doit pas dépasser **10 Mo par envoi** : l'archive de l'API (sans JavaScript, acceptée par
>   l'antivirus) est découpée en plusieurs zips.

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
```

- [ ] `composer install` se termine sans erreur de plate-forme (il refuse PHP 8.5 : c'est voulu, cf. `DEPLOY-CPANEL.md` §4).

> **Pas d'`APP_KEY` à préparer** : la tâche Cron d'installation la génère sur le serveur et l'écrit dans le `.env`
> (étape 5.3). Elle ne transite ainsi par personne.

Fabriquez les archives de l'API avec le `tar` de Windows (il écrit des `/`, contrairement à certaines versions de
`Compress-Archive`, cf. `UPLOAD-VENDOR.md` §2), en lots de moins de 10 Mo : le code d'un côté, `vendor/` découpé
par groupes de dossiers de l'autre.

```powershell
cd C:\anatt-deploy\backend
Remove-Item ..\api-*.zip -ErrorAction SilentlyContinue
tar -a -c -f ..\api-1-code.zip app bootstrap config database public resources routes storage artisan composer.json composer.lock .env.production.example vendor/autoload.php
$n = 2; $lot = @(); $taille = 0
foreach ($d in Get-ChildItem vendor -Directory) {
  $t = (Get-ChildItem $d.FullName -Recurse -File -Force | Measure-Object Length -Sum).Sum
  if ($lot.Count -and $taille + $t -gt 20MB) { tar -a -c -f "..\api-$n-vendor.zip" $lot; $n++; $lot = @(); $taille = 0 }
  $lot += "vendor/$($d.Name)"; $taille += $t
}
tar -a -c -f "..\api-$n-vendor.zip" $lot
Get-ChildItem ..\api-*.zip | Select-Object Name, @{n='Mo'; e={[math]::Round($_.Length / 1MB, 1)}}
```

- [ ] Chaque `api-*.zip` fait **moins de 10 Mo**. Sinon, remplacez `20MB` par `12MB` et relancez le bloc.
- [ ] `api-1-code.zip` contient `vendor/autoload.php` :
      ```powershell
      tar -t -f ..\api-1-code.zip | Select-String -SimpleMatch "vendor/autoload.php"
      ```
- [ ] Les archives ne contiennent **ni** `.env` **ni** `tests/` (le clone neuf n'a pas de `.env` ; `tests/` n'est pas listé).

### 0.3 Construire le SPA

Au choix :

- **Build local** :
  ```powershell
  cd C:\anatt-deploy\frontend
  npm ci
  npm run build
  ```
- **Artefact de la CI** : GitHub › *Actions* › dernier run **vert** de `main` sur le commit du §1 › artefact
  **`frontend-dist`**, décompressé **sur le PC**. Son contenu est celui de `dist/`.

**Ne le zippez pas** pour l'envoi : l'antivirus du serveur rejetterait l'archive (JavaScript). On envoie le contenu
de `dist/` tel quel (étape 6).

- [ ] `dist/` contient **11 fichiers à la racine** — `index.html`, `.htaccess` (fichier caché), `runtime-config.js`,
      `site.webmanifest`, `favicon.ico`, `favicon-16.png`, `favicon-32.png`, `favicon-48.png`, `favicon-192.png`,
      `favicon-512.png`, `apple-touch-icon.png` — et le dossier `assets/` :
      ```powershell
      Get-ChildItem -Force C:\anatt-deploy\frontend\dist -File | Select-Object Name
      ```

> Le `.htaccess` du SPA écrit en dur `https://omsemo.anatt.bj` (redirection HTTPS) et `https://api-omsemo.anatt.bj`
> (CSP `connect-src`). Si les domaines changent, modifiez ces deux lignes avant l'envoi. Sur ce serveur, l'en-tête
> CSP est retiré à la livraison : voir le point ouvert de l'étape 6.

### 0.4 Préparer les valeurs du `.env`

Réunissez, hors ligne : mot de passe MySQL de `anatt_oms` (celui de l'ancien `.env` si l'utilisateur existe déjà, un
nouveau sinon : étape 3.4), identifiants SMTP, adresse et **mot de passe du super administrateur** (≥ 12 caractères,
propre à ce compte), compte payeur MTN confirmé par la DAF (`MTN_COMPTE`).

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
      `archive-anatt-api-AAAA-MM-JJ.zip`, puis *Download*. Elle contient le `.env` (`APP_KEY`, mot de passe MySQL),
      `storage/` (réglages, paraphes, PDF, fichiers de paiement, **pièces justificatives** `storage/app/private/preuves/`,
      sauvegardes `storage/app/backups/`).
      Si l'archive est trop lourde, compressez au moins `anatt-api/.env` et `anatt-api/storage/`.
- [ ] **SPA** : `/home/anatt/omsemo.anatt.bj/` › tout sélectionner › *Compress* › `archive-omsemo-AAAA-MM-JJ.zip` ›
      *Download*. (**Pas** `public_html/` : ce n'est pas le dossier du SPA.)
- [ ] Laissez ces deux zips **sur le serveur**, dans `/home/anatt/` (hors de toute racine web), jusqu'à l'étape 9 :
      un retour arrière les extrait sur place, sans repasser par l'envoi (10 Mo, antivirus).
- [ ] **Tâches Cron** : cPanel › *Cron Jobs* › recopiez les lignes **visant `anatt-api`** dans un fichier texte de l'archive.
- [ ] Les archives s'ouvrent sur le PC (au moins une vérification : le `.sql.gz` se décompresse, le zip se liste).

---

## 3. Mettre hors ligne et effacer

Prévenez les utilisateurs : l'application est indisponible de cette étape à la fin de l'étape 8.

### 3.1 Couper les tâches Cron

- [ ] cPanel › *Cron Jobs* : **supprimez toutes** les tâches visant `anatt-api` (planificateur, sauvegarde, file).
      Une tâche oubliée tournerait sur un dossier vide ou à moitié envoyé. **Ne touchez pas aux autres tâches**
      du compte (sauvegarde Softaculous d'un autre site, par exemple).

### 3.2 Vider le SPA

> ⛔ **Jamais `public_html/`** : il porte `anatt.bj` et 8 autres sous-domaines. Vérifiez le chemin affiché en haut du
> Gestionnaire de fichiers avant de sélectionner quoi que ce soit.

- [ ] Gestionnaire de fichiers › *Settings* › cocher **Show Hidden Files**, puis ouvrir **`/home/anatt/omsemo.anatt.bj/`**.
- [ ] Supprimez **tout sauf** `.well-known/` (validation AutoSSL) et `cgi-bin/` (s'il existe).
- [ ] `https://omsemo.anatt.bj` ne sert plus l'application (page vide ou 403) : les utilisateurs ne peuvent plus saisir.
- [ ] `https://anatt.bj` répond toujours comme avant (preuve que `public_html/` est intact).

### 3.3 Effacer l'API

- [ ] Gestionnaire de fichiers › `/home/anatt/` › supprimez le dossier **`anatt-api`** (et videz la corbeille
      si le Gestionnaire en propose une : `.trash/`). L'archive `archive-anatt-api-….zip` reste à côté.
- [ ] Supprimez aussi, dans `/home/anatt/`, les **logs des anciennes tâches** (`migration*.log`, `maintenance.log`,
      `restore.log`, `seed*.log`…) : certains peuvent contenir des mots de passe temporaires.
- [ ] Recréez un dossier **vide** `/home/anatt/anatt-api/` (la racine du sous-domaine `anatt-api/public`
      sera recréée par l'extraction ; le réglage du sous-domaine dans cPanel n'est pas touché).

### 3.4 Supprimer et recréer la base

- [ ] cPanel › *MySQL® Databases* › *Current Databases* : **Delete** `anatt_missions` (et elle seule).
- [ ] *Create New Database* : `missions` → `anatt_missions`.
- [ ] *Current Users* : si **`anatt_oms` n'existe pas**, créez-le (*Add New User* : `oms` → `anatt_oms`, mot de passe
      fort rangé dans le gestionnaire de mots de passe). S'il existe, **ne changez pas son mot de passe** : il est
      dans l'ancien `.env` (`DB_PASSWORD`, archive de l'étape 2).
- [ ] *Add User To Database* : `anatt_oms` → `anatt_missions`, **ALL PRIVILEGES**. Sur cette base **uniquement**.
- [ ] **Ne modifiez aucun autre utilisateur MySQL** : surtout pas `anatt_ulrichs` (11 autres bases en dépendent),
      ni suppression d'utilisateur « sans usage apparent » — il peut servir un autre site du compte.
- [ ] phpMyAdmin › `anatt_missions` : la base est **vide** (aucune table).

---

## 4. Contrôler l'hébergement

- [ ] cPanel › *Sélectionner une version de PHP* (CloudLinux ; ce serveur n'a **pas** de *MultiPHP Manager*) :
      **PHP 8.4** affiché. Ne le changez pas sans vérifier les autres sites du compte (encadré en tête).
- [ ] Même écran, extensions actives : `mbstring, openssl, pdo_mysql, tokenizer, xml, dom, simplexml, xmlreader,
      xmlwriter, ctype, json, iconv, fileinfo, gd, zip, zlib, bcmath, curl` (`DEPLOY-CPANEL.md` §4). Toutes actives le 10/12/2026.
- [ ] Même écran, onglet *Options* : `upload_max_filesize` ≥ **5M**, `post_max_size` ≥ **30M**, `max_file_uploads` ≥ **5**
      (dépôt des preuves), `memory_limit` ≥ 256M, `max_execution_time` ≥ 120.
- [ ] Tâche Cron de contrôle (« Once Per Five Minutes », supprimée après son passage) :
      ```bash
      /usr/local/bin/php -v > /home/anatt/install.log 2>&1
      ```
      `install.log` affiche `PHP 8.4.x (cli)` (8.4.28 le 10/12/2026). Sur ce serveur, `/usr/local/bin/php` suit la
      version choisie dans *Sélectionner une version de PHP* ; le chemin `/opt/cpanel/ea-php84/…` des anciens guides
      (MultiPHP) n'y existe pas.
- [ ] *SSL/TLS Status* : certificats valides pour `omsemo.anatt.bj` **et** `api-omsemo.anatt.bj` (sinon *Run AutoSSL*).

---

## 5. Installer l'API

### 5.1 Envoyer et extraire

- [ ] Gestionnaire de fichiers (*Upload*) ou FTP : déposez les `api-*.zip` de l'étape 0.2 dans `/home/anatt/anatt-api/`,
      **un envoi par zip** (10 Mo au plus chacun).
- [ ] Clic droit sur chaque zip › *Extract* › destination `/home/anatt/anatt-api/` (l'ordre est indifférent).
- [ ] Vérifiez : `anatt-api/vendor/autoload.php`, `anatt-api/artisan`, `anatt-api/public/index.php`,
      `anatt-api/public/.htaccess` existent ; **aucun** fichier nommé `vendor\…` à la racine (`UPLOAD-VENDOR.md` §5).
- [ ] Supprimez les `api-*.zip` du serveur.

> **Droits : n'y touchez pas à la main.** Les zips faits sous Windows ne portent aucun droit Unix : après extraction,
> les dossiers sont en **0777** et les fichiers en **0666** (écrits par tous). La tâche de l'étape 5.3 les remet en
> 755 / 644 (640 pour le `.env`) avant toute autre commande.

### 5.2 Créer le `.env`

Gestionnaire de fichiers › `anatt-api/` › copiez `.env.production.example` en **`.env`**, puis *Edit* :

- [ ] `APP_KEY=` **laissé vide, ligne conservée** : la tâche de l'étape 5.3 y écrit la clé (`key:generate` échoue si la
      ligne manque). `APP_ENV=production` ; `APP_DEBUG=false`.
- [ ] `APP_URL=https://api-omsemo.anatt.bj` ; `FRONTEND_URL=https://omsemo.anatt.bj` ; `APP_TIMEZONE=Africa/Porto-Novo`.
- [ ] `DB_DATABASE=anatt_missions`, `DB_USERNAME=anatt_oms` (**jamais** `anatt_ulrichs`), `DB_PASSWORD=` (étape 3.4).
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

### 5.3 Droits, clé, schéma et socle

Une seule tâche Cron (« Once Per Five Minutes »), **supprimée dès son passage**. Elle se place dans `anatt-api/`
(si le dossier manque, elle ne fait rien), remet les droits, génère l'`APP_KEY`, purge les caches, crée le schéma et
le socle. Le fichier témoin `install.done` l'empêche de se rejouer aux passages suivants :

```bash
cd /home/anatt/anatt-api && [ ! -f install.done ] && { touch install.done; find . -type d -exec chmod 755 {} + && find . -type f -exec chmod 644 {} + && chmod 640 .env && /usr/local/bin/php artisan key:generate --force && /usr/local/bin/php artisan optimize:clear && /usr/local/bin/php artisan migrate --force --seed && /usr/local/bin/php artisan migrate:status; } > /home/anatt/install.log 2>&1
```

- [ ] `install.log` : `Application key set successfully`, puis 36 migrations `DONE`, puis `UserSeeder`, `ZoneSeeder`,
      `BaremeSeeder` `DONE`, puis un `migrate:status` où **tout est `Ran`**. Aucune ligne `AgentSeeder` ni
      `MissionSeeder` (pas de démo en production).
- [ ] La tâche Cron est **supprimée**, puis le fichier `anatt-api/install.done`.
- [ ] Gestionnaire de fichiers, colonne *Permissions* : dossiers `0755`, fichiers `0644`, `.env` `0640` ;
      `APP_KEY=base64:…` est renseignée dans le `.env`.
- [ ] phpMyAdmin : `users` = **1** ligne (le SUPER_ADMIN), `zones_geographiques` = 4, `baremes` = 45, `agents` = 0.
- [ ] **Retirez `SUPERADMIN_PASSWORD` du `.env`** (remettez la ligne en commentaire) : il n'est lu que par le seeder.

> Le `&&` arrête la chaîne à la première erreur : la fin de `install.log` dit laquelle. Échec « SUPERADMIN_PASSWORD
> doit être défini » : le `.env` n'a pas été lu (nom du fichier, ligne restée en commentaire). « Unable to set
> application key » : la ligne `APP_KEY=` manque au `.env`. Échec d'accès MySQL : identifiants ou privilèges (étape 3.4).
> Corrigez, **supprimez les tables créées** (phpMyAdmin › tout cocher › *Supprimer*), supprimez `anatt-api/install.done`,
> et la tâche repasse dans les cinq minutes (une nouvelle clé remplace alors la précédente : la base est vide, rien
> n'en dépend encore).

### 5.4 Vérifier l'API

- [ ] `https://api-omsemo.anatt.bj/up` → **200**.
- [ ] `https://api-omsemo.anatt.bj/api/auth/me` → **401** en JSON (`{"message":"Non authentifie."}`).
- [ ] `https://api-omsemo.anatt.bj/api/portail/ordre` → **401** en JSON.
- [ ] `https://api-omsemo.anatt.bj/.env` → **403** ou **404** (accès refusé dans les deux cas ; ce serveur répond 403).
      Le `.env` est hors de la racine web : seul un **200** serait une alerte.
- [ ] Une page **500** avec « Your Composer dependencies require a PHP version ">= 8.4.0" » : la version de
      *Sélectionner une version de PHP* n'est plus 8.4. Voyez l'étape 4 avant d'y toucher (réglage du compte entier).

---

## 6. Installer le SPA

L'antivirus rejette un zip du SPA (JavaScript) : on envoie les fichiers de `dist/` **un par un**, dans
**`/home/anatt/omsemo.anatt.bj/`** (jamais `public_html/`).

- [ ] Gestionnaire de fichiers › `/home/anatt/omsemo.anatt.bj/` › *Upload* : glissez-déposez les **11 fichiers** de la
      racine de `dist/` (`index.html`, `.htaccess`, `runtime-config.js`, `site.webmanifest`, `favicon.ico`,
      `favicon-16.png`, `favicon-32.png`, `favicon-48.png`, `favicon-192.png`, `favicon-512.png`, `apple-touch-icon.png`).
      Ou par FTP (FileZilla : afficher les fichiers cachés, puis glisser le contenu de `dist/`).
- [ ] Créez le dossier `assets/` dans `/home/anatt/omsemo.anatt.bj/`, ouvrez-le et glissez-y **tout le contenu** de
      `dist/assets/`. Le nombre de fichiers est le même des deux côtés.
- [ ] Show Hidden Files : `/home/anatt/omsemo.anatt.bj/.htaccess` est présent (sans lui : pas de redirection HTTPS,
      pas d'en-têtes de sécurité, et toute URL profonde comme `/ordres` répond 404).
- [ ] `/home/anatt/omsemo.anatt.bj/runtime-config.js` contient `apiUrl: "https://api-omsemo.anatt.bj"` (celui de `dist/`
      porte `apiUrl: ""` : éditez-le).
- [ ] `https://omsemo.anatt.bj` → écran de connexion (logo, favicon) ; `http://omsemo.anatt.bj` et
      `https://www.omsemo.anatt.bj` redirigent vers `https://omsemo.anatt.bj`.
- [ ] `https://omsemo.anatt.bj/preuve` → portail public des preuves (sans connexion).
- [ ] Rechargement (F5) sur `https://omsemo.anatt.bj/ordres` → l'application, pas un 404.
- [ ] Outils de développement › *Réseau* › document `omsemo.anatt.bj` : `X-Content-Type-Options`, `X-Frame-Options`,
      `Referrer-Policy`, `Permissions-Policy` et `Strict-Transport-Security` sont présents.
      `Content-Security-Policy` est **absent** : point ouvert connu, ci-dessous.

> ### Point ouvert — en-tête `Content-Security-Policy` retiré par le serveur
>
> Constaté le 10/12/2026 : le serveur livre les en-têtes de sécurité posés par le `.htaccess` du SPA, **sauf**
> `Content-Security-Policy`. Or la CSP est la principale défense du jeton de connexion (conservé dans le
> `localStorage`) contre une injection de script. Le reste fonctionne : rien ne bloque la mise en service.
>
> À traiter hors de la réinstallation :
>
> 1. **Avec l'hébergeur** (ticket) : demander pourquoi `Header always set Content-Security-Policy` du `.htaccess` de
>    `omsemo.anatt.bj` n'arrive pas au navigateur (filtre du serveur web ou du proxy), et le faire passer.
> 2. **En repli**, dans le code : une balise `<meta http-equiv="Content-Security-Policy" content="…">` dans
>    `frontend/index.html`, reprenant les directives du `.htaccess` **sans `frame-ancestors`** (ignorée dans une balise
>    `meta` ; `X-Frame-Options: DENY`, qui passe, protège déjà contre l'inclusion en cadre). Modification de code à faire
>    et tester séparément : ce guide ne la fait pas.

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
      * * * * *  /usr/local/bin/php /home/anatt/anatt-api/artisan schedule:run >> /dev/null 2>&1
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
      s'affiche dans *Preuves de mission* (image et PDF) ; acceptation ; état des reliquats ; fichiers reliquat.
- [ ] *Rapports* et *Audit* : la mission et les paiements y figurent.
- [ ] Fiche d'un OM `IMPORTE` : **aucun bouton « Valider »** (validation OM par OM fermée) ; seul l'état des
      avances fait passer les OM à `VALIDE`.

Checklist détaillée : [`checklist-post-deploiement.md`](checklist-post-deploiement.md) §01 à §05.

---

## 9. Après la mise en service

- [ ] Rangez l'archive de l'étape 2 (base, `anatt-api`, SPA `omsemo.anatt.bj`, ancien `.env`) sur **deux supports**,
      hors du serveur, avec la date et le motif de la réinstallation ; supprimez ensuite les deux zips laissés dans `/home/anatt/`.
- [ ] Téléchargez **une** copie du nouveau `anatt-api/.env` et rangez-la avec les sauvegardes, hors du serveur : son
      `APP_KEY`, générée sur place, n'existe nulle part ailleurs, et sans elle une base restaurée ferait apparaître
      les états signés comme altérés.
- [ ] Supprimez `/home/anatt/install.log` (et tout autre log de tâche ponctuelle) ; `anatt-api/install.done` n'existe plus.
- [ ] Planifiez une copie régulière de `anatt-api/storage/` (cPanel › *Backup*, ou compression + téléchargement) :
      `db:backup` ne sauvegarde que la base ; réglages, paraphes, PDF et **pièces justificatives** vivent sur le disque.
- [ ] Notez dans le registre d'exploitation : date, commit déployé, emplacement de la copie du `.env` (nouvelle
      `APP_KEY`), comptes créés, point ouvert CSP (étape 6).

---

## Retour arrière

Tant que l'étape 2 a été faite, l'ancienne instance se remet en place :

1. Supprimez le nouveau `anatt-api/` et videz **`/home/anatt/omsemo.anatt.bj/`** (sauf `.well-known/`, `cgi-bin/`).
   **Jamais `public_html/`.**
2. Extrayez `archive-anatt-api-….zip` dans `/home/anatt/` (il recrée `anatt-api/` avec son **ancien `.env`**) et
   `archive-omsemo-….zip` dans `/home/anatt/omsemo.anatt.bj/`, depuis les copies laissées sur le serveur à l'étape 2.
   Si elles n'y sont plus : l'archive de l'API se renvoie en zips de 10 Mo au plus, et le SPA **fichier par fichier**
   (l'antivirus refuse un zip contenant du JavaScript), comme aux étapes 5.1 et 6.
3. phpMyAdmin › `anatt_missions` › supprimez toutes les tables › *Importer* `archive-anatt_missions-….sql.gz`.
4. Aucun mot de passe MySQL n'a changé : l'ancien `.env` fonctionne tel quel. Vérifiez seulement que l'utilisateur
   de son `DB_USERNAME` a **ALL PRIVILEGES** sur `anatt_missions` (la suppression de la base à l'étape 3.4 a retiré
   ses droits ; *Add User To Database* les rend, sans toucher au mot de passe).
5. Tâche Cron ponctuelle `/usr/local/bin/php /home/anatt/anatt-api/artisan optimize:clear`, puis recréez les tâches
   Cron notées à l'étape 2.
6. Vérifiez `/up`, la connexion et un état signé (scellé intact).

---

## Dépannage

| Symptôme | Cause probable | Remède |
|---|---|---|
| Envoi refusé ou fichier mis en quarantaine, `Sanesecurity.Foxhole.JS_Zip_20.UNOFFICIAL` | Zip contenant du JavaScript (SPA) | Envoyer le SPA fichier par fichier (étape 6) |
| Envoi d'une archive refusé ou interrompu | Archive de plus de 10 Mo | La découper (étape 0.2) |
| Dossiers en `0777`, fichiers en `0666` après extraction | Zip fait sous Windows, sans droits Unix | Tâche de l'étape 5.3 (elle commence par les `chmod`) |
| La tâche d'installation ne fait rien, `install.log` inchangé | `anatt-api/install.done` déjà présent | Supprimer `install.done` (et les tables créées, le cas échéant) |
| `/up` en 500, « Composer dependencies require a PHP version » | PHP du compte ≠ 8.4 | *Sélectionner une version de PHP* › 8.4, après vérification des autres sites (étape 4) |
| `/up` en 500, « No application encryption key » | `key:generate` non joué, ou `.env` mal nommé | Étapes 5.2 et 5.3 (ligne `APP_KEY=` présente) |
| `/up` en 500, « Permission denied » sur `storage/` | Droits | Relancer la tâche de l'étape 5.3 (après suppression de `install.done` et des tables) |
| Connexion : erreur réseau / CORS dans la console | `CORS_ALLOWED_ORIGINS` ou `runtime-config.js` | Étapes 5.2 et 6, puis `optimize:clear` |
| Connexion refusée pour le SUPER_ADMIN | Mot de passe du seeder mal saisi | Corriger `SUPERADMIN_PASSWORD`, tâche `/usr/local/bin/php /home/anatt/anatt-api/artisan db:seed --class=UserSeeder --force`, puis retirer la ligne |
| `/ordres` en 404 au rechargement | `.htaccess` du SPA absent | Étape 6 (fichier caché) |
| Aucun en-tête `Content-Security-Policy` sur le SPA | Retiré par le serveur (constaté le 10/12/2026) | Point ouvert de l'étape 6 (hébergeur, ou balise `meta` en repli) |
| `/.env` en 403 | Accès refusé par le serveur | Normal (403 ou 404 attendus) |
| Dépôt de preuve refusé, erreur 413 | Limites PHP d'envoi | Étape 4 (*Sélectionner une version de PHP* › *Options*) |
| Liens des e-mails vers `api-omsemo…` | `FRONTEND_URL` absent | Étape 5.2 |
| « La validation OM par OM est désactivée » | Comportement voulu en production | Établir l'état des avances de la mission |
| « Vous ne pouvez pas modifier votre propre profil » | Garde-fou (revue du 07/12) | Le faire depuis un autre compte administrateur (second SUPER_ADMIN) |
| Un onglet ouvert avant la mise en ligne se recharge seul | Fragments de l'ancienne version supprimés | Normal, une seule fois |
| Sauvegarde impossible depuis l'écran | `exec()` désactivé ou binaire introuvable | `DB_DUMP_BINARY` (chemin complet) ou export phpMyAdmin |
