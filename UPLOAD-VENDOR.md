# Zipper & uploader `vendor/` sur cPanel (rapide)

Le dossier `backend/vendor/` de production (95 paquets, plusieurs milliers de fichiers) est
**trop lent à envoyer fichier par fichier** en FTP. On l'envoie donc **zippé** (un seul fichier),
puis on l'extrait directement dans cPanel.

> `vendor/` n'est pas versionné (régénérable). À refaire après chaque changement de
> dépendances backend (`composer.json` / `composer.lock`).
>
> *Relu le 27/10/2026 contre le code (version 1.4).* Les chiffres viennent de `composer.lock` : 95 paquets
> de production, 51 de développement, et les bornes PHP. Le 25/10, un `vendor/` construit par la commande
> du §1 a été démarré avec `APP_ENV=production` : la migration et les seeders de production passent ; la
> santé `/up`, la connexion et les exports de rapports en `.xlsx` (PhpSpreadsheet) et `.pdf` (DomPDF)
> répondent. Le 27/10, l'échange de `vendor/` sur une API en service a été rejoué, avec et sans
> maintenance (§4).

---

## 0. Faut-il renvoyer `vendor/` ?

**Seulement si `backend/composer.lock` a changé** depuis la version en ligne. Pour le savoir,
comparez le lock entre le commit déployé et le nouveau :

```powershell
cd C:\wamp64\www\anatt-ordre-mission
git diff --stat <commit-deploye> HEAD -- backend/composer.lock
```

Aucune ligne affichée → `vendor/` est inchangé : **ne rien envoyer**, passez directement au
déploiement du code (`DEPLOY-CPANEL.md` § *Mise à jour*).

> **Mise à jour du 02/12/2026** : `composer.lock` a changé le 11/11 (Symfony 7.4.23, même nombre de paquets) →
> **renvoyer `vendor/`** si `vendor/symfony/http-kernel/Kernel.php` en ligne affiche encore `7.4.22`.
> Déroulé : `docs/mise-a-jour-2026-12-02.md`.
>
> **Maintenance du 04/11/2026** : `composer.lock` **a changé** (correctifs de sécurité : Laravel 12.71, Guzzle,
> PhpSpreadsheet 1.30.7, Symfony…) → **renvoyer `vendor/`**. Même nombre de paquets (95 de production, 51 de
> développement). Déroulé : `docs/mise-a-jour-2026-11-04.md`.
>
> **Versions 1.3 et 1.4** : `composer.lock` n'a pas changé depuis la 1.2 → **pas de ré-upload de
> `vendor/`** (cf. *Notes de version* de `DEPLOY-CPANEL.md`). La 1.4 ne retire des dépendances que
> **côté SPA** (`@vueuse/core`, `lucide-vue-next`, `vue-pdf-embed` dans `frontend/package.json`) :
> elles sont absentes du `dist/` construit, rien à faire sur le serveur pour elles.

---

## 1. (Re)générer le `vendor/` de production

