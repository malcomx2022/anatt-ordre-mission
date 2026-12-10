# Checklist de vérification post-déploiement — ANaTT Ordres de mission

> À dérouler **après le déploiement** sur cPanel. Chaque bloc confirme un maillon : d'abord l'API
> Laravel (`anatt-api/`), puis les fichiers du SPA, la connexion à l'API, le cache, les parcours et
> les correctifs livrés.
>
> - **SPA** : `https://omsemo.anatt.bj` (contenu de `frontend/dist/` dans `/home/anatt/omsemo.anatt.bj/`)
> - **API** : `https://api-omsemo.anatt.bj` (application Laravel dans `anatt-api/`, racine `anatt-api/public`)
>
> ⛔ Compte cPanel **partagé** : `public_html/` porte `anatt.bj` et 8 autres sous-domaines (rien de cette
> application n'y va, ne jamais le vider) ; l'utilisateur MySQL `anatt_ulrichs` sert 11 autres bases (ne jamais
> changer son mot de passe ; l'API utilise `anatt_oms`). *Corrigé le 10/12/2026* d'après le serveur réel.
>
> Référence détaillée : [`DEPLOY-CPANEL.md`](../DEPLOY-CPANEL.md) — pour une **mise à jour**, lire d'abord
> ses *Notes de version* : 1.3 (migration, `vendor/` inchangé, SPA à redéployer) et 1.4 (maintenance,
> migration du fuseau, SPA à redéployer).
>
> Sauf mention contraire, tout se vérifie **sans créer de données** en production : les contrôles
> qui génèrent un lot ou restaurent une base se font sur une instance de **recette**.
>
> *Relu le 24/10/2026 contre le code* : contrôles des correctifs n° 17 à 32 ajoutés (§06, *Correctifs
> des 23 au 25/10* ; n° 29 à 32 le 25/10) — code seul, **aucune migration de plus** que celle de la 1.3.
> *Complété le 28/10/2026* : réglages de *Paramètres* appliqués et part de la mission (§06, dernière sous-section) ;
> puis messagerie appliquée (e-mail de test, motif des refus), session conservée sur erreur passagère et écran 500 (§05, §06).
> puis motif d'un refus affiché par *Paramètres* et e-mail en échec sans effet sur l'action qui notifie (§06).
> *Complété le 29/10/2026* : motif de **tout** refus affiché une fois, en français (§06, *Refus expliqués*) ;
> puis textes accentués et pages d'erreur (§06, *Textes et pages d'erreur*) ;
> puis, après la dette technique (n° 50 à 58) : refus du barème et des exports, agent sans indice,
> mission aux dates inversées, sauvegardes rapprochées, restauration chez l'hébergeur et recette
> automatisée facultative (§06, *Dette technique soldée*) — code seul, **aucune migration**.
> *Relu le 27/10/2026 (version 1.4)* : sortie de maintenance (§01), cache des PDF d'OM à vider aussi en 1.4
> (§04), comportement réel de l'écran Maintenance (§05), contrôles de la 1.4 précisés (§06).

---

## 01 · API Laravel

Le back-end doit répondre **avant** tout test du SPA.

- [ ] **Santé** : `https://api-omsemo.anatt.bj/up` renvoie la page de santé Laravel en **200**.
- [ ] **Route API** : un POST sur `/api/auth/login` répond en JSON ; un GET renvoie une erreur JSON (route vivante, pas une page cPanel).
- [ ] **`.env` serveur correct** : `APP_ENV=production`, `APP_DEBUG=false`, `APP_KEY` renseignée, `APP_URL=https://api-omsemo.anatt.bj`, `CORS_ALLOWED_ORIGINS=https://omsemo.anatt.bj`.
- [ ] **Base de données** : `DB_DATABASE / DB_USERNAME / DB_PASSWORD` valides et **schéma à jour**.
- [ ] **Sortie de maintenance** : `https://api-omsemo.anatt.bj/api/auth/me` répond **401 en JSON**, pas **503**. `/up` ne le prouve pas : il répond 200 même en maintenance. Un 503 = `artisan up` non joué, ou la commande de migration s'est arrêtée avant lui (relire son log, `DEPLOY-CPANEL.md` § *Mise à jour*, B bis et D).
- [ ] **Aucune migration en attente** : dans phpMyAdmin, `SELECT migration FROM migrations ORDER BY id;` contient bien **tous** les noms de fichiers de `backend/database/migrations/` (sans `.php` ; **34** en version 1.4). Un nom manquant = migration non jouée. Voir `DEPLOY-CPANEL.md` § *Mise à jour*, B et D.
- [ ] **PHP 8.4.x 64 bits** sélectionné — ni 8.3 (minimum imposé par `composer.lock` : l'API renvoie 500 sur tous les appels), ni 8.5 (`phpoffice/phpspreadsheet` déclare `<8.5.0`, l'API démarrerait hors plage supportée ; cf. `DEPLOY-CPANEL.md` §4), extensions actives : `mbstring, openssl, pdo_mysql, tokenizer, xml, dom, simplexml, xmlreader, xmlwriter, ctype, json, iconv, fileinfo, gd, zip, zlib, bcmath, curl`. Cette liste est celle qu'exige `composer.lock` : `dom`, `gd` et `iconv` pour les PDF, `zip` et `xml*` pour les fichiers `.xlsx`, `zlib` pour les sauvegardes `.gz` (`DEPLOY-CPANEL.md` §4).
- [ ] **Permissions** : `storage/` (récursif) et `bootstrap/cache/` en écriture (755/775) — sinon erreur 500 au premier appel. Après extraction d'un zip fait sous Windows, aucun dossier en `0777` ni fichier en `0666` : dossiers `0755`, fichiers `0644`, `.env` `0640` (tâche de remise en ordre, `DEPLOY-CPANEL.md` § 5.2).
- [ ] **`.env` inaccessible** : `https://api-omsemo.anatt.bj/.env` répond **403 ou 404** (ce serveur répond 403) ; un **200** est une alerte.
- [ ] **Caches applicatifs vidés** après changement de code ou de `.env` : `php artisan optimize:clear` (ou `config:clear` + `view:clear`).
- [ ] **HTTPS (AutoSSL)** actif sur `api-omsemo.anatt.bj`.
- [ ] **File d'attente cohérente** : avec `QUEUE_CONNECTION=sync` (défaut du gabarit de production), rien à faire. Avec `database`, la tâche Cron `queue:work --queue=paiements,etats,default --stop-when-empty` (chaque minute) est **active** et nomme bien les **trois files** — sinon les gros lots restent « en file d'attente » et l'écran finit par afficher « la file de traitement ne répond pas » (`DEPLOY-CPANEL.md` §9, `backend/docs/queues.md`).
- [ ] **Sauvegarde planifiée** : une tâche Cron la déclenche. La ligne recommandée est `schedule:run` chaque minute : elle lance la sauvegarde de 02:00 et la purge quotidienne des jetons Sanctum expirés. L'ancienne ligne `db:backup --compress` à 02:00 suffit pour la sauvegarde seule. **Une seule des deux**, sinon la sauvegarde est prise deux fois (`DEPLOY-CPANEL.md` §9). Le lendemain, un fichier daté apparaît dans `anatt-api/storage/app/backups/`. Avec `schedule:run`, la sortie de la sauvegarde va dans `storage/logs/backup.log`, qui ne doit contenir aucune erreur `mysqldump`/`exec`. La ligne `db:backup` seule n'écrit pas ce fichier : renseignez l'adresse e-mail du Cron Job pour recevoir la sortie.

> Sur mutualisé sans SSH, les commandes `artisan` passent par une **tâche Cron ponctuelle** (voie la plus
> largement disponible) ou le **Terminal cPanel** s'il est activé, avec le binaire PHP du serveur —
> `/usr/local/bin/php /home/anatt/anatt-api/artisan …` (CloudLinux sans MultiPHP : il suit la version de
> « Sélectionner une version de PHP », PHP 8.4.28 constaté le 10/12/2026 ; le chemin
> `/opt/cpanel/ea-php84/…` des anciennes versions de ce guide n'existe pas ici). Si l'hébergeur n'offre
> ni l'un ni l'autre, la base se met à jour par **migration à blanc en local puis réimport**
> (`DEPLOY-CPANEL.md` § *Mise à jour*, D, *Repli B*).

---

## 02 · Fichiers du SPA en place

Le bon build est réellement servi.

- [ ] `index.html` et un dossier `assets/` frais sont présents dans `/home/anatt/omsemo.anatt.bj/` (anciens `assets/*.js` supprimés avant l'upload — pas de fichiers orphelins ; envoyés fichier par fichier, l'antivirus refusant un zip qui contient du JavaScript). `public_html/` n'a pas été touché : `https://anatt.bj` répond comme avant.
- [ ] Favicons et `site.webmanifest` uploadés (l'onglet affiche l'icône ANaTT).
- [ ] `.htaccess` de réécriture SPA présent : un rechargement direct sur `/ordres` ou `/missions/1/etat` renvoie l'app, pas une 404 Apache.

> ⚠️ **Variante « sans runtime-config.js » :** ne **pas** écraser le `runtime-config.js` du serveur — il porte l'URL de l'API en production.

---

## 03 · Configuration de l'API (côté SPA)

Le SPA parle au bon back-end.

- [ ] `/home/anatt/omsemo.anatt.bj/runtime-config.js` pointe l'API de prod : `window.__ANATT_CONFIG__.apiUrl = "https://api-omsemo.anatt.bj"` (sans slash final).
- [ ] L'API répond depuis le SPA (dashboard qui charge ses KPIs = preuve que le SPA atteint l'API en HTTPS).
- [ ] Aucune erreur **CORS** ni **Mixed-Content** en console (SPA et API en HTTPS ; origine `omsemo.anatt.bj` autorisée).

---

## 04 · Purge du cache

Le symptôme « page blanche » venait d'un bundle mis en cache.

- [ ] Rechargement forcé <kbd>Ctrl</kbd>+<kbd>F5</kbd> (et test en navigation privée).
- [ ] Cache CDN / proxy purgé le cas échéant (Cloudflare, LiteSpeed cPanel…).
- [ ] Onglet Réseau : les `assets/*.js` chargés portent les nouveaux hachages (ex. `EtatDetailView-*.js` en **200**, pas un ancien nom en `304`).
- [ ] **Cache des PDF d'OM** vidé quand la version change ce que le PDF de l'OM imprime — c'est le cas de la 1.3 (gabarit) **et de la 1.4** (heure du Bénin) : `anatt-api/storage/app/private/ordres/` est vide juste après la mise à jour, puis se remplit au fil des téléchargements. En 1.4, un PDF d'OM resté en cache imprime ses heures de signature en UTC, une heure plus tôt que le PDF de l'état, toujours régénéré : les deux documents ne concorderaient plus.

---

## 05 · Parcours de fumée

Connecté en Super Administrateur. Chaque route rend son écran, **sans page blanche**.

| Route | Attendu |
| --- | --- |
| `/login` | Formulaire + logo ANaTT centré ; connexion OK |
| `/` | Tableau de bord : KPIs et graphiques chargés |
| `/missions` | Liste des missions, deux badges d'état par ligne (Av. / Rel.) |
| `/missions/1/etat` | Carte « Aucun état des avances pour cette mission » (plus de page blanche) |
| `/ordres` | Table des OM, filtres statut / zone / opérateur |
| `/paiements` | Liste des lots ; génération MTN/Moov accessible |
| `/etats` | File de travail des états de paiement |
| `/paiements/regularisations` | Liste des trop-perçus (vide sur une instance neuve), total à recouvrer |
| `/admin/roles` | Matrice des permissions (8 profils système) |
| `/admin/sauvegardes` | Liste des sauvegardes ; boutons Télécharger / Restaurer |
| `/admin/email` | Configuration e-mail : bandeau « Serveur renseigné… Serveur vide… », boutons « Envoyer un e-mail de test » et « Enregistrer », 7 notifications |
| `/500?redirect=/ordres` | Écran « Erreur serveur » (accents corrects) ; « Réessayer » ouvre `/ordres`, toujours connecté |
| `/maintenance` | Écran Maintenance : nouvelle vérification de l'API dans 30 s, puis retour seul à l'accueil (l'API répond) ; heure de fin affichée seulement avec `?fin=` |

> `/missions/1/etat` suppose qu'une mission n° 1 existe ; sur une instance neuve, prendre l'identifiant
> d'une mission réelle ou passer cette ligne.

- [ ] Les 13 routes ci-dessus rendent leur écran, zéro page blanche.
- [ ] Console navigateur sans erreur rouge sur ces pages.

---

## 06 · Correctifs livrés (main)

Vérifier ce qui a changé dans ce build.

- [ ] **Fiche d'état** : une mission sans récapitulatif affiche la carte d'état vide + bouton « Établir le récapitulatif des avances » (c'était le cas de la page blanche ; titre de l'écran au pluriel « États de paiement »).
- [ ] **Filtre missions** : une mission dont le reliquat est « Visé DAF » (avance déjà validée) remonte bien sous le filtre **Visé DAF** (le filtre couvre désormais les deux tranches, cohérent avec les deux badges affichés).
- [ ] **File de travail** : un Super Administrateur ouvre `/etats` sur « Tous », pas piégé sur une file vide (un acteur dédié — contrôleur / DAF / DG — atterrit toujours sur sa propre file).

### Version 1.3 (revue d'octobre 2026)

- [ ] **Migration** : `2026_10_22_090000_add_sequence_to_lots_paiement` figure dans la table `migrations`.
- [ ] **API sans en-tête Accept** : ouvrir `https://api-omsemo.anatt.bj/api/auth/me` dans un navigateur répond **401 en JSON** (`{"message":"Non authentifie."}`), plus une page 500.
- [ ] **Liste des lots** (`/paiements`) : les lots existants s'affichent et restent **re-téléchargeables** (fichiers antérieurs à la mise à jour inclus).
- [ ] **Sauvegardes** (`/admin/sauvegardes`, SUPER_ADMIN) : « Nouvelle sauvegarde » réussit, puis l'icône **Télécharger** récupère le fichier. *(La restauration se teste sur une base de recette, jamais en production.)*
- [ ] **Signatures** (`/admin/signatures`) : téléverser un paraphe réussit (il était envoyé vide avant la 1.3).
- [ ] **Rapport mensuel** (`/rapports/mensuel`) : le mois proposé par défaut est bien le mois **en cours**.
- [ ] **Part d'avance** : connecté avec un profil **non administrateur** (gestionnaire OM), `GET /api/admin/parametres/part-avance` répond `200` avec la valeur configurée (70 par défaut), et l'écran de retranscription affiche la répartition avec cette part — pas un 70 % figé.
- [ ] **États de reliquats déjà validés** : leur montant scellé est **inchangé** après la mise à jour (la nouvelle règle « montant payable » ne s'applique qu'aux récapitulatifs établis ou rafraîchis ensuite).
- [ ] **Fichiers de paiement** : à la **première génération réelle** après la mise à jour, le fichier apparaît dans `anatt-api/storage/app/private/paiements/{mission_id}/` (Gestionnaire de fichiers cPanel). Ne déplacer aucun ancien fichier.
- [ ] **Réglages conservés** : `anatt-api/storage/app/settings.json` est toujours présent et l'écran **Paramètres** affiche les mêmes valeurs qu'avant (part d'avance, exercice, SMTP). Ce fichier n'est **pas** dans les sauvegardes de la base : s'il a disparu (dossier `storage/` écrasé), le restaurer depuis la copie de `storage/` faite avant la mise à jour.
- [ ] **PDF signés** : sur une mission validée par le circuit, le PDF de l'**état** (« Télécharger l'état ») porte les trois signatures, le numéro et les paraphes ; le PDF d'un **OM** de cette mission reprend les mêmes signatures (même code de vérification). Un OM rejeté n'en porte aucune (cf. `docs/workflows-par-profil.md` §5).
- [ ] **PDF d'un OM avec transport** (sans état ni amendement) : la ligne « jour(s) × taux » sous le total affiche le taux du barème, **hors** transport. Un taux gonflé = le cache des PDF d'OM n'a pas été vidé (section 04).
- [ ] **Liste des sauvegardes** (`/admin/sauvegardes`) : la plus récente est en tête, y compris d'un mois sur l'autre.
- [ ] **Accès au PDF de l'OM** : la fiche d'un OM (`/ordres/:id`) propose le lien **« PDF de l'OM »** à côté de « Historique », y compris pour un OM validé. Il ouvre l'aperçu (`/ordres/:id/pdf`), et **Télécharger PDF** produit le document. « Télécharger le brouillon » n'apparaît plus une fois l'OM validé ou soldé.
- [ ] **Fichiers retirés** : `anatt-api/app/Http/Requests/StoreOrdreMissionRequest.php` et `UpdateOrdreMissionRequest.php` ont été effacés du serveur, car l'envoi FTP ne les supprime pas (`docs/runbook-mise-a-jour-cron.md`, étape 4). S'ils restent, rien ne casse : ils ne sont jamais chargés.

### Correctifs des 23 au 25/10/2026 (n° 17 à 32, code seul)

Sans création de données :

- [ ] **Menu latéral accentué** : « États de paiement », « Générer MTN », « Régularisations », « Barèmes », « Paramètres », « Système », et « Matrice des permissions » sous *Utilisateurs*. Des libellés sans accents = ancien bundle servi (section 04).
- [ ] **Liste des OM, filtre « Soldé »** : un OM dont le trop-perçu a été recouvré **avant** la mise à jour reste `VALIDE` (le correctif s'applique aux recouvrements constatés ensuite) ; c'est attendu, il n'y a pas de reprise.
- [ ] **Fiche d'un OM soldé** (`/ordres/:id`) : « Amender » est proposé si le reliquat n'est ni payé ni recouvré (part d'avance à 100 %), masqué sinon.
- [ ] **Erreurs de l'API en JSON** (n° 29) : `https://api-omsemo.anatt.bj/api/auth/login` ouvert dans le navigateur répond **405 en JSON** (`{"message":"The GET method is not supported…"}`), et une route inconnue comme `/api/inexistante` répond `{"message":"Route introuvable."}`. Une page HTML = ancien `bootstrap/app.php` encore en place.

#### Sur l'instance de recette uniquement

- [ ] **Restauration** : créer une sauvegarde, modifier une donnée, puis **Restaurer** depuis `/admin/sauvegardes` (recopie du nom du fichier) → la donnée revient, une sauvegarde de sécurité supplémentaire (l'état d'avant la restauration) apparaît dans la liste, et l'audit trace `BACKUP_RESTORE`. En cas d'échec : `DB_RESTORE_BINARY`, `exec()` et `DEPLOY-CPANEL.md` §9.1.
- [ ] **Restauration et permissions** : après la sauvegarde, retirer une permission à un profil (**Matrice des permissions**, menu *Utilisateurs*), puis restaurer → la permission est de retour **dès la requête suivante**, sans purge manuelle du cache (la restauration purge la matrice mise en cache). Les réglages de **Paramètres**, eux, ne changent pas (hors sauvegarde).
- [ ] **Lot en erreur** : générer un lot, le passer en **Erreur** → ses versements reviennent « en attente » ; après correction du numéro de l'agent, la régénération reprend le **nouveau** numéro.
- [ ] **Lot complémentaire** : après confirmation d'un lot, un versement devenu payable ensuite (par exemple un agent passé de Moov à MTN avant le paiement Moov, cf. `docs/SCENARIO-DEMO.md` §8) part dans un lot badgé **« complémentaire n° 2 »** (fichier `…_COMPL2`) ; le lot confirmé n'est pas réécrit.
- [ ] **Gros lot** (plus de `PAIEMENT_ASYNC_SEUIL` bénéficiaires, 50 par défaut) : la génération affiche son suivi en cours, puis le fichier se télécharge automatiquement.
- [ ] **Amendement** : refusé tant qu'un lot contenant l'OM est **généré** (en attente de dépôt) ; accepté une fois le lot confirmé ou passé en erreur.
- [ ] **Lot complémentaire depuis l'écran** : après confirmation d'un lot, si l'aperçu liste encore un bénéficiaire, le bouton s'intitule **« Générer le lot complémentaire.txt »** (ou `.xlsx`) ; s'il ne reste personne, l'écran affiche « Lot confirmé — réinclusion bloquée » (n° 21).
- [ ] **Solde** : avec une part d'avance à 100 %, l'OM passe `SOLDE` à la confirmation de son avance (n° 19) ; une rallonge le rouvre (`VALIDE`, reliquat payable après l'état des reliquats, n° 28) ; un trop-perçu marqué **recouvré** solde l'OM si l'avance est payée (n° 23) ; un OM exonéré validé par OM passe directement `SOLDE` (n° 24).
- [ ] **Amendement d'un reliquat payé** (mission sans état) : refusé (n° 22) ; un amendement qui ramène le reliquat à 0, avance payée, solde l'OM (n° 26).
- [ ] **Fonction imprimée** (n° 30) : *Paramètres › Signatures* sans fonction pour le DG, compte du DG portant une fonction (par `DG_FONCTION` et `ComptesCircuitSeeder`) → l'état validé imprime cette fonction, et non « Le Directeur Général ». Une fonction saisie dans les Paramètres reste prioritaire.
- [ ] **Super administrateur protégé** (n° 31) : `DG_EMAIL` égal à l'e-mail d'un super administrateur → après `ComptesCircuitSeeder`, ce compte reste `SUPER_ADMIN` et le seeder signale le poste non attribué.
- [ ] **Compte désactivé** : désactiver un compte d'agent financier, valider un état des avances → aucune notification ni e-mail pour ce compte (n° 27).
- [ ] **PDF après amendement** : sur un OM dont l'avance est validée, télécharger le PDF, amender à la baisse jusqu'au trop-perçu, puis retélécharger → le nouveau PDF affiche « Avance engagée », « Trop-perçu (à recouvrer par retenue sur salaire) » avec un montant négatif, « Montant total dû », et l'encadré de l'amendement (date, jours avant → après, motif). Le premier PDF n'est plus servi.

### Version 1.4 (décisions D1 à D4, 26/10/2026)

- [ ] **Migration** : `2026_10_26_090000_passer_horodatages_au_fuseau_applicatif` figure dans la table `migrations`.
- [ ] **Fuseau** : dans phpMyAdmin, un `date_paiement` relevé avant la mise à jour a pris **une heure** de plus ; à l'écran (Historique des paiements), il affiche la **même** heure qu'avant. Une heure de décalage à l'écran = migration jouée avec la configuration en cache (rollback, `optimize:clear`, puis migrer de nouveau).
- [ ] **Rapport mensuel** : un paiement confirmé le 1er du mois entre 0 h et 1 h (heure du Bénin) compte dans ce mois, plus dans le précédent.
- [ ] **Notifications** : un compte à qui l'on a accordé `paiements.generer` à titre individuel reçoit « OM validé » / « État validé » ; un agent financier à qui on l'a retiré ne le reçoit plus.
- [ ] **Écran Signatures** : le bandeau d'information se lit d'un seul tenant (plus de texte en colonnes).
- [ ] **OM amendé en trop-perçu** : la fiche et l'aperçu du PDF affichent « Avance engagée » et « Trop-perçu (à recouvrer par retenue sur salaire) », comme le PDF officiel.
- [ ] **Configuration e-mail** (`/admin/email`) : la liste présente les **7** notifications du circuit actuel (« État à signer », « État validé »…), chacune avec ses destinataires (permission) ; l'ancien modèle « Mission soumise » n'y figure plus.
- [ ] **Maintenance** : pendant une mise à jour (`artisan down`), toute action dans le SPA ouvre l'écran « Maintenance en cours » ; après `artisan up`, il revient seul à la page demandée (au plus 30 s). Ce comportement est celui du SPA **1.4** : lors de la mise à jour 1.3 → 1.4, c'est encore le SPA 1.3 qui est servi pendant la maintenance (il n'est remplacé qu'après), et ses écrans échouent sans message. Constat possible dès la mise à jour **suivante**, ou sur la recette (`artisan down`, puis une action dans le SPA 1.4) ; en production, seul le contrôle de sortie de maintenance (§01) se vérifie après coup.
- [ ] **Cache des PDF d'OM** : sur une mission validée par le circuit, l'heure de signature du DG est la **même** sur le PDF de l'état et sur celui d'un de ses OM. Une heure d'écart = `storage/app/private/ordres/` non vidé (§04).
- [ ] **Échec de génération** : après l'échec d'une génération sur un lot déjà généré, l'écran affiche le lot en erreur, sans bouton « Confirmer le paiement », sans recharger la page.

### Réglages de Paramètres et part de la mission (27-28/10/2026, code seul)

Sans création de données :

- [ ] **Réglages publics** : connecté avec n'importe quel profil, `GET /api/admin/parametres/application` répond `200` avec `nom` et `operateurs` (`MTN`, `MOOV` à `true` tant qu'ils n'ont pas été désactivés). L'onglet du navigateur porte le nom de l'application.
- [ ] **Écran Paramètres** (`/admin/parametres`) : plus aucune mention « indicatif » ; l'onglet *Notifications* liste les **7** notifications réelles (« État à signer »…). Relire chaque onglet **avant** le premier « Enregistrer tout » : les valeurs affichées seront appliquées (« Forcer HTTPS » seulement si le site répond déjà en `https://`).
- [ ] **Écran Messagerie** (`/admin/email`) : la configuration SMTP n'est plus « indicative ». Si un serveur y figure (saisi avant la mise à jour), il **remplace** désormais le `.env` : le vérifier, ou vider le champ pour revenir au `.env`, puis « Envoyer un e-mail de test » → le message arrive dans la boîte du super administrateur.
- [ ] **Refus expliqués (Messagerie)** : saisir le port `70000` puis « Enregistrer » → le message « Le port SMTP doit être un entier entre 1 et 65535. » s'affiche (et non « Donnees invalides. ») ; rien n'est enregistré. Remettre le port.
- [ ] **Refus expliqués (Paramètres)** : onglet *Général*, part de l'avance `120` puis « Enregistrer tout » → « Le pourcentage d'avance doit être un entier entre 0 et 100. » (et non « Donnees invalides. ») ; rien n'est enregistré, **aucun** onglet. Recharger la page : la part d'avant est affichée.
- [ ] **Refus expliqués (tous les écrans, messages en français)** : *Utilisateurs › Nouvel utilisateur*, saisir l'adresse d'un compte existant (ex. celle du super administrateur) puis « Créer » → « Cette adresse e-mail est déjà utilisée. » sous le champ et dans l'avertissement en haut à droite, et non « Donnees invalides. » ni une clé du type `validation.unique` (fichier `resources/lang/fr/validation.php` absent ou non envoyé). Rien n'est créé.
- [ ] **Textes et pages d'erreur** (29/10) : ouvrir une adresse inexistante (`/page-inexistante`) → « Page non trouvée », trois raccourcis (« Tableau de bord », « Paiements », « Personnel ») avec **trois icônes différentes**, boutons « Page précédente » et « Retour à l'accueil » accentués. *Mot de passe oublié*, saisir une adresse quelconque puis « Envoyer le lien » → « E-mail envoyé ! » et « Un lien de réinitialisation a été envoyé à votre adresse e-mail. Vérifiez votre boîte de réception. ». Un texte sans accents (« Page non trouvee », « Acces interdit ») signale un SPA non redéployé.
- [ ] **Session conservée au rechargement** : recharger (F5) une page quelconque → on reste connecté, sur la même page. Seule une session expirée (durée de session dépassée, compte désactivé) renvoie à la connexion.
- [ ] **Part de la mission** : l'écran d'un état (`/missions/:id/etat`) titre ses onglets « Avances (… %) » avec la part de **ses** OM ; l'écran de génération libelle la tranche de même, une fois la mission choisie.

#### Sur l'instance de recette uniquement

- [ ] **Opérateur fermé** : désactiver MTN dans *Paramètres › Paiements* → l'écran *Générer MTN* affiche le bandeau « désactivés dans les Paramètres » et grise le bouton ; Moov reste ouvert. Réactiver.
- [ ] **Mode maintenance** : l'activer → un compte gestionnaire voit l'écran *Maintenance* ; le super administrateur continue de travailler et le désactive ; le gestionnaire revient seul à sa page.
- [ ] **Notification coupée** : désactiver « Lot confirmé », confirmer un lot → aucune cloche ni e-mail de ce type ; les autres notifications partent. Réactiver.
- [ ] **Journal des connexions** : l'activer, échouer une connexion → l'audit (`/audit`) trace `LOGIN_ECHEC` avec l'e-mail saisi.
- [ ] **Tentatives et session** : régler 3 tentatives → la 4e connexion manquée de la minute répond « trop de tentatives » ; une durée de session de 5 min déconnecte au-delà. Remettre les valeurs voulues (défaut : 5 tentatives, 480 min).
- [ ] **Échec d'envoi expliqué** : dans *Messagerie*, serveur `127.0.0.1`, port `2`, chiffrement *Aucun* → « Envoyer un e-mail de test » affiche « Échec de l'envoi : Connection could not be established… ». **Vider le serveur** ensuite (retour au `.env`) et renvoyer un test, reçu.
- [ ] **E-mail en échec sans effet sur l'action** : même serveur injoignable, valider un OM d'une mission sans état (ou signer un état) → l'action aboutit, sans erreur ; la cloche de l'étape suivante (profil financier, ou signataire) porte la notification ; l'échec figure dans le journal du jour (`storage/logs/laravel-AAAA-MM-JJ.log` en production, `LOG_STACK=daily` ; `laravel.log` sinon) (« SendNotification: echec envoi email »). **Vider le serveur** ensuite.
- [ ] **Erreur passagère** : outils de développement du navigateur › *Réseau* › bloquer l'URL `*/api/auth/me`, recharger une page (`/ordres`) → écran « Erreur serveur », pas l'écran de connexion. Débloquer, cliquer « Réessayer » → retour sur `/ordres`, toujours connecté.
- [ ] **Saisie d'une mission** : ajouter deux fois le même agent dans l'assistant → « Agent déjà présent dans cette mission », étape bloquée avant l'enregistrement.

### Dette technique soldée (29/10/2026, n° 50 à 58, code seul)

Cinq fichiers de l'API changent (`app/Console/Commands/DatabaseBackup.php`,
`app/Http/Requests/StoreAgentRequest.php`, `resources/lang/fr/validation.php`, `app/Services/AgentService.php`,
`app/Http/Controllers/Api/BackupController.php`), plus le SPA, reconstruit
avec **Vue 3.5.44 stable** (au lieu de la 3.6 bêta) : aucune migration, `vendor/` inchangé, aucun
changement de comportement attendu du passage de version de Vue. `start-dev.ps1` (n° 51) ne sert qu'au
poste de développement ; le retrait des crochets de navigation d'`AppNavProgress` (n° 52) est invisible :
ni l'un ni l'autre ne se contrôle sur le serveur.

Sans création de données :

- [ ] **SPA reconstruit** : les `assets/*.js` portent de nouveaux hachages (§04) et le parcours de fumée (§05) passe sans page blanche ni erreur rouge en console. C'est le seul contrôle du passage à Vue 3.5.44.
- [ ] **Création d'un agent sans indice** (n° 54) : *Personnel › Nouvel agent*, remplir l'identité et le téléphone sans indice ni salaire brut, puis enregistrer → « L'indice ou le salaire brut est requis pour déterminer la catégorie. » sous le champ *Catégorie* et dans l'avertissement en haut à droite (avant : « Le champ categorie est obligatoire. ») ; rien n'est créé. Le résultat est le même si une catégorie est choisie à la main : elle se déduit de l'indice ou du salaire, l'un des deux reste exigé.
- [ ] **Export sur une période inversée** : *Rapports › Export* (écran « Export personnalisé », `/rapports/export`), « Du » postérieur à « Au » → « La date « Au » doit être postérieure ou égale à « Du ». » sous les dates et bouton « Générer & télécharger » grisé ; même comportement sur *Rapports › Par agent* (`/rapports/agents`, boutons Excel et PDF). L'écran bloque la demande avant l'envoi : le motif accordé du serveur (« La date de fin doit être postérieure ou égale à la date de début. », n° 55) n'y apparaît pas, il est couvert par les tests (`backend/tests/Feature/ValidationFrancaisTest.php`).

#### Sur l'instance de recette uniquement

- [ ] **Barème refusé** (n° 50) : *Barèmes › Configurer* (écran « Modifier le barème », `/taux/configurer`), saisir `-5` sur **une seule** ligne puis « Enregistrer les modifications » → « Le champ taux journalier doit être supérieur ou égal à 0. », et non « Échec de l'enregistrement. » (ce message ne sert plus que si le serveur ne répond pas). Recharger : l'ancien taux est affiché. Une seule ligne, car chaque taux modifié part dans sa propre requête : une autre ligne modifiée en même temps, elle, serait enregistrée.
- [ ] **Export refusé** (n° 50) : *Rapports › Export*, « Générer & télécharger » onze fois dans la minute (limite de 10 exports par minute et par compte) → « Trop de tentatives en peu de temps : patientez une minute avant de réessayer. », et non « Échec de la génération de l'export. ». Les dix premiers fichiers sont écrits dans `storage/app/private/rapports/`.
- [ ] **Mission aux dates inversées** (n° 55, 56) : *Ordres de Mission › Retranscrire* (`/ordres/nouveau`), date de retour antérieure à la date de départ → « La date de retour doit être postérieure ou égale à la date de départ. » sous le champ, durée « 0 jour(s) », et « Suivant » refuse d'avancer avec le même message (avant : l'étape passait avec « 1 j » et seul l'enregistrement était refusé). Rien n'est créé. Ce contrôle ne crée pas de données : il peut aussi se faire en production, sans aller jusqu'à l'enregistrement.
- [ ] **Barème : enregistrement partiel** (n° 57) : modifier deux lignes, l'une valide, l'autre à `-5`, puis « Enregistrer les modifications » → « 1 taux mis à jour. » et le motif du refus ; la ligne valide est enregistrée (plus de marque orange), la ligne refusée garde sa saisie et sa marque. Remettre ensuite le taux d'origine.
- [ ] **Import d'agents sans indice** (n° 58) : importer un CSV dont une ligne n'a ni indice ni salaire brut ni catégorie → rapport « Import annulé » avec, pour cette ligne, « L'indice ou le salaire brut est requis pour déterminer la catégorie. » seul (avant, « Le champ categorie est obligatoire. » s'y ajoutait) ; aucun agent créé.
- [ ] **Deux sauvegardes rapprochées** (n° 53) : *Sauvegardes*, « Nouvelle sauvegarde » deux fois de suite → **deux** lignes, aucune ne remplace l'autre. Si les deux tombent dans la même seconde, la seconde s'appelle `backup_AAAA-MM-JJ_HHMMSS-2.sql.gz` ; sinon les noms diffèrent par l'heure, ce qui est tout aussi conforme. Supprimer ensuite ces deux sauvegardes (icône de suppression, confirmation) : elles disparaissent de la liste.
- [ ] **Restauration chez l'hébergeur** (n° 53) : créer une sauvegarde puis la **restaurer aussitôt** → la restauration réussit, le fichier restauré est toujours dans la liste (re-téléchargeable) et la sauvegarde de sécurité y figure sous un autre nom (suffixe `-2` si elle a été prise dans la même seconde). Avant ce correctif, une sauvegarde de sécurité prise dans la même seconde écrasait le fichier choisi puis le supprimait : la restauration échouait. Le mécanisme (aller-retour `mysqldump` / `mysql`, sauvegarde de sécurité restaurable, même seconde, purge de la matrice) est vérifié en CI sur MySQL 8.0 (job « Backend · Pest MySQL », `backend/tests/Mysql`) ; reste à l'éprouver ici avec les binaires de l'hébergeur (`DB_DUMP_BINARY`, `DB_RESTORE_BINARY`), `exec()` et `gzip`. Une sauvegarde en `.sql` (et non `.sql.gz`) signale l'absence de `gzip` : elle reste valide. Échec ou délai dépassé : `DEPLOY-CPANEL.md` §9.1 et §10.
- [ ] *(Facultatif)* **Recette automatisée** : `API_URL=<racine de l'API, sans /api> node scripts/recette/recette-api.cjs` (Node ≥ 22) → « Recette de l'API : 154 contrôles conformes. », en 4 minutes environ (attentes sur les limites de débit comprises). **Jamais contre la production** : le script crée des agents, des missions, des lots et leurs fichiers, et change le numéro d'agents qu'il a lui-même créés. Il est rejouable sur une même base ; `rejeu-scenario.cjs`, lui, exige une base neuve. Prérequis (`scripts/recette/README.md`) : les **8 comptes de démonstration** (`superadmin@` … `lecteur@anatt.bj`) avec un même mot de passe (`password`, ou `RECETTE_PASSWORD`), qui n'existent que si la base a été seedée en `APP_ENV=local` ; `QUEUE_CONNECTION=sync` ; réglages et matrice des permissions par défaut (part d'avance 70, compte MTN `SARALY`, MTN et Moov ouverts, « Forcer HTTPS » inactif). Le script contrôle aussi l'absence d'en-tête HSTS : l'API en envoie un dès qu'elle est servie en HTTPS, et il s'arrête alors à ce contrôle, avant les contrôles métier. Il se joue donc contre une API servie en **HTTP**, comme en CI : en pratique une copie de la base de recette sur un poste (`php artisan serve`, commandes du README).

### Maintenance du 04/11/2026 (revue fonctionnelle et sécurité des dépendances)

Quatre fichiers de l'API changent (`app/Http/Controllers/Api/AuthController.php`, `app/Jobs/GenererLotPaiementJob.php`,
`app/Services/EtatPaiementService.php`, `app/Services/LotPaiementService.php`) et **`vendor/` est renvoyé**
(`composer.lock` : Laravel 12.71, Guzzle, PhpSpreadsheet 1.30.7, Symfony, DomPDF, Laravel Excel…). Aucune
migration, `.env` inchangé, **SPA inchangé** (build identique). Déroulé : [`mise-a-jour-2026-11-04.md`](mise-a-jour-2026-11-04.md).

Sans création de données :

- [ ] **`vendor/` à jour** : `anatt-api/vendor/laravel/framework/src/Illuminate/Foundation/Application.php` contient `const VERSION = '12.71.0';` ; `anatt-api/vendor_old/` supprimé après la recette.
- [ ] **PDF** (DomPDF) : le PDF d'un OM existant et celui d'un état de paiement se téléchargent et s'ouvrent, avec la même mise en page.
- [ ] **Excel** (PhpSpreadsheet, Laravel Excel) : un export `.xlsx` de *Rapports › Export* et un lot Moov existant re-téléchargé depuis `/paiements` s'ouvrent.
- [ ] **E-mail** (Symfony Mailer) : *Messagerie › Envoyer un e-mail de test* → reçu.

#### Sur l'instance de recette uniquement

- [ ] **Changement forcé de mot de passe** : créer un compte de test, s'y connecter, changer le mot de passe à l'écran imposé, puis se reconnecter : ancien mot de passe refusé, nouveau accepté. Même contrôle avec « Mot de passe oublié » (lien reçu par e-mail).
- [ ] **Récapitulatif sans effet** : sur un état en brouillon, « Rafraîchir » sans rien changer n'ajoute aucune notification au contrôleur ; après un nouvel OM retranscrit dans la mission, « Rafraîchir » le notifie de nouveau.
- [ ] **Lot confirmé entre-temps** : ouvrir la génération d'un lot `GENERE` dans deux onglets, confirmer dans le premier, puis « Marquer en erreur » dans le second → « Un lot confirmé ne peut pas être marqué en erreur. » ; le lot reste `CONFIRME`.

### Preuves de mission et non-bénéficiaire (02/12/2026)

Code de l'API (`app/`, `config/`, `database/`, `resources/`, `routes/`), **2 migrations** additives
(`om_preuves` + `etats_paiement.exclus`, `users.agent_id`), `vendor/` renvoyé si l'instance est en Symfony 7.4.22,
**SPA redéployé avec son `.htaccess`**, cache des PDF d'OM vidé. Déroulé : [`mise-a-jour-2026-12-02.md`](mise-a-jour-2026-12-02.md).

Sans création de données :

- [ ] **Migrations** : `migrate:status` ne montre plus aucune ligne `Pending` ; `om_preuves` existe (phpMyAdmin).
- [ ] **Routes** : `https://api-omsemo.anatt.bj/api/portail/ordre` sans jeton → **401 en JSON** (et non 404).
- [ ] **Limites PHP** du domaine de l'API : `upload_max_filesize` ≥ 5M, `post_max_size` ≥ 30M, `max_file_uploads` ≥ 5.
- [ ] **SPA** : `http://omsemo.anatt.bj` et `https://www.omsemo.anatt.bj` redirigent vers `https://omsemo.anatt.bj` ; `/home/anatt/omsemo.anatt.bj/.htaccess` contient `img-src 'self' data: blob:; frame-src 'self' blob:`. **Point ouvert (10/12/2026)** : le serveur retire l'en-tête `Content-Security-Policy` (les autres en-têtes de sécurité passent) ; tant qu'il n'est pas résolu avec l'hébergeur (ou par une balise `<meta>` dans `frontend/index.html`, sans `frame-ancestors`), la CSP n'est pas appliquée : notez-le au registre plutôt que de cocher.
- [ ] **Portail** `https://omsemo.anatt.bj/preuve` en navigation privée : formulaire référence + matricule ; un mauvais matricule donne un message unique.
- [ ] **PDF de l'OM** (reliquat à payer) : encadré « Preuve de mission — paiement du reliquat » avec l'adresse `https://omsemo.anatt.bj/preuve?om=…` (une adresse en `api-omsemo` = `FRONTEND_URL` manquant).
- [ ] **Permission** : *Matrice des permissions*, `AGENT_FINANCIER` porte *Vérifier les preuves de mission (reliquat)* ; après reconnexion, le menu *Finances* affiche *Preuves de mission*.
- [ ] **Fiches agents** : chaque compte `CONTROLEUR`, `DAF`, `DG`, `AGENT_FINANCIER` susceptible d'être bénéficiaire est rattaché à sa fiche (*Utilisateurs*, champ *Fiche agent (facultatif)*).
- [ ] **Aperçu d'une preuve** (dès la première preuve réelle) : l'image ou le PDF s'affiche ; aucun message CSP dans la console (contrôle sans portée tant que le serveur retire l'en-tête CSP : à refaire une fois le point ouvert résolu).

#### Sur l'instance de recette uniquement

- [ ] **Parcours d'une preuve** : dépôt sur le portail (image + PDF), acceptation par la comptabilité, étape du reliquat mise à jour sur le portail ; refus motivé affiché en tête du portail.
- [ ] **Dépôt lourd** : 5 fichiers de 4 à 5 Mo acceptés en un seul envoi.
- [ ] **Verrou du reliquat** : sans preuve acceptée, l'aperçu du lot affiche « … reliquat(s) retenu(s) faute de preuve de mission acceptée » ; après acceptation (avance confirmée), le reliquat entre dans le lot.
- [ ] **Non-bénéficiaire** : un `CONTROLEUR` rattaché à un bénéficiaire ne peut pas contrôler l'état ; un `AGENT_FINANCIER` payé dans un lot voit « Vous êtes bénéficiaire de ce lot » et ne peut ni générer ni confirmer ; rattaché à sa fiche, il ne peut ni accepter, ni refuser, ni supprimer la preuve de son propre OM (« Vous êtes bénéficiaire de cet ordre de mission… »).
- [ ] **Imprimer l'état + preuves** (état des reliquats) : un seul PDF, l'état puis les pièces A-1, A-2…

---

## 07 · Filet de sécurité

- [ ] Sauvegarde de l'ancien `/home/anatt/omsemo.anatt.bj/` conservée avant l'upload (rollback possible ; zip laissé dans `/home/anatt/`, l'antivirus en refuserait le renvoi).
- [ ] **Aucun compte de démonstration** en production (`admin@`, `gestion@`, `finance@`… `@anatt.bj`) : le seeder ne les crée qu'en `local`/`testing` ; s'il en existe (base importée depuis un poste de dev), les supprimer.
- [ ] **Super administrateur initial** : son mot de passe (`SUPERADMIN_PASSWORD`) a été changé après la première connexion.
- [ ] **Sauvegarde de sécurité** prise juste avant la mise à jour (dump phpMyAdmin avec `DROP TABLE`, `DEPLOY-CPANEL.md` § *Mise à jour*, A.1) et conservée hors du serveur.

> Si la page blanche persiste après upload **et** purge de cache : relever la **console navigateur**
> (erreurs rouges) sur `/missions/1/etat` et la réponse de `GET /api/missions/1/etat` — ce serait alors
> un cas propre à l'environnement.
