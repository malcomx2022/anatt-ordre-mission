# Déploiement ANaTT sur cPanel (hébergement mutualisé)

Guide pas-à-pas pour déployer **sans accès SSH** (FTP + phpMyAdmin), avec :

- **SPA Vue** sur son domaine — `https://omsemo.anatt.bj` (racine `/home/anatt/omsemo.anatt.bj/` ; le domaine
  principal du compte, `anatt.bj`, est un autre site)
- **API Laravel** sur un sous-domaine — `https://api-omsemo.anatt.bj`

> Compte cPanel : utilisateur système **`anatt`** (préfixe BDD `anatt_`, dossier `/home/anatt/`).
>
> *Relu le 27/10/2026 contre le code* : seeders, `.env.production.example`, `bootstrap/app.php`,
> `routes/console.php`, `vendor/composer/platform_check.php`, 34 migrations, mode maintenance
> (`artisan down` / `up`, éprouvé). La version **1.3** comprend les correctifs n° 1 à 32 ; la
> **1.4** les décisions D1 à D4 et la migration du fuseau horaire (*Notes de version 1.3* et *1.4*).
> *Complété le 29/10/2026* : correctifs de la dette technique (n° 50 à 58, code seul, aucune migration),
> Vue 3.5.44 épinglée (§ 2), nom de la sauvegarde de sécurité d'une restauration (§ 9.1).
> *Corrigé le 10/12/2026 d'après le serveur réel* (réinstallation) : racine du SPA, binaire PHP des tâches Cron,
> utilisateur MySQL dédié, antivirus et limite d'envoi, droits après extraction, `/.env`, CSP. Pour réinstaller
> de zéro sur ce serveur : [`docs/reinstallation-complete-2026-12.md`](docs/reinstallation-complete-2026-12.md).

```
/home/anatt/omsemo.anatt.bj/ -> SPA Vue (contenu de frontend/dist/), racine du domaine omsemo.anatt.bj
anatt-api/                   -> application Laravel (hors web), /home/anatt/anatt-api/
anatt-api/public/            -> racine du sous-domaine api-omsemo.anatt.bj
public_html/                 -> AUTRES SITES (anatt.bj et 8 sous-domaines) : rien de cette application
```

> ⛔ **Compte partagé** (85 sous-domaines, 12 bases) :
> - **ne jamais vider ni modifier `public_html/`** : c'est la racine du site principal `anatt.bj` et de 8 autres
>   sous-domaines ; le SPA n'y est pas ;
> - **ne jamais changer le mot de passe de `anatt_ulrichs`**, utilisateur MySQL partagé par 11 autres bases ;
>   l'API a son utilisateur dédié `anatt_oms` (§ 3) ;
> - ne toucher à aucune tâche Cron qui ne vise pas `anatt-api`, ni à la version PHP du compte (§ 4).
>
> **Serveur constaté** : PHP 8.4.28 CLI sous CloudLinux, **sans MultiPHP** ; binaire des tâches Cron
> **`/usr/local/bin/php`** ; MariaDB 11.4. L'antivirus **rejette tout zip contenant du JavaScript**
> (`Sanesecurity.Foxhole.JS_Zip_20.UNOFFICIAL`) : le SPA s'envoie fichier par fichier (§ 6). Une archive
> téléversée ne doit pas dépasser **10 Mo par envoi** (§ 5).

---

## 0. Prérequis (sur votre PC)

Il faut, installés en local pour préparer les artefacts :

- **PHP 8.4.x, 64 bits**. Pas 8.5 : `composer install` y refuse le `composer.lock`, cf. §4 ;
- Composer ;
- **Node 20.19+ ou 22.12+**, exigé par Vite 8. La CI utilise Node 22.

Le serveur mutualisé n'aura besoin **ni de Composer ni de Node** : on y envoie le code déjà prêt.
Il devra lui aussi tourner en **PHP 8.4.x, 64 bits** (cf. §4).

---

## 1. Préparer le BACKEND en local

### 1.1 Dépendances de production (vendor/)

```powershell
cd backend
composer install --no-dev --optimize-autoloader
```

> `vendor/` sera **uploadé tel quel** (le serveur n'exécute pas composer).

### 1.2 Générer une clé d'application

```powershell
php artisan key:generate --show
```
Copiez la valeur `base64:...` : elle ira dans `APP_KEY` du `.env` serveur.

> Variante retenue le 10/12/2026 : laisser `APP_KEY=` vide et la générer **sur le serveur** par la tâche Cron
> d'installation (`artisan key:generate --force`, `docs/reinstallation-complete-2026-12.md` étape 5.3) : la clé
> ne transite alors par personne. Dans les deux cas, gardez une copie du `.env` final hors du serveur.

### 1.3 Préparer la base de données à importer

Choisissez **une** option, puis exportez en SQL.

**Option A — base propre (recommandé en prod)** : schéma + référentiels + 1 super admin, sans les données de démonstration.

Renseignez d'abord dans le `backend/.env` **local** le super admin définitif : `SUPERADMIN_EMAIL`,
`SUPERADMIN_NAME` et surtout `SUPERADMIN_PASSWORD`. En local, `UserSeeder` retombe sinon sur le mot
de passe de développement `password`, qui partirait tel quel dans le dump. Comme la base est seedée
en environnement local, `UserSeeder` crée aussi les sept comptes de démo (`admin@`, `gestion@`…).
Ils sont à supprimer une fois en ligne. Les données de démonstration (agents, missions, paiements)
ne viennent pas : elles ne sont produites que par `db:seed` sans `--class`.
```powershell
# Sur une base locale dédiée (ex. anatt_export)
php artisan migrate:fresh
php artisan db:seed --class=ZoneSeeder
php artisan db:seed --class=BaremeSeeder
php artisan db:seed --class=UserSeeder      # SUPER_ADMIN (SUPERADMIN_*) + comptes démo à supprimer ensuite
```

**Option B — base de démonstration complète** (missions, paiements, audit) :
```powershell
php artisan migrate:fresh --seed
```

Export SQL (adaptez le chemin de mysqldump si besoin) :
```powershell
& "C:\wamp64\bin\mysql\mysql9.1.0\bin\mysqldump.exe" -u root anatt_missions > anatt_prod.sql
```

> En Option A, pensez à supprimer les comptes de démo superflus une fois en ligne
> (ne gardez que votre SUPER_ADMIN). Changez **tous** les mots de passe par défaut.

**Comptes nominatifs du circuit (facultatif, recommandé)** : renseignez dans le `backend/.env` local
les variables `CONTROLEUR_*`, `DAF_*` et `DG_*`, sur le modèle de `.env.production.example`. Lancez
ensuite, sur la même base locale et avant l'export :

```powershell
php artisan db:seed --class=ComptesCircuitSeeder
```

Ce seeder ne se joue jamais seul : il faut l'appeler par `--class`. Il crée les trois signataires
avec un mot de passe temporaire **affiché une seule fois** : notez-le. Le changement de mot de passe
est imposé à la première connexion. Un poste non renseigné est ignoré, et relancer le seeder ne
réinitialise aucun mot de passe. Détail : `docs/deploiement-circuit-validation.md` §3.3.

---

## 2. Préparer le FRONTEND en local

L'URL de l'API est **modifiable après déploiement** via `runtime-config.js` (pas besoin de recompiler à chaque changement de domaine). On peut donc builder dès maintenant.

> `dist/` n'est **pas** versionné dans le dépôt (il est reconstruit à la demande,
> comme `vendor/` côté backend). Deux façons de l'obtenir :

**Option 1 — build local** (nécessite Node 20.19+ ou 22.12+) :
```powershell
cd frontend
npm ci
npm run build      # produit frontend/dist/
```

> `npm ci` installe exactement les versions du `package-lock.json` : Vue y est épinglé en **3.5.44**
> stable depuis le 29/10/2026 (`frontend/package.json`, dépendance et `overrides` des paquets `@vue/*`).
> `npm install` pourrait résoudre d'autres versions que celles testées en CI.