À faire **uniquement** si les dépendances ont changé (sinon passez à l'étape 2).

> **PHP 8.4 (8.4.x) obligatoire, en local comme sur le serveur, en 64 bits.** `composer.lock`
> l'encadre des deux côtés :
> - **minimum 8.4** : Symfony 8 (`clock`, `css-selector`, `event-dispatcher`, `string`,
>   `translation`) et `spatie/laravel-activitylog` exigent PHP ≥ 8.4 ;
> - **maximum 8.4.x** : `phpoffice/phpspreadsheet` 1.30.7 (fichiers Moov `.xlsx`, import Excel des
>   agents, exports) déclare `php <8.5.0`.
>
> Ce que cela provoque :
> - en local, sous PHP 8.3 **ou 8.5**, `composer install` refuse avec *« Your lock file does not
>   contain a compatible set of packages »*. Sélectionnez PHP 8.4 dans WAMP (ou appelez son
>   `php.exe`) ;
> - Composer écrit dans `vendor/composer/platform_check.php`, chargé à **chaque** requête, le
>   minimum 8.4 et l'exigence d'un PHP **64 bits**. Si le **site** cPanel tourne en 8.3 ou en
>   32 bits, l'API répond 500 sur tous les appels (`DEPLOY-CPANEL.md` §4) ;
> - ce contrôle ne vérifie **pas** le maximum : un site en PHP 8.5 démarrerait, mais hors de la
>   plage que déclare PhpSpreadsheet. Restez en 8.4.
> - **8.4.0 accepté (provisoire, 04/11/2026)** : `composer.json` fixe `config.platform.php` à `8.4.0`,
>   le serveur de production n'ayant pas de 8.4.1+. Composer résout donc les composants Symfony en 8.0.x.
>   À retirer dès que l'hébergeur passe en 8.4.1 ou plus (`CHANGELOG.md`, *Repli compatible PHP 8.4.0*).

```powershell
cd C:\wamp64\www\anatt-ordre-mission\backend
php -v                          # doit afficher PHP 8.4.x
php -r "echo PHP_INT_SIZE;"     # doit afficher 8 (PHP 64 bits)
php C:\composer\composer.phar install --no-dev --optimize-autoloader --prefer-dist
```

> `--no-dev` retire les 51 paquets de développement (Pest, PHPUnit, Pint, Telescope, Faker, Sail,
> Pail, Collision, Mockery…), ce qui est indispensable en prod. L'application le
> supporte : Telescope n'est enregistré qu'en environnement `local` **et** s'il est installé
> (`AppServiceProvider`), et le seeder de production n'utilise pas Faker.
>
> `--prefer-dist` récupère les archives des paquets. Si Composer retombe sur des **clones git**
> (réseau filtré, quota GitHub), chaque paquet embarque son dossier `.git` et `vendor/` gonfle
> de plusieurs centaines de Mo. Vérifiez qu'il n'y en a aucun avant de zipper :
>
> ```powershell
> (Get-ChildItem vendor -Recurse -Directory -Force -Filter .git).Count   # doit afficher 0
> ```
>
> Pour retravailler en local ensuite (tests, lint) : `php C:\composer\composer.phar install`.

---

## 2. Zipper `vendor/`

`zip` n'étant pas disponible, on utilise PowerShell (`Compress-Archive`) :

```powershell
cd C:\wamp64\www\anatt-ordre-mission\backend
if (Test-Path vendor.zip) { Remove-Item vendor.zip -Force }
Compress-Archive -Path vendor -DestinationPath vendor.zip -CompressionLevel Optimal -Force
```

Résultat : `backend\vendor.zip`. L'archive contient `vendor/` à sa racine,
donc l'extraction recrée correctement `anatt-api/vendor/`.

**Vérifiez le contenu avant l'envoi** (obligatoire) :
```powershell
Add-Type -AssemblyName System.IO.Compression.FileSystem
([System.IO.Compression.ZipFile]::OpenRead("$PWD\vendor.zip")).Entries |
  Where-Object FullName -eq 'vendor/autoload.php' | Select-Object FullName
```
Doit afficher `vendor/autoload.php`, avec une barre **oblique** (`/`).

Si rien ne s'affiche, l'archive est inutilisable sur le serveur. Les anciennes versions du module
d'archive de Windows PowerShell 5.1 écrivent les chemins avec des barres obliques inverses
(`vendor\autoload.php`). L'extraction cPanel, sous Linux, produit alors des fichiers nommés
littéralement `vendor\autoload.php` à la racine de `anatt-api/`, et l'API casse. Recréez l'archive
avec le `tar` intégré à Windows 10 et 11, qui écrit des `/`, puis refaites la vérification :

```powershell
Remove-Item vendor.zip -Force
tar -a -c -f vendor.zip vendor
```

---

## 3. Uploader en FTP

Déposez **`vendor.zip`** dans `/home/anatt/anatt-api/`
(via FileZilla : glissez le fichier dans le dossier `anatt-api`).

---

## 4. Extraire dans cPanel

Entre le renommage de l'ancien `vendor/` (étape 2) et la fin de l'extraction (étape 3), l'API n'a
plus de dépendances : **chaque requête répond 500**. Posez donc la maintenance **avant**, par une
tâche Cron ponctuelle (comme `DEPLOY-CPANEL.md` § *Mise à jour* B bis), avec l'option `--render` :

```bash
/opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan down --render="errors::503" > /home/anatt/maintenance.log 2>&1
```

> **Pourquoi `--render`.** Un `artisan down` simple laisse Laravel répondre le 503 lui-même : il lui
> faut donc `vendor/`, et pendant l'échange l'API répond quand même 500. Avec `--render`, la page 503
> est calculée d'avance et servie par `public/index.php` **avant** le chargement de `vendor/` : l'API
> répond 503 pendant tout l'échange, et le SPA affiche son écran *Maintenance* au lieu d'erreurs.
> (Le corps est alors une page HTML, plus `{"message":"Service Unavailable"}` : le SPA ne regarde que
> le code 503.) Constaté le 27/10/2026 : sans `vendor/`, `/api/*` répond 503 avec `--render`, 500 sans.

Supprimez la tâche dès qu'elle a tourné (`maintenance.log` doit afficher *« Application is now in
maintenance mode. »*), puis :

