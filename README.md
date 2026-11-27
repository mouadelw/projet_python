# MailFlow — Email Automation & Analytics Dashboard

MailFlow est une application web locale de gestion et d'automatisation des emails. Elle associe **Flask**, **Plotly Dash**, **SQLAlchemy**, **SQLite**, **Pandas** et **Plotly**. L'application fonctionne sans compte email grâce à son mode démonstration ; SMTP et IMAP peuvent être activés depuis les réglages.

> **Mode prudent par défaut :** sans identifiants SMTP complets, MailFlow reste en mode démonstration. Dans ce mode, aucun email réel n'est envoyé et aucune connexion IMAP n'est ouverte.

## 1. Objectifs

- Composer, prévisualiser et envoyer des messages avec SMTP ; joindre des fichiers et utiliser CC/Cci.
- Personnaliser des messages individuels à partir d'une liste CSV ou saisie manuelle.
- Synchroniser une boîte IMAP, lire/rechercher les messages et gérer leur état lu/non lu.
- Définir des règles combinables de classement, marquage, archivage et alerte.
- Automatiser synchronisation, filtrage et alertes à l'aide d'APScheduler.
- Explorer les volumes et l'activité email avec des filtres interactifs, des tableaux et sept graphiques sur le tableau de bord.

## 2. Fonctionnalités

### Tableau de bord

Les six indicateurs (envoyés, reçus, non lus, archivés, échecs et envois du jour) sont calculés à partir de SQLite. Sept graphiques montrent les tendances d'envoi et de réception, les statuts, catégories, heures d'activité, destinataires fréquents et résultats de l'automatisation. Les filtres de dates, direction, statut, catégorie et participant sont appliqués aux données. Le tableau de bord montre également les cinq emails non lus les plus récents.

### Composition et envoi

- Texte brut ou HTML avec aperçu nettoyé, CC, Cci, signature, brouillons et confirmation avant envoi.
- Import CSV (colonnes `email`, `first_name`, `last_name`) ou saisie manuelle ; variables `{{first_name}}`, `{{last_name}}` et `{{email}}`.
- Chaque message personnalisé est adressé individuellement : les destinataires ne voient pas les autres adresses.
- Pièces jointes limitées en taille et extensions autorisées ; la limite de liste personnalisée et le débit d'envoi sont configurables dans `config.py`/`.env`.
- Les messages ne passent au statut « envoyé » qu'après acceptation par SMTP. Les erreurs d'authentification, de connexion et de remise sont enregistrées comme échecs.

### Réception, filtres, archives et alertes

- Synchronisation IMAP avec pagination, recherche, aperçu et détail isolé dans une iframe sandboxée.
- Les règles supportent expéditeur, destinataire, sujet, corps, date, non-lu, pièces jointes et regex avec délai d'exécution borné.
- Les règles peuvent affecter une catégorie, renseigner un dossier, marquer lu/important, archiver et déclencher une alerte.
- Les emails archivés peuvent être recherchés et restaurés. La copie distante utilise IMAP `COPY` et ne supprime pas l'original.
- Les alertes sont dédupliquées par couple règle/email et consignées dans l'historique.

### Statistiques

Les vues statistiques préparent les données dans `services/statistics_service.py` avec Pandas : filtres, séries temporelles, regroupements par catégorie/direction/heure/jour de semaine, destinataires fréquents et export CSV.

## 3. Technologies et architecture

- **Serveur :** Flask via le serveur WSGI exposé par Dash.
- **UI :** Dash, Dash Bootstrap Components, Bootstrap et Bootstrap Icons vendus localement (l'application n'a pas besoin de CDN pour le style).
- **Persistance :** modèles SQLAlchemy dans `database/models.py`, SQLite initialisé automatiquement dans `instance/mailflow.db`.
- **Services métier :** `services/` contient SMTP, IMAP, parsing MIME, filtres, archivage, alertes, planificateur, mode démo et préparation statistique.
- **Interface :** layouts réutilisables dans `layouts/`, callbacks dans `callbacks/`, thème et responsive dans `assets/styles.css`.
- **Tests :** pytest ; base SQLite isolée temporaire pour chaque test, SMTP/IMAP simulés afin de ne jamais envoyer de message réel.

```text
app.py                  Point d'entrée Flask + Dash
config.py               Configuration, limites et chemins locaux
database/               Modèles SQLAlchemy et gestion SQLite
services/               SMTP, IMAP, règles, alertes, stats, scheduler, démo
layouts/                Les huit pages et composants partagés
callbacks/              Navigation et interactivité Dash
utils/                  Sécurité, dates, validation, graphiques et UI
assets/                 CSS, JavaScript Dash et bibliothèques locales
tests/                  Tests unitaires et intégration avec services simulés
instance/               Base SQLite et clé locale de chiffrement
uploads/                Pièces jointes téléchargées localement
```

## 4. Installation

Python **3.12 ou plus récent** est requis. Les versions verrouillées dans `requirements.txt` ont été installées et vérifiées dans l'environnement de développement Python 3.14.

```bash
cd "/home/zoro/Desktop/ENSET/python s1/tp/td10"
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

Le répertoire `instance/` et les tables SQLite sont créés à l'initialisation. Si la base est vide, MailFlow charge un jeu de démonstration déterministe.

## 5. Configuration SMTP et IMAP

### Mode démonstration

Le dépôt contient `.env.example`. Pour le mode démo, il suffit de le copier et de conserver `DEMO_MODE=true` :

```bash
cp .env.example .env
```

La configuration démo est aussi disponible dans **Réglages**. Les boutons « Charger les données démo » et « Réinitialiser la démo » permettent respectivement de compléter les données et de repartir d'un jeu connu. La réinitialisation remplace les emails, règles, alertes et historique associés ; une confirmation est demandée.

### Compte réel

Complétez dans `.env` ou dans **Réglages** :

```env
DEMO_MODE=false
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=vous@example.com
SMTP_PASSWORD=mot_de_application
SMTP_USE_TLS=true
SMTP_USE_SSL=false