**Option 2 — artefact CI (aucun build local)** : sur GitHub, ouvrez le dernier run
CI de la branche `main` (onglet **Actions**) et téléchargez l'artefact **`frontend-dist`**.
Dézippez-le : son contenu est identique à `frontend/dist/`.

Dans les deux cas, `dist/` contient : `index.html`, `assets/`, les favicons,
`site.webmanifest`, `.htaccess` (routing SPA) et `runtime-config.js`.

---

## 3. cPanel — Base de données

1. **cPanel > MySQL® Databases**
   - Créez une base : nom `missions` → cPanel donne **`anatt_missions`**
   - Créez l'utilisateur dédié s'il n'existe pas : nom `oms` → **`anatt_oms`** + mot de passe fort.
     S'il existe déjà, **ne changez pas son mot de passe** : il est dans le `.env` en place.
   - Ajoutez `anatt_oms` à **`anatt_missions` uniquement**, avec **ALL PRIVILEGES**.
   - ⛔ Ne modifiez **aucun autre** utilisateur MySQL du compte, et surtout pas le mot de passe de
     **`anatt_ulrichs`**, partagé par 11 autres bases.
2. **cPanel > phpMyAdmin** : sélectionnez la base, onglet **Import**, envoyez `anatt_prod.sql`.

---

## 4. cPanel — Sous-domaine de l'API

1. **cPanel > Domains (ou Subdomains)** : créez `api-omsemo.anatt.bj`.
2. Réglez sa **Document Root** sur `anatt-api/public`
   (créez le dossier `anatt-api` à la racine du compte, **au même niveau** que `public_html`, pas dedans).
3. **cPanel > Sélectionner une version de PHP** (sélecteur CloudLinux ; ce serveur n'a pas MultiPHP, la
   version vaut pour **tout le compte** : ne la changez pas sans vérifier les autres sites) : **PHP 8.4**
   (8.4.28 constaté le 10/12/2026), valeurs INI dans l'onglet *Options*, et les extensions :
   `mbstring, openssl, pdo_mysql, tokenizer, xml, dom, simplexml, xmlreader, xmlwriter, ctype, json,
   iconv, fileinfo, gd, zip, zlib, bcmath, curl`.
   `dom`, `gd` et `iconv` servent aux PDF (DomPDF). `zip`, `xmlreader`, `xmlwriter` et `simplexml`
   servent aux fichiers Moov `.xlsx`, à l'import Excel des agents et aux exports de rapports. `zlib`
   sert aux sauvegardes `.sql.gz` et à leur restauration. Ces extensions sont exigées par
   `composer.lock`. La plupart sont actives par défaut : vérifiez seulement qu'aucune n'est décochée.

> ⚠️ **PHP 8.4 est un minimum, pas une préférence.** `composer.lock` épingle six paquets de
> production qui exigent PHP ≥ 8.4 (`symfony/clock`, `css-selector`, `event-dispatcher`, `string`,
> `translation` — Symfony 8 — et `spatie/laravel-activitylog`). Composer grave cette exigence dans
> `vendor/composer/platform_check.php`, exécuté à **chaque** requête : sous PHP 8.3, l'API renvoie
> un **500 sur tous les appels**, avec le message « Your Composer dependencies require a PHP
> version ">= 8.4.0" ». Ce n'est pas un avertissement que l'on peut ignorer.
>
> **Ni 8.3 ni 8.5.** `phpoffice/phpspreadsheet` 1.30.7 (fichiers Moov `.xlsx`, imports,
> exports) déclare `php <8.5.0`. Sous PHP 8.5, `composer install` refuse le lock ; un site passé
> en 8.5 démarrerait quand même, car `platform_check.php` ne contrôle que le minimum 8.4 et le
> 64 bits, mais il sortirait de la plage supportée. Gardez **PHP 8.4.x, 64 bits**
> (`UPLOAD-VENDOR.md` §1).
>
> `composer.json` annonce `"php": "^8.2"`, mais c'est le **lock** qui fait foi pour le `vendor/`
> que vous uploadez. Si votre hébergeur ne propose pas encore PHP 8.4, il faut rétrograder les
> dépendances en local (Symfony 7 au lieu de 8) et régénérer `composer.lock` **avant** de
> déployer — ce n'est pas un réglage serveur.

---

## 5. Upload du BACKEND (FTP)

Envoyez **tout le dossier `backend/`** dans `anatt-api/` (y compris `vendor/`), SAUF :
`node_modules/` (inexistant), `tests/`, `.git`, et votre `.env` local.

Par le Gestionnaire de fichiers, une archive téléversée ne doit pas dépasser **10 Mo par envoi** : découpez
l'API en plusieurs zips (le code d'un côté, `vendor/` par groupes de dossiers ; script prêt à l'emploi dans
`docs/reinstallation-complete-2026-12.md` étape 0.2), puis *Extract* chacun dans `anatt-api/`. L'archive de
l'API passe l'antivirus (pas de JavaScript) ; celle du SPA, non (§ 6).

Arborescence cible :
```
anatt-api/
├── app/  bootstrap/  config/  database/  public/  routes/  storage/  vendor/  ...
└── .env            (créé à l'étape suivante)
```

### 5.1 Le fichier .env du serveur

Copiez `backend/.env.production.example` en `anatt-api/.env` (via l'éditeur de fichiers cPanel) et renseignez :

- `APP_KEY=` la clé générée en 1.2
- `APP_URL=https://api-omsemo.anatt.bj`
- `FRONTEND_URL=https://omsemo.anatt.bj` — racine du SPA. Elle sert aux liens des e-mails de
  réinitialisation de mot de passe. Sans elle, ces liens pointent vers `APP_URL`, c'est-à-dire vers l'API.
- `DB_DATABASE / DB_USERNAME / DB_PASSWORD` de l'étape 3
- `CORS_ALLOWED_ORIGINS=https://omsemo.anatt.bj`
- `DB_DUMP_BINARY=` chemin mysqldump de l'hébergeur si vous utilisez les sauvegardes (sinon laissez `mysqldump`)
- `DB_RESTORE_BINARY=` chemin du client `mysql` de l'hébergeur, utilisé par la **restauration** d'une
  sauvegarde (écran *Sauvegardes* ou `artisan db:restore`) ; sinon laissez `mysql`
- Bloc `MAIL_*` (SMTP de l'hébergeur). Il sert tant que l'écran *Paramètres › Messagerie* n'a pas de serveur
  renseigné ; un serveur saisi à l'écran le remplace dès l'e-mail suivant (bouton « Envoyer un e-mail de test »).
- `APP_TIMEZONE=Africa/Porto-Novo` (valeur du gabarit) : heure du Bénin pour les horodatages et les
  rapports par mois ; l'API renvoie toujours les dates en UTC. À fixer **avant** la première migration.
- `MTN_COMPTE` — compte payeur de l'en-tête `HDR` du fichier MTN. Le gabarit propose `SARALY` :
  faites-le confirmer par la DAF.
- `WORKFLOW_SEPARATION_TACHES=true` (valeur du gabarit) : le DAF ne vise pas un état qu'il a
  contrôlé, et le DG ne valide pas un état qu'il a contrôlé ou visé. Passer à `false` est une
  décision d'exploitation explicite.

Rappels déjà positionnés pour le mutualisé : `APP_DEBUG=false`, `CACHE_STORE=file`,
`SESSION_DRIVER=file`, `QUEUE_CONNECTION=sync` (aucun worker/Redis nécessaire).

### 5.2 Permissions

Donnez **755** (ou 775) en écriture à :
```
anatt-api/storage/            (et tous ses sous-dossiers)
anatt-api/bootstrap/cache/
```
Via FileZilla : clic droit > *Attributs de fichier* > 755, « Récursif dans les sous-dossiers ».

> **Après extraction d'un zip fait sous Windows** (`tar`), aucun droit Unix n'est porté : les dossiers sortent
> en **0777** et les fichiers en **0666**. Remettez tout d'aplomb par une tâche Cron ponctuelle (« Once Per Five
> Minutes », supprimée après un passage) :
>
> ```bash
> cd /home/anatt/anatt-api && find . -type d -exec chmod 755 {} + && find . -type f -exec chmod 644 {} + && chmod 640 .env
> ```
>
> Sur une installation neuve, cette remise en ordre ouvre la tâche d'installation de
> `docs/reinstallation-complete-2026-12.md` (étape 5.3), qui enchaîne ensuite `key:generate`, `migrate` et
> `migrate:status`.

### 5.3 Vérifier l'API

Ouvrez `https://api-omsemo.anatt.bj/up` → doit afficher la page de santé Laravel (200).
Ouvrez ensuite `https://api-omsemo.anatt.bj/api/auth/login` dans le navigateur. Ce GET répond
**405 en JSON** (`{"message":"The GET method is not supported…"}`) : c'est normal, la connexion se
fait en POST. Ouvrez aussi `https://api-omsemo.anatt.bj/api/auth/me` : il répond **401 en JSON**
(`{"message":"Non authentifie."}`). Toute route `/api/*` répond en JSON, même sans en-tête `Accept`.
Une page HTML à cet endroit signale un `bootstrap/app.php` antérieur à la 1.3.
Ouvrez enfin `https://api-omsemo.anatt.bj/.env` : **403 ou 404**, l'accès est refusé dans les deux cas (ce
serveur répond 403). Seul un **200** serait une alerte (racine du sous-domaine mal réglée, § 4).