1. **cPanel → Gestionnaire de fichiers** → dossier `anatt-api/`.
2. **Renommez** l'ancien `vendor/` en `vendor_old/` (clic droit → *Rename*). Extraire par-dessus
   laisserait en place les fichiers des paquets retirés ; `vendor_old/` sert aussi de retour arrière.
3. Clic droit sur `vendor.zip` → **Extract** (Extraire) → confirmez la destination `anatt-api/`.
4. Vérifiez que `anatt-api/vendor/autoload.php` existe.
5. **Videz** `anatt-api/bootstrap/cache/packages.php` et `services.php` (supprimez les deux
   fichiers, gardez le dossier) : ils listent les paquets découverts avec l'ancien `vendor/`, et
   Laravel les régénère seul à la requête suivante.
6. **Supprimez** `vendor.zip` du serveur (plus utile).
7. **Sortez de maintenance** — mais seulement après les vérifications du §5 :
   - `vendor/` renvoyé **avec une mise à jour du code** : rien à ajouter, la commande de migration de
     `DEPLOY-CPANEL.md` § D se termine par `artisan up` ;
   - `vendor/` renvoyé **seul** : une tâche Cron ponctuelle, à supprimer après son passage :

     ```bash
     /opt/cpanel/ea-php84/root/usr/bin/php /home/anatt/anatt-api/artisan up > /home/anatt/maintenance.log 2>&1
     ```

     `maintenance.log` doit afficher *« Application is now live. »*. Cette commande a besoin de
     `vendor/` : si elle échoue, l'extraction est incomplète (§5).

---

## 5. Vérifier

Ouvrez `https://api-omsemo.anatt.bj/up` → page de santé (200). `/up` traverse Laravel même en
maintenance : un 200 prouve que le nouveau `vendor/` se charge (sans lui, `/up` répond 500). Sortez
ensuite de maintenance (§4, étape 7), puis connectez-vous au SPA — en maintenance, la connexion
répond 503 et le SPA reste sur son écran *Maintenance*.

- Tout est bon → **supprimez `vendor_old/`**.
- `Class ... not found` → `vendor/` incomplet : refaites l'extraction (ou re-zippez/ré-uploadez),
  et vérifiez que l'étape 4.5 a bien été faite.
- `Your Composer dependencies require a PHP version ">= 8.4.0"` → la version PHP du **site** est
  trop basse : *Select PHP Version* → 8.4.
- `Your Composer dependencies require a 64-bit build of PHP` → le PHP du site est en 32 bits :
  choisissez un PHP 8.4 en 64 bits.
- Des fichiers nommés `vendor\…` apparaissent à la racine de `anatt-api/` → l'archive a été écrite
  avec des `\` (§2) : supprimez-les, recréez l'archive avec `tar`, puis réextrayez.
- Impossible de corriger tout de suite → **retour arrière** : supprimez `vendor/`, renommez
  `vendor_old/` en `vendor/`, videz de nouveau `bootstrap/cache/packages.php` et `services.php`,
  puis sortez de maintenance (§4, étape 7).
- Le SPA reste sur l'écran *Maintenance* alors que `/up` répond 200 → la sortie de maintenance n'a
  pas été jouée : lancez la tâche `artisan up` (§4, étape 7).

---

## Mémo des chemins

| Local | Serveur cPanel |
|---|---|
| `backend\vendor.zip` | `/home/anatt/anatt-api/vendor.zip` → extraire → `vendor/` |
| — | `/home/anatt/anatt-api/vendor_old/` (ancien `vendor/`, à supprimer après vérification) |
| — | `/home/anatt/maintenance.log` (sortie des tâches `down` / `up`, hors des dossiers publics) |

Voir `DEPLOY-CPANEL.md` pour le déploiement complet et `docs/runbook-mise-a-jour-cron.md` pour le
déroulé d'une mise à jour.