IMAP_HOST=imap.example.com
IMAP_PORT=993
IMAP_USERNAME=vous@example.com
IMAP_PASSWORD=mot_de_application
IMAP_USE_SSL=true
```

Utilisez un **mot de passe d'application** lorsque le fournisseur l'exige. SMTP en STARTTLS est prévu sur le port 587 ; SSL direct est disponible via `SMTP_USE_SSL=true` (typiquement port 465). IMAP SSL est prévu sur le port 993. Testez chaque connexion depuis **Réglages** avant d'activer l'automatisation.

Les identifiants saisis dans les réglages sont chiffrés avec Fernet dans SQLite. Une clé est créée localement dans `instance/.fernet.key` avec permissions restrictives si `MAILFLOW_FERNET_KEY` n'est pas renseignée. **Conservez cette clé** : sans elle, les secrets déjà stockés ne pourront plus être déchiffrés. Le fichier `.env`, la base, la clé et les données de `uploads/` ne doivent pas être publiés.

## 6. Lancement et accès

```bash
cd "/home/zoro/Desktop/ENSET/python s1/tp/td10"
.venv/bin/python app.py
```

Ouvrir <http://127.0.0.1:8050>. L'adresse et le port sont configurables avec `HOST` et `PORT`. Les routes directes fonctionnent : `/`, `/compose`, `/inbox`, `/filters`, `/automation`, `/archive`, `/statistics` et `/settings`. La route `/health` expose un contrôle de disponibilité minimal.

Arrêtez le serveur avec `Ctrl+C`. APScheduler tourne dans le processus de l'application ; lancez **un seul processus MailFlow** pour éviter que plusieurs processus ne synchronisent la même boîte. Le serveur Flask/Dash intégré convient au développement et à la présentation, pas à une exposition de production sur Internet.

## 7. Utilisation du mode démonstration

1. Démarrez l'application avec `DEMO_MODE=true` (ou sans identifiants SMTP complets).
2. Vérifiez le bandeau « Mode démonstration ».
3. Composez un email : l'envoi crée des entrées locales ; l'adresse locale `fail@example.com` permet d'illustrer un échec simulé.
4. Utilisez « Actualiser » dans la boîte pour simuler l'arrivée de messages.
5. Testez les règles, archives, alertes, statistiques et le bouton « Exécuter maintenant ».
6. Dans **Réglages**, utilisez « Réinitialiser la démo » pour restaurer le jeu de départ.

Le mode démo n'appelle pas SMTP/IMAP et affiche clairement le caractère simulé des opérations.

## 8. Concepts du cours mis en pratique

- **`smtplib`** : connexion SMTP, authentification, STARTTLS/SSL, envoi et gestion des erreurs.
- **`email` et MIME** : décodage des en-têtes et parties multiparties, texte/HTML, pièces jointes, génération de messages MIME.
- **`imaplib`** : recherche et récupération UID, parsing des messages, statut lu/non lu, copie d'archive sans suppression.
- **Analyse HTML** : BeautifulSoup extrait le texte lisible ; l'HTML reçu est nettoyé et affiché dans une iframe sandboxée.
- **Pandas** : conversion des dates, masques de filtres, séries temporelles, `groupby`, `resample`, `value_counts` et export CSV.
- **Plotly** : graphiques interactifs avec Plotly Graph Objects, données réelles issues des services.
- **Dash** : composants, routing par `dcc.Location`, callbacks déclaratifs et composants à identifiants structurés pour les listes d'actions.
- **Performance** : pagination SQL, index SQLite, cache statistique court avec invalidation après modification, limites sur les imports, pièces jointes et lots d'envoi.

## 9. Tests

```bash
cd "/home/zoro/Desktop/ENSET/python s1/tp/td10"
.venv/bin/python -m pytest -q
```

Les tests couvrent parsing MIME, validation, regex, archivage/restauration, statistiques, données de démonstration, déduplication d'alertes, envoi MIME et statuts SMTP, ainsi que synchronisation/copie IMAP avec clients simulés. Aucun email réel n'est émis par les tests.

## 10. Captures d'écran à ajouter

Pour le rapport ou la soutenance, des captures peuvent être ajoutées ici :

- `[Capture du tableau de bord]`
- `[Capture de la composition personnalisée]`
- `[Capture des règles de filtrage et de l'automatisation]`
- `[Capture des statistiques]`

## 11. Limites et pistes d'amélioration

- L'application est mono-utilisateur et n'implémente pas de système de comptes/authentification.
- APScheduler est en mémoire et propre à un seul processus ; un déploiement multi-worker nécessiterait un ordonnanceur partagé ou une file de tâches.
- Le stockage local des pièces jointes et la clé Fernet doivent être protégés par les permissions et sauvegardes du système.
- Les opérations réseau SMTP/IMAP sont synchrones : pour de gros volumes, il faudrait les déporter vers une file de tâches et afficher leur progression.
- La copie IMAP dépend des capacités et conventions du fournisseur ; l'original n'est jamais supprimé automatiquement.
- Avant toute utilisation publique, ajouter authentification, protection CSRF adaptée, HTTPS, politique de sauvegarde/rétention, supervision et configuration de déploiement WSGI durcie.

Ces limites sont explicites : le projet est conçu pour une démonstration académique locale et une boîte email de test.