---

## 6. Upload du FRONTEND (FTP)

Envoyez le **contenu** de `frontend/dist/` dans **`/home/anatt/omsemo.anatt.bj/`**, racine du domaine
`omsemo.anatt.bj` (donc `omsemo.anatt.bj/index.html`, `omsemo.anatt.bj/assets/…`, `omsemo.anatt.bj/.htaccess`,
`omsemo.anatt.bj/runtime-config.js`, favicons…). ⛔ **Jamais dans `public_html/`**, qui porte d'autres sites.

**Fichier par fichier, sans zip** : l'antivirus du serveur refuse tout zip contenant du JavaScript. Par le
Gestionnaire de fichiers (*Upload*, glisser-déposer) ou par FTP : les **11 fichiers** de la racine de `dist/`
(`index.html`, `.htaccess` — fichier caché —, `runtime-config.js`, `site.webmanifest`, `favicon.ico`,
`favicon-16.png`, `favicon-32.png`, `favicon-48.png`, `favicon-192.png`, `favicon-512.png`,
`apple-touch-icon.png`), puis le dossier `assets/` recréé et rempli (même nombre de fichiers que `dist/assets/`).

> **Point ouvert (10/12/2026) — CSP retirée par le serveur.** Le `.htaccess` du SPA pose
> `Content-Security-Policy` ; le serveur la retire, alors que les autres en-têtes de sécurité
> (`X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Strict-Transport-Security`) passent. À voir
> avec l'hébergeur ; en repli, une balise `<meta http-equiv="Content-Security-Policy">` dans `frontend/index.html`,
> **sans `frame-ancestors`** (ignorée en `meta` ; `X-Frame-Options: DENY` couvre l'inclusion en cadre).
> Modification de code à faire à part.

### 6.1 Pointer le SPA vers l'API

Éditez `/home/anatt/omsemo.anatt.bj/runtime-config.js` :
```js
window.__ANATT_CONFIG__ = {
  apiUrl: "https://api-omsemo.anatt.bj"
};
```
> C'est l'avantage du runtime-config : **aucune recompilation** pour changer l'URL de l'API.

---

## 7. HTTPS

**cPanel > SSL/TLS Status** : lancez **AutoSSL** (Let's Encrypt) sur `omsemo.anatt.bj`
**et** `api-omsemo.anatt.bj`. Vérifiez que les deux sont en HTTPS (sinon le navigateur
bloquera les appels mixtes).

---

## 8. Vérification finale

1. `https://omsemo.anatt.bj` → écran de connexion (logo, favicon).
2. Connexion avec le SUPER_ADMIN.
3. Le tableau de bord charge les KPIs (preuve que le SPA atteint l'API en HTTPS).
4. Testez une génération de fichier MTN/Moov et un export PDF. Avec une base propre (Option A),
   ce test attend la première mission retranscrite et son état des avances validé : aucun lot n'est
   générable avant.

---

## 9. Tâches récurrentes (facultatif) — Cron cPanel

Le projet tourne en `QUEUE_CONNECTION=sync` : **aucun cron requis** pour fonctionner.
Si vous activez la file `database` (gros volumes) ou voulez des sauvegardes planifiées :

```bash
# cPanel > Cron Jobs. Sur ce serveur (CloudLinux, sans MultiPHP), /usr/local/bin/php suit la version
# choisie dans « Sélectionner une version de PHP » (PHP 8.4.28 constaté le 10/12/2026). Vérifiez-le une fois
# avec /usr/local/bin/php -v (§ Mise à jour, D, étape 1).

# Planificateur Laravel, chaque minute (recommandé) : il déclenche ce que routes/console.php
# planifie — db:backup --compress à 02:00 (rétention 30 jours, log storage/logs/backup.log)
# et la purge quotidienne des jetons Sanctum expirés (sanctum:prune-expired).
* * * * *  /usr/local/bin/php /home/anatt/anatt-api/artisan schedule:run >> /dev/null 2>&1

# … OU, si vous ne voulez que la sauvegarde : une seule ligne à 02h00 (pas de purge des jetons).
# N'activez pas les deux : la sauvegarde serait prise deux fois.
# 0 2 * * *  /usr/local/bin/php /home/anatt/anatt-api/artisan db:backup --compress

# (si QUEUE_CONNECTION=database) traiter les TROIS files chaque minute — sans --queue,
# seule « default » est traitée et les gros lots ne sont jamais générés
* * * * *  /usr/local/bin/php /home/anatt/anatt-api/artisan queue:work --queue=paiements,etats,default --tries=3 --stop-when-empty
```

> Files d'attente, modes `sync`/`database`/`redis` et comportement en cas d'échec : `backend/docs/queues.md`.
> Les jetons expirés sont refusés même sans la purge (`SANCTUM_EXPIRATION`). La purge ne fait que
> vider la table `personal_access_tokens`.

> `db:backup` appelle `mysqldump` via `exec()`. Certains mutualisés désactivent `exec` ou
> n'exposent pas `mysqldump` : renseignez alors `DB_DUMP_BINARY` dans le `.env`, et si la
> sauvegarde échoue malgré tout, restez sur l'export **phpMyAdmin** (§ Mise à jour, A.1).

### 9.1 Restaurer une sauvegarde

Depuis la version 1.3, l'écran **Paramètres › Sauvegardes** (SUPER_ADMIN) sait aussi
**télécharger** et **restaurer** une sauvegarde de `anatt-api/storage/app/backups/`. La
restauration passe par `artisan db:restore`, qui :

1. prend d'abord une **sauvegarde de sécurité** de l'état courant (`db:backup` — si elle échoue,
   la restauration est annulée et la base n'est pas touchée). Elle porte toujours un nom nouveau :
   `backup_AAAA-MM-JJ_HHMMSS.sql.gz`, suffixé `-2`, `-3`… si une sauvegarde de la même seconde
   existe déjà. Elle n'écrase donc jamais le fichier que l'on restaure (correctif n° 53 du 29/10/2026 :
   avant, une sauvegarde prise dans la même seconde était écrasée puis supprimée, et la restauration
   échouait) ;
2. décompresse le `.sql.gz` en PHP, puis rejoue le dump avec le client `mysql`
   (`DB_RESTORE_BINARY`, via `exec()`) ;
3. purge la matrice des permissions mise en cache (sans expiration) : les droits d'accès de la
   sauvegarde s'appliquent dès la requête suivante, sans vider le cache à la main ;
4. trace l'opération au journal d'audit (`BACKUP_RESTORE`).

> **Ce qu'une restauration ne touche pas** : le dump ne contient que la base. Les réglages de
> l'écran *Paramètres* (`storage/app/settings.json` : part d'avance, exercice, SMTP…), les paraphes
> de l'écran *Signatures* et les fichiers produits (PDF, fichiers de paiement) restent dans
> `anatt-api/storage/`. Sauvegardez ce dossier à part (Gestionnaire de fichiers → *Compresser*), et
> restaurez-le en même temps que la base si vous revenez à un état antérieur.

Elle a donc les **mêmes prérequis** que la sauvegarde (`exec()` autorisé, `mysqldump` **et**
`mysql` accessibles). Le mécanisme est vérifié en CI sur un vrai MySQL 8.0 (job « Backend · Pest
MySQL », `backend/tests/Mysql`) ; les binaires et les limites de l'hébergeur ne le sont pas : d'où
l'essai sur une base de recette (`docs/checklist-post-deploiement.md` §06). Sur un mutualisé, une
restauration lancée depuis l'écran tourne dans la
requête HTTP : pour une base volumineuse, elle peut dépasser le `max_execution_time` de PHP.
Préférez alors une **tâche Cron ponctuelle** (même méthode qu'au § Mise à jour, D) :

```bash
/usr/local/bin/php /home/anatt/anatt-api/artisan db:restore backup_2026-10-22_020000.sql.gz --force > /home/anatt/restore.log 2>&1
```

> Une restauration **remplace toute la base** : les saisies postérieures à la sauvegarde sont
> perdues. Prévenez les utilisateurs, choisissez une heure creuse, et **testez-la une fois sur une
> base de recette** avant d'en avoir besoin en production. Le repli reste l'import phpMyAdmin
> d'un dump (§ Mise à jour, H).

---

## Mise à jour d'une version déjà en ligne (redéploiement)

Les sections 1 à 8 décrivent la **première** installation. Pour livrer une **nouvelle version**
sur une instance déjà en place, on ne réimporte pas la base : on met à jour le code, on applique
les **nouvelles migrations**, puis on rafraîchit le SPA.

Ordre imposé : **BDD d'abord, SPA en dernier**. Un SPA neuf devant une base ancienne provoque des
500 en série ; l'inverse (base à jour, SPA ancien) est inoffensif — l'ancien SPA n'appelle
simplement pas les nouveaux champs.

### A. Sauvegarde préalable (non négociable)

1. **Base** : phpMyAdmin > base `anatt_missions` > onglet **Exporter** > méthode **Personnalisée** >
   cochez **« Ajouter DROP TABLE / VIEW »** > compression **gzip** > Exécuter.
   Gardez ce fichier : c'est votre seul point de retour si une migration se passe mal.
2. **SPA** : Gestionnaire de fichiers cPanel > **`/home/anatt/omsemo.anatt.bj/`** (**pas** `public_html`) >
   tout sélectionner > **Compresser** en `omsemo_AAAA-MM-JJ.zip`, puis téléchargez-le. Laissez aussi le zip dans
   `/home/anatt/` jusqu'à la fin de la vérification : un retour arrière l'extrait sur place, alors qu'un renvoi
   serait refusé par l'antivirus (JavaScript).
3. **`.env`** : téléchargez `anatt-api/.env` (il ne sera pas écrasé, mais il est irremplaçable).
4. **Réglages et paraphes** : téléchargez `anatt-api/storage/app/settings.json` et le dossier des
   paraphes (`anatt-api/storage/app/private/signatures/`). Ils ne sont **pas** dans le dump de la base ;
   s'ils venaient à disparaître (dossier `storage/` écrasé par erreur), ce sont eux qui restaurent la
   part d'avance, l'exercice, la messagerie et les signatures.

### B. Savoir CE QUI manque à la base en ligne (préalable à tout)

Laravel tient la liste des migrations déjà jouées dans la table **`migrations`**. Sans SSH, on la
lit depuis phpMyAdmin — onglet **SQL** de la base `anatt_missions` :

```sql
SELECT migration, batch FROM migrations ORDER BY id;
```

Comparez le résultat avec le contenu de `backend/database/migrations/` de la nouvelle version
(noms de fichiers sans `.php`). **Tout nom présent dans le dossier et absent de la table est une
migration à appliquer.** Notez-les : c'est exactement ce que la suite doit produire.

> Exemples : une base installée avant le 14/09 n'aura pas
> `2026_09_14_090000_renommer_categories_ordre_en_indice` — la bascule du vocabulaire
> `ORDRE_1/2/3` → `INDICE_*` reste donc à jouer. Une base antérieure à la **version 1.3**
> (octobre 2026) n'aura pas `2026_10_22_090000_add_sequence_to_lots_paiement` (cf. *Notes de
> version 1.3* ci-dessous).

### B bis. Mettre l'application en maintenance (quand une version l'exige)

Certaines mises à jour (la **1.4**, pour la migration du fuseau) exigent qu'**aucune écriture** n'ait
lieu entre l'envoi du code et la fin de la migration. Sans SSH, la maintenance se pose par une
tâche Cron ponctuelle, **avant** l'envoi du code :

```bash
/usr/local/bin/php /home/anatt/anatt-api/artisan down > /home/anatt/maintenance.log 2>&1
```

- L'API répond alors **503** à toute requête (`{"message":"Service Unavailable"}`) ; un SPA **1.4 ou
  plus récent** bascule sur son écran **Maintenance**, qui revérifie l'API toutes les 30 s et ramène
  l'utilisateur à sa page dès qu'elle répond. Le SPA servi pendant l'opération est encore l'**ancien**
  (il n'est remplacé qu'au § F) : lors de la mise à jour **1.3 → 1.4**, ses écrans échouent donc sans
  message — prévenez les utilisateurs. `/up` reste à 200 : ne l'utilisez pas pour juger de la fin de
  maintenance.
- Les commandes `artisan` (migrations, purge des caches) fonctionnent normalement en maintenance.
- La sortie de maintenance (`artisan up`) termine la commande de migration du § D : elle n'est
  jouée que si tout ce qui précède a réussi. Un échec laisse donc l'application **en maintenance** —
  c'est voulu : corrigez (ou revenez en arrière, § H), puis lancez `artisan up` par une tâche Cron.
  Sur une instance qui n'était pas en maintenance, `artisan up` ne fait rien (« already up »).
- Supprimez la tâche `down` dès qu'elle a tourné, comme toutes les tâches ponctuelles.
- Si la mise à jour renvoie aussi `vendor/`, ajoutez `--render="errors::503"` à la commande : un
  `down` simple a besoin de `vendor/` pour répondre 503, et l'API répondrait 500 pendant l'échange
  (`UPLOAD-VENDOR.md` §4).

### C. Uploader le nouveau code de l'API

Dans `anatt-api/` (FTP), écrasez `app/`, `config/`, `database/`, `public/`, `resources/`,
`routes/`, ainsi que `bootstrap/app.php` et `bootstrap/providers.php`.

**Ne touchez pas** à :

- `anatt-api/.env` — il porte vos identifiants de base et votre `APP_KEY` ;
- `anatt-api/storage/` — il porte les PDF générés, les sauvegardes et les logs ;
- `anatt-api/bootstrap/cache/` — à **vider**, jamais à écraser par le dossier local (§ E).

Re-uploadez `vendor/` **uniquement** si `composer.lock` a changé (`composer install --no-dev
--optimize-autoloader` en local d'abord — cf. `UPLOAD-VENDOR.md` pour l'envoi zippé), en zips de **10 Mo au plus**
par envoi ; les droits des fichiers extraits (0777 / 0666) se remettent ensuite par la tâche du § 5.2.

> Le code doit être en place **avant** de migrer : les fichiers de migration que vous venez
> d'uploader sont précisément ce que la commande va exécuter.

### D. Appliquer les migrations — par tâche Cron (procédure de référence)

**cPanel > Cron Jobs** exécute du PHP en ligne de commande sans qu'aucun accès SSH soit ouvert.
C'est la voie normale de ce projet ; deux replis sont décrits plus bas pour les hébergeurs qui
ne l'offrent pas.

> Pour le déroulé pas-à-pas du jour J, avec les commandes prêtes à coller et les cases à cocher,
> voir **[`docs/runbook-mise-a-jour-cron.md`](docs/runbook-mise-a-jour-cron.md)**. La présente
> section explique *pourquoi* chaque étape est là.

**1. Vérifiez le binaire PHP.** Sur ce serveur (CloudLinux, **sans MultiPHP**), c'est
**`/usr/local/bin/php`** : il suit la version choisie dans « Sélectionner une version de PHP » (PHP 8.4.28
constaté le 10/12/2026). Le chemin `/opt/cpanel/ea-php84/root/usr/bin/php` des versions précédentes de ce guide
(hébergement MultiPHP) **n'existe pas** ici. Une migration lancée avec PHP 8.3 échouera sur le contrôle de
plate-forme de Composer ; une migration lancée avec PHP 8.5 sortira de la plage supportée (cf. §4).

Vérifiez-le d'abord avec une tâche de contrôle (cPanel > **Cron Jobs**, planification « Once per
five minutes » le temps du test) :

```bash
/usr/local/bin/php -v > /home/anatt/migration.log 2>&1
```

Ouvrez `/home/anatt/migration.log` dans le Gestionnaire de fichiers : il doit afficher `PHP 8.4.x`
(ni 8.3, ni 8.5).

**2. Listez d'abord, migrez ensuite.** Jamais l'inverse — `migrate:status` ne modifie rien et
confirme la liste établie en **B** :

```bash
/usr/local/bin/php /home/anatt/anatt-api/artisan migrate:status > /home/anatt/migration-status.log 2>&1
```

Le rapport distingue `Ran` (déjà jouée) de `Pending` (à jouer).

**3. Migrez** — une seule tâche, qui purge les caches, migre, purge de nouveau, puis sort de la
maintenance (sans effet si elle n'était pas posée) :

```bash
/usr/local/bin/php /home/anatt/anatt-api/artisan optimize:clear > /home/anatt/migration-run.log 2>&1 && /usr/local/bin/php /home/anatt/anatt-api/artisan migrate --force >> /home/anatt/migration-run.log 2>&1 && /usr/local/bin/php /home/anatt/anatt-api/artisan optimize:clear >> /home/anatt/migration-run.log 2>&1 && /usr/local/bin/php /home/anatt/anatt-api/artisan up >> /home/anatt/migration-run.log 2>&1
```

`--force` est obligatoire en production (il remplace la confirmation interactive, impossible en
Cron). La première purge fait lire aux migrations la configuration **à jour** : avec une
configuration en cache (`php artisan optimize`), elles liraient l'ancienne — en 1.4, la migration
du fuseau ne décalerait alors rien. Le `up` final n'est joué que si tout a réussi (§ B bis). La redirection `> ... 2>&1` est **essentielle** : sans SSH, ce fichier est votre seule
fenêtre sur ce qui s'est passé.

**4. Relisez le log**, confirmez que chaque migration attendue affiche `DONE`, puis
**supprimez les tâches Cron** — sinon elles se rejouent toutes les cinq minutes : `migrate`
serait sans effet, mais chaque passage **écrase le log** que vous étiez en train de lire.

Trois règles qui évitent les mauvaises surprises :

- **Une seule tâche active à la fois.** Créez la suivante après avoir supprimé la précédente.
  Deux tâches concurrentes se disputent les fichiers de log (d'où un fichier distinct par étape).
- **Le log va dans `/home/anatt/`**, jamais dans une racine web (`public_html/`, `omsemo.anatt.bj/`, `anatt-api/public/`) : il y
  serait téléchargeable par n'importe qui.
- **Pas de `%` dans la commande Cron.** Cron l'interprète comme un saut de ligne et tronque la
  commande ; un nom de fichier horodaté façon `$(date +%Y)` casse silencieusement la tâche.
  Gardez des noms de log fixes, ou échappez en `\%`.

> cPanel n'a pas de planification « une seule fois ». Réglez la tâche sur **« Once Per Five
> Minutes »**, laissez-la passer une fois, puis supprimez-la. Renseigner l'adresse e-mail du
> Cron Job vous donne en prime une copie de la sortie par courriel — une seconde fenêtre utile
> si le fichier de log n'a pas été écrit du tout (typiquement : mauvais chemin PHP).

#### Replis — si les tâches Cron ne sont pas disponibles

Les deux voies suivantes produisent le même résultat que la procédure ci-dessus. Elles ne servent
que si **cPanel > Cron Jobs** est absent ou désactivé chez votre hébergeur.

##### Repli A — Terminal cPanel *(si l'hébergeur l'a activé)*

cPanel > **Terminal**. Mêmes commandes, en interactif, avec la sortie à l'écran :

```bash
cd ~/anatt-api
/usr/local/bin/php artisan migrate:status
/usr/local/bin/php artisan optimize:clear
/usr/local/bin/php artisan migrate --force
/usr/local/bin/php artisan optimize:clear
/usr/local/bin/php artisan up        # si la maintenance a été posée (§ B bis)
```

##### Repli B — Migration à blanc en local, puis réimport *(aucun PHP en ligne de commande côté serveur)*

Si l'hébergeur n'offre **ni Cron ni Terminal**, on ne rédige pas le SQL à la main : on laisse
Laravel migrer une **copie** de la base de production sur votre poste, et on renvoie le résultat.
Aucune requête n'est écrite manuellement, donc aucune divergence possible avec ce qu'attend le code.

> Cette voie impose une **fenêtre de maintenance** : toute saisie faite en ligne entre l'export
> (étape 1) et le réimport (étape 6) serait perdue. Prévenez les utilisateurs et choisissez une
> heure creuse.

1. **Exporter la production** : phpMyAdmin > `anatt_missions` > **Exporter** > **Personnalisée** >
   cochez **« Ajouter DROP TABLE / VIEW »** > **Exécuter**. Vous obtenez `anatt_missions.sql`.
2. **Recréer la base en local** (phpMyAdmin local ou ligne de commande WAMP) : créez
   `anatt_prod_copie`, puis importez-y `anatt_missions.sql`.
3. **Pointer l'application locale sur cette copie** — dans `backend/.env`, le temps de l'opération :
   ```env
   DB_DATABASE=anatt_prod_copie
   ```
4. **Migrer la copie** depuis `backend/` :
   ```powershell
   php artisan migrate --force
   php artisan migrate:status     # tout doit afficher "Ran"
   ```
   Laravel joue **exactement** les migrations manquantes et met lui-même la table `migrations`
   à jour. Si une migration échoue, elle échoue **ici**, sur une copie, pas en production.
5. **Vérifier en local** : démarrez l'application (`php artisan serve` dans `backend/` **et**
   `npm run dev` dans `frontend/`, ou `start-dev.ps1`), connectez-vous, ouvrez la liste des OM
   et un état de paiement. C'est le test qui vaut la peine — il porte sur vos vraies données,
   pas sur un jeu de démonstration.
6. **Réexporter et réimporter** : exportez `anatt_prod_copie` (toujours avec **« Ajouter DROP
   TABLE »**, compression **gzip** si le fichier dépasse la limite d'upload de phpMyAdmin, souvent
   50 Mo), puis, dans le phpMyAdmin **de production**, sélectionnez `anatt_missions` > **Importer**
   > ce fichier. Les `DROP TABLE` en tête remplacent proprement l'ancien schéma.
7. **Remettre votre `.env` local** sur `DB_DATABASE=anatt_missions` pour ne pas continuer à
   travailler sur la copie.

> Si l'import phpMyAdmin s'interrompt (timeout sur un gros dump), déposez le `.sql` dans
> `/home/anatt/` par FTP et utilisez **phpMyAdmin > Importer > « sélectionner depuis le serveur »**,
> ou découpez l'export table par table.

### E. Après la migration : purger les caches de l'API

Laravel met en cache configuration, routes et vues. Après tout changement de code **ou** de `.env`,
l'ancienne version reste servie tant que ces caches ne sont pas vidés.

- Cron et Terminal : `php artisan optimize:clear` (déjà enchaîné dans la commande Cron ci-dessus).
- Repli B (aucun PHP CLI) : par **FTP ou Gestionnaire de fichiers**, videz ces trois dossiers
  (**gardez les dossiers eux-mêmes et leur `.gitignore`** — Laravel régénère le contenu à la
  requête suivante) :

  | Dossier | Contenu à supprimer | Ce que cela débloque |
  |---|---|---|
  | `anatt-api/bootstrap/cache/` | `config.php`, `routes-v7.php`, `packages.php`, `services.php` | Config et routes compilées (un `.env` modifié reste sinon sans effet) |
  | `anatt-api/storage/framework/views/` | les `*.php` | Vues Blade compilées (gabarits PDF) |
  | `anatt-api/storage/framework/cache/data/` | tout le contenu | Cache applicatif (`CACHE_STORE=file`) : matrice des permissions et paramètres système, sinon servis dans leur ancienne version |

### F. Frontend (SPA)

1. Récupérez le nouveau `frontend/dist/` (build local **ou** artefact CI `frontend-dist` du run `main`).
2. Dans **`/home/anatt/omsemo.anatt.bj/`** (⛔ jamais `public_html/`), **supprimez l'ancien dossier `assets/`
   et `index.html`**, puis envoyez le nouveau contenu de `dist/` **fichier par fichier, sans zip** (antivirus,
   § 6). Supprimer l'ancien `assets/` évite d'accumuler les bundles des
   versions précédentes (les noms portent un hachage : rien ne les écrase).
3. **Conservez `/home/anatt/omsemo.anatt.bj/runtime-config.js`** — il porte l'`apiUrl` de production. Le fichier
   livré dans `dist/` contient `apiUrl: ""` et casserait la connexion à l'API s'il l'écrasait.
4. **Purgez le cache** : <kbd>Ctrl</kbd>+<kbd>F5</kbd> (et navigation privée), plus le cache
   CDN/LiteSpeed le cas échéant. Vérifiez dans l'onglet Réseau que les `assets/*.js` chargés
   portent les nouveaux hachages.

### Notes de version 1.3 (octobre 2026)

Ce qui change pour la mise à jour d'une instance en 1.2 (revue d'octobre 2026) :

| Élément | À faire |
|---|---|
| **Migration** `2026_10_22_090000_add_sequence_to_lots_paiement` | À jouer (§ D). Ajoute `lots_paiement.sequence` (défaut 1 : les lots existants deviennent des lots initiaux) et remplace la clé unique du lot ; la nouvelle clé est créée **avant** la suppression de l'ancienne, ce qui reste compatible avec la clé étrangère `mission_id` sous MySQL. Rapide, sans transformation de données. |
| **`vendor/`** | **Inchangé** (`composer.lock` non modifié) : pas de ré-upload. |
| **`.env`** | Facultatif : `DB_RESTORE_BINARY` si le client `mysql` n'est pas dans le PATH (§ 5.1, § 9.1). |
| **Fichiers de paiement** | Les **nouveaux** fichiers sont rangés dans `storage/app/private/paiements/{mission_id}/`. Les anciens lots gardent leur chemin enregistré et restent re-téléchargeables : **ne rien déplacer**. ⚠️ Avant la 1.3, deux missions de **même objet** partageaient le même nom de fichier : le fichier de la plus ancienne a pu être écrasé par celui de l'autre. Contrôlez le contenu d'un tel fichier avant de le redéposer. |
| **SPA** | À redéployer (§ F) : suivi des gros lots, lots complémentaires, boutons Valider / Rejeter du circuit par OM, page de maintenance, restauration des sauvegardes, lien « PDF de l'OM » sur la fiche de l'OM (seul accès au PDF officiel). |
| **Comportement** | L'état des reliquats est désormais signé au montant **payable** : un état des reliquats déjà **validé** garde son montant scellé ; seuls les récapitulatifs établis ou rafraîchis après la mise à jour suivent la nouvelle règle. |
| **PDF de l'OM** | Il reprend les signatures de l'état des avances qui couvre l'OM (même code de vérification) et, après un amendement, affiche la répartition réelle (« Avance engagée », « Reliquat (ajusté par amendement) » ou « Trop-perçu ») avec le rappel de l'amendement ; le taux journalier affiché exclut le transport. Code et gabarit seuls (`app/`, `resources/views/`), **aucune migration**. ➜ **Videz `storage/app/private/ordres/`** après la mise à jour (Gestionnaire de fichiers : sélectionner le contenu du dossier, puis *Delete*) : un OM sans état ni amendement garde le même nom de fichier en cache, et son ancien PDF serait encore servi. Ce dossier n'est qu'un cache : les PDF se régénèrent au premier téléchargement. |
| **File d'attente** | Rien à faire en `QUEUE_CONNECTION=sync` (défaut). En `database`, la tâche Cron `queue:work` doit nommer les trois files (`--queue=paiements,etats,default`, §9) : l'ancienne ligne ne traitait que `default`. |
| **Code seul, sans action** | Un échec définitif de génération en file remet les versements `EN_ATTENTE` ; la liste des sauvegardes est triée de la plus récente à la plus ancienne ; `backend/docs/openapi.yaml` décrit l'API réelle. |
| **Fichiers supprimés** | `app/Http/Requests/StoreOrdreMissionRequest.php` et `UpdateOrdreMissionRequest.php` (inutilisés). Un envoi FTP ne supprime rien sur le serveur : effacez-les de `anatt-api/` par le Gestionnaire de fichiers. Laissés en place, ils restent inertes (jamais chargés). |
| **Restauration** | `db:restore` purge la matrice des permissions : plus besoin de vider `storage/framework/cache/data/` après une restauration. |
| **Correctifs des 23 au 25/10 (n° 17 à 32)** | Code seul (`app/`, `bootstrap/app.php`, seeders, SPA) : **aucune migration** de plus, `vendor/` inchangé. Le SPA est à redéployer : menu latéral accentué, « Amender » sur un OM soldé dont le reliquat n'est pas payé. Ils ne reprennent pas les données : un OM dont le trop-perçu a été recouvré **avant** la mise à jour reste `VALIDE`. Les comptes désactivés ne reçoivent plus de notification ni d'e-mail. Les erreurs de l'API (405, 404, 403, 422, 500) répondent en JSON même sans en-tête `Accept` (n° 29). Les états signés ensuite impriment la fonction du compte signataire quand *Paramètres › Signatures* ne la renseigne pas (n° 30) ; `ComptesCircuitSeeder` ne rétrograde plus un super administrateur (n° 31) ; `GET /admin/settings` renvoie `{}`, et non `[]`, sans réglage (n° 32). Contrôles : `docs/checklist-post-deploiement.md` §06. |

### Notes de version 1.4 (décisions D1 à D4, 26/10/2026)

Ce qui change pour la mise à jour d'une instance en 1.3 :

| Élément | À faire |
|---|---|
| **Fuseau horaire (D2)** | L'application passe à l'heure du Bénin (`config/app.php` : `APP_TIMEZONE`, défaut `Africa/Porto-Novo`). La migration `2026_10_26_090000_passer_horodatages_au_fuseau_applicatif` décale d'**une heure** toutes les colonnes date-heure déjà enregistrées (UTC → heure du Bénin) : chaque horodatage garde le même instant, les dates seules (départ, retour) ne bougent pas. ⚠️ **Mettez l'application en maintenance avant d'envoyer le code** (§ B bis, `artisan down`) et migrez dans la foulée (§ D : la commande purge les caches d'abord et finit par `artisan up`) : une écriture faite entre l'envoi de `config/app.php` et la migration serait déjà à l'heure du Bénin, puis décalée une seconde fois. La migration ne se joue qu'une fois ; elle s'annule par `migrate:rollback --step=1` (−1 h). Pour rester en UTC : `APP_TIMEZONE=UTC` dans le `.env` **avant** de migrer (la migration ne fait alors rien). |
| **PDF des OM** | ➜ **Videz `storage/app/private/ordres/`** après la migration, comme en 1.3 : un PDF d'OM resté en cache imprime ses heures de signature en UTC, une heure plus tôt que le PDF de l'état (toujours régénéré). Ce dossier n'est qu'un cache. |
| **Notifications (D1)** | Code seul. Elles visent les comptes actifs qui détiennent la permission de l'étape (droits effectifs), plus seulement les profils système : rôles personnalisés et droits accordés individuellement sont notifiés, un droit retiré ne l'est plus, le super administrateur ne l'est pas. Avec la matrice par défaut, les destinataires ne changent pas. |
| **SPA (D3, D4 et correctifs)** | À redéployer (§ F) : dépendances inutilisées retirées (bundle inchangé à l'usage) ; l'écran de génération recharge le lot après un échec (« Confirmer » ne reste plus affiché sur un lot passé en erreur) ; bandeau de l'écran Signatures lisible ; fiche et aperçu d'un OM amendé aux libellés du PDF ; écran Configuration e-mail listant les 7 notifications réelles ; fuseau affiché en lecture seule dans Paramètres ; une API en maintenance (503) ouvre l'écran Maintenance au lieu d'erreurs silencieuses. |
| **Réglages de Paramètres (28/10)** | Code seul (`app/`, `bootstrap/app.php`, `routes/`, SPA), **aucune migration**. Les réglages de l'écran *Paramètres*, jusque-là sans effet, sont appliqués : opérateurs MTN / Moov ouverts à la génération, tentatives de connexion par minute, durée de session, HTTPS forcé, journal des connexions échouées, mode maintenance, notifications par type, nom de l'application (titre de l'onglet, objet des e-mails). **Un réglage jamais enregistré ne change rien** ; mais les valeurs **déjà présentes** dans `settings.json` (enregistrées quand l'écran était « indicatif ») s'appliquent dès l'envoi du code — à relire avant la mise à jour (runbook, étape 1). La configuration SMTP de l'écran *Messagerie* l'est aussi : un serveur renseigné remplace le `MAIL_*` du `.env`. ⚠️ Relisez l'écran avant le premier « Enregistrer tout » : les valeurs affichées seront appliquées. En particulier, **« Forcer HTTPS » ne s'active qu'une fois AutoSSL en place** — en HTTP, l'API refuserait ensuite la requête qui le désactive (dépannage ci-dessous). Le **mode maintenance** de l'écran (503 sauf super administrateur) ne remplace pas `artisan down` pour une mise à jour (§ B bis). |
| **Refus expliqués (28-29/10)** | Code seul (`resources/lang/fr/validation.php` nouveau, SPA), **aucune migration**. Tout refus de l'API (422) s'affiche avec son motif, une seule fois et en français (« Cette adresse e-mail est déjà utilisée. », « Vous avez contrôlé cet état : le visa DAF revient à une autre personne. »). Le fichier de traduction part avec `resources/`, déjà écrasé à chaque mise à jour (§ C) ; sans lui, l'écran montrerait des clés brutes (`validation.unique`), `APP_LOCALE` et `APP_FALLBACK_LOCALE` valant `fr`. |
| **Dette technique soldée (29/10)** | Code seul, **aucune migration**, `.env` et `vendor/` inchangés. Cinq fichiers de l'API : `app/Console/Commands/DatabaseBackup.php` (n° 53 : deux sauvegardes de la même seconde ne s'écrasent plus, la seconde prend le suffixe `-2` ; cf. § 9.1), `app/Http/Requests/StoreAgentRequest.php` (n° 54 : un agent sans indice ni salaire brut est refusé avec « L'indice ou le salaire brut est requis pour déterminer la catégorie. ») `resources/lang/fr/validation.php` (n° 55 : « La date de retour doit être postérieure ou égale à la date de départ. », « La date de fin doit être postérieure ou égale à la date de début. »), `app/Services/AgentService.php` (n° 58 : même motif à l'import d'agents, sans réclamer la catégorie en plus) et `app/Http/Controllers/Api/BackupController.php` (messages « Sauvegarde créée. » / « Sauvegarde supprimée. » accentués). Ils partent avec `app/` et `resources/` (§ C). SPA à redéployer (§ F) : reconstruit avec Vue **3.5.44** stable au lieu de la 3.6 bêta (build par `npm ci`, § 2 ; aucun changement de comportement attendu), et l'écran du barème comme les exports de rapports affichent le motif du serveur à l'échec (n° 50). Contrôles : `docs/checklist-post-deploiement.md` §06, *Dette technique soldée*. |
| **Documentation** | Guide utilisateur (avec captures) et documentation technique régénérés en 1.4 ; galerie des écrans réels (`docs/00_galerie_index.html`). Rien à déployer. |
| **`vendor/`** | **Inchangé** (`composer.lock` non modifié). |

### G. Vérification

Déroulez la **checklist post-déploiement** (`docs/checklist-post-deploiement.md`) : santé `/up`,
connexion, puis la fonctionnalité livrée.

### H. Retour arrière

Si la vérification échoue :

1. **SPA** : videz `/home/anatt/omsemo.anatt.bj/` (gardez `.well-known/` et `cgi-bin/` ; ⛔ **jamais
   `public_html/`**) et réextrayez sur place le zip de l'étape A.2 resté dans `/home/anatt/`.
2. **Base** : phpMyAdmin > **Importer** le dump de l'étape A.1 (il contient les `DROP TABLE`,
   il remplace donc l'état actuel sans intervention manuelle).
3. **Code API** : re-uploadez le `anatt-api/` de la version précédente.

En sens inverse, une migration s'annule aussi par `php artisan migrate:rollback --step=1` (Cron
ou Terminal) : toutes les migrations du projet implémentent `down()`. Restaurer le dump reste malgré tout
plus sûr — un `rollback` ne rend pas les données qu'une migration a transformées.

---

## 10. Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| **500** sur l'API, page blanche | `storage/` non inscriptible ou `APP_KEY` vide | Permissions 755 sur `storage/` + `bootstrap/cache/` ; remplir `APP_KEY` |
| Erreur **CORS** dans la console | origine du SPA non autorisée | `CORS_ALLOWED_ORIGINS=https://omsemo.anatt.bj` dans le `.env` API |
| Le SPA affiche **404** sur une route (ex. /agents) au rafraîchissement | `.htaccess` SPA absent (fichier caché, souvent oublié à l'envoi) | Vérifier `/home/anatt/omsemo.anatt.bj/.htaccess` (fourni dans dist) |
| Appels API en **http** bloqués (mixed content) | API pas en HTTPS | AutoSSL sur le sous-domaine + `apiUrl` en `https://` |
| Connexion impossible / « Network error » | mauvaise `apiUrl` | Corriger `/home/anatt/omsemo.anatt.bj/runtime-config.js` |
| Écran de connexion : « L'adresse de l'API n'est pas configurée (http://localhost:8000) » | `runtime-config.js` écrasé par celui de `dist/` (`apiUrl: ""`) | Remettre `apiUrl: "https://api-omsemo.anatt.bj"`, puis <kbd>Ctrl</kbd>+<kbd>F5</kbd> |
| « Erreur de connexion » alors que l'API répond (curl OK) | SPA ouvert en `http://` ou en `www.` : origine refusée par `CORS_ALLOWED_ORIGINS` | Ouvrir `https://omsemo.anatt.bj` ; redéployer `/home/anatt/omsemo.anatt.bj/.htaccess` (redirige `http://` et `www.` vers HTTPS) |
| Envoi d'un zip refusé, signature `Sanesecurity.Foxhole.JS_Zip_20.UNOFFICIAL` | l'antivirus refuse tout zip contenant du JavaScript (SPA) | Envoyer le SPA fichier par fichier (§ 6) |
| Envoi d'une archive interrompu ou refusé | archive de plus de 10 Mo | La découper (§ 5) |
| Fichiers de l'API en `0666`, dossiers en `0777` | zip fait sous Windows (`tar`), sans droits Unix | Tâche Cron de remise en ordre (§ 5.2) |
| `Content-Security-Policy` absent des en-têtes du SPA | retiré par le serveur (point ouvert du 10/12/2026) | Voir l'hébergeur ; repli `<meta>` dans `frontend/index.html` (§ 6) |
| Écran de connexion : « Le serveur de l'API (…) ne répond pas » | API arrêtée, certificat, CORS, ou erreur PHP fatale (réponse sans en-têtes CORS) | Ouvrir `https://api-omsemo.anatt.bj/up` : page d'erreur → `storage/logs/laravel.log` ; OK → vérifier `CORS_ALLOWED_ORIGINS` puis `php artisan config:clear` |
| `Class ... not found` au chargement | `vendor/` incomplet | Re-uploader `vendor/` (composer install --no-dev en local) |
| Sauvegarde « Échec » | mysqldump introuvable | Renseigner `DB_DUMP_BINARY` (chemin fourni par le support de l'hébergeur) |
| Restauration « Échec » … *client mysql introuvable* | `mysql` hors du PATH | Renseigner `DB_RESTORE_BINARY` (ex. `/usr/bin/mysql`) |
| Restauration « Sauvegarde de sécurité impossible » | `mysqldump` ou `exec()` indisponible | Corriger `DB_DUMP_BINARY` ; à défaut, restaurer par import phpMyAdmin (§ Mise à jour, H) |
| Restauration interrompue (timeout, page d'erreur) | base volumineuse, `max_execution_time` | Relancer par tâche Cron `artisan db:restore <fichier> --force` (§ 9.1) |
| Heures décalées d'**une heure** à l'écran après la mise à jour 1.4 | migration du fuseau jouée avec une configuration en cache encore en UTC (aucun décalage appliqué), ou jouée deux fois | `migrate:status` : si la migration est `Ran` sans effet, `migrate:rollback --step=1` puis `optimize:clear` et nouvelle migration (§ D) ; en cas de doute, restaurer le dump de l'étape A |
| Le SPA reste sur « Maintenance en cours » | `artisan up` non joué (la migration a échoué, ou la tâche a été supprimée trop tôt) — ou **mode maintenance** de l'écran *Paramètres* activé | Lire `/home/anatt/migration-run.log`, corriger, puis tâche Cron ponctuelle `artisan up`. Si `artisan up` répond « already up » : se connecter en **super administrateur** (la connexion reste ouverte) et décocher *Paramètres › Maintenance* |
| Toutes les requêtes API répondent 403 « HTTPS requis » ou redirigent sans fin | « Forcer HTTPS » activé alors que le site n'est pas servi en HTTPS (certificat absent, ou HTTPS terminé en amont sans en-têtes de proxy de confiance) | Gestionnaire de fichiers : dans `anatt-api/storage/app/settings.json`, passer `"forceHttps": false` ; effet sous une minute (cache des réglages) |
| Les utilisateurs sont déconnectés trop tôt | *Durée de session* réglée trop courte dans *Paramètres › Sécurité* (elle remplace `SANCTUM_EXPIRATION`) | Augmenter la durée (5 à 1440 min) ; elle compte depuis la connexion |
| Génération MTN ou Moov refusée : « Les paiements … sont désactivés dans les Paramètres » | Opérateur désactivé dans *Paramètres › Paiements* | Le réactiver (super administrateur) ; les lots déjà générés restent confirmables |
| Lenteur 1er chargement | config non cachée | (Optionnel) `php artisan optimize`, par Terminal ou tâche Cron ponctuelle : il met en cache la configuration, les routes, les événements et les vues. Une fois la configuration en cache, une modification du `.env` reste **sans effet** jusqu'au prochain `optimize:clear` (§ Mise à jour, E). |

### Spécifique à la mise à jour (migrations sans SSH)

| Symptôme | Cause probable | Solution |
|---|---|---|
| La tâche Cron ne produit **aucun log** | mauvais chemin PHP, ou log écrit dans un dossier non inscriptible | Testez d'abord `php -v` (§ Mise à jour, D, étape 1) ; écrivez le log dans `/home/anatt/` |
| Cron : `Could not open input file: artisan` | chemin de `artisan` erroné | Chemin **absolu** complet : `/home/anatt/anatt-api/artisan` |
| Cron : `PHP Parse error` ou `syntax error, unexpected ...` | Cron exécuté avec une **ancienne version de PHP** | `/usr/local/bin/php -v` (§ Mise à jour, D, étape 1) ; version du compte dans « Sélectionner une version de PHP », à changer seulement après vérification des autres sites |
| Cron : `/opt/cpanel/ea-php84/root/usr/bin/php: No such file or directory` | ancienne commande (hébergement MultiPHP) | `/usr/local/bin/php` |
| `migrate` répond `Nothing to migrate` alors que des migrations manquent | le nouveau code n'a pas été uploadé **avant** de migrer | Uploadez `database/migrations/` (§ Mise à jour, C) puis relancez |
| `SQLSTATE[42S01] Table ... already exists` | la table a été créée à la main, mais sa ligne manque dans `migrations` | Insérez la ligne manquante : `INSERT INTO migrations (migration, batch) VALUES ('<nom_du_fichier_sans_.php>', (SELECT COALESCE(MAX(batch),0)+1 FROM migrations m));` puis relancez |
| 500 sur l'API **après** une migration réussie | caches applicatifs encore compilés sur l'ancien code | Purgez (§ Mise à jour, E) |
| Le SPA affiche encore l'ancienne version | bundle en cache navigateur/CDN | <kbd>Ctrl</kbd>+<kbd>F5</kbd>, navigation privée, purge LiteSpeed/Cloudflare ; vérifiez les hachages dans l'onglet Réseau |
| Import phpMyAdmin interrompu (« Maximum execution time ») | dump trop volumineux | Export **gzip**, ou dépôt FTP dans `/home/anatt/` + « Importer depuis le serveur », ou découpage table par table |
| Droits d'accès anciens **après un import phpMyAdmin** | la matrice des permissions est en cache sans expiration ; un import hors application ne la purge pas (seul `db:restore` le fait) | Videz `anatt-api/storage/framework/cache/data/` (§ Mise à jour, E) |
| Réglages perdus (part d'avance revenue à 70 %, SMTP vide) après une mise à jour | `storage/` écrasé : `settings.json` n'est pas dans la base | Restaurez `storage/app/settings.json` depuis la copie faite au § Mise à jour, A.4 |

---

## Récapitulatif des artefacts à uploader

### Première installation

| Source (local) | Destination (cPanel) |
|---|---|
| `backend/` (avec `vendor/`) | `anatt-api/` |
| `backend/.env.production.example` → rempli | `anatt-api/.env` |
| `frontend/dist/` (build local **ou** artefact CI `frontend-dist`), fichier par fichier | `/home/anatt/omsemo.anatt.bj/` |
| `anatt_prod.sql` | importé via phpMyAdmin |

### Mise à jour d'une instance en ligne

| Source (local) | Destination (cPanel) | Remarque |
|---|---|---|
| `backend/app/ bootstrap/ config/ database/ public/ resources/ routes/` | `anatt-api/` (écrasement) | **Avant** de migrer |
| `backend/vendor/` (zippé) | `anatt-api/` | **Seulement** si `composer.lock` a changé |
| `frontend/dist/` (sans `runtime-config.js`), fichier par fichier | `/home/anatt/omsemo.anatt.bj/` | **Après** la migration ; supprimer l'ancien `assets/` d'abord |
| — | `anatt-api/.env` | **Ne pas toucher** |
| — | `anatt-api/storage/` | **Ne pas toucher** (PDF, fichiers de paiement, sauvegardes, `settings.json`, paraphes) |
| — | `/home/anatt/omsemo.anatt.bj/runtime-config.js` | **Ne pas toucher** (porte l'`apiUrl` de prod) |
| — | `public_html/` | **Jamais** : racine d'`anatt.bj` et de 8 autres sous-domaines |
