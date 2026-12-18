# numerique.gouv.fr – CMS

Ce dépôt contient le site **[numerique.gouv.fr](https://www.numerique.gouv.fr/)**.

Il est basé sur **[Wagtail](https://wagtail.org/)** et sur le paquet **[Sites Conformes](https://pypi.org/project/sites-conformes/)** (anciennement Sites Faciles). Les pages sont construites avec des composants issus du **[Système de design de l’État (DSFR)](https://www.systeme-de-design.gouv.fr/)**.

## Prérequis

- Python 3.12 ou plus récent (la CI tourne en Python 3.14)
- PostgreSQL 15 à 18 (versions testées par la CI)
- [uv](https://docs.astral.sh/uv/) 0.9.17 ou plus récent
- [just](https://just.systems/)

## Installation et contribution

- Pour installer le projet en local pour le développement, voir la [documentation d’embarquement](./ONBOARDING.md)
- Avant de soumettre une contribution, consulter la [documentation de contribution](./CONTRIBUTING.md)

Les commandes courantes (installation, tests, gestion de la base…) sont regroupées dans le `justfile`. La commande `just` affiche la liste.

## Architecture

[![Made with Django](https://img.shields.io/badge/Made%20with-Django-0C4B33.svg)](https://www.djangoproject.com/)
[![Made with Wagtail](https://img.shields.io/badge/Made%20with-Wagtail-0F7676.svg)](https://wagtail.io/)

### Apps fournies par Sites Conformes

Les apps de base viennent du paquet `sites-conformes`, installé comme dépendance. Elles ne sont plus copiées dans le dépôt. Elles sont déclarées dans `INSTALLED_APPS` (`config/settings.py`) :

- **sites_conformes.core** : contenus communs, pages de contenu, pages d’index de catalogue et configuration du site
- **sites_conformes.blog** : articles, index de blog et flux RSS
- **sites_conformes.events** : événements, pages de calendrier et exports iCal
- **sites_conformes.forms** : formulaires Wagtail (par exemple pour la page de contact)
- **sites_conformes.menus** : menus du site
- **sites_conformes.dashboard** : personnalisation de l’administration de Wagtail
- **sites_conformes.customimages** : modèle d’image personnalisé
- **sites_conformes.proconnect** : connexion via [ProConnect](https://www.proconnect.gouv.fr/), chargée seulement si `PROCONNECT_ACTIVATED` est activé
- **[django-dsfr](https://github.com/numerique-gouv/django-dsfr)** : intégration du DSFR dans les templates Django

### App propre au site : `numerique_gouv`

L’app **numerique_gouv** contient ce qui est propre à numerique.gouv.fr :

- les types de page du site : `NumeriquePage`, `HubPages`, offres (`OffersIndexPage`, `OffersEntryPage`), produits (`ProductsIndexPage`, `ProductsEntryPage`), et les variantes des pages de blog, d’événements et de catalogue de Sites Conformes ;
- les blocs, templates et templatetags associés ;
- les fichiers statiques propres au site (CSS, JS, images), dans `numerique_gouv/static/numerique_gouv/`. Les fichiers statiques de base, dont la librairie TarteaucitronJS (gestion des cookies tiers), sont fournis par Sites Conformes ;
- des commandes de gestion : `create_e2e_pages`, `set_s3_cache_control`, `create_ariane_home`.

`python manage.py create_ariane_home [--hostname ariane.localhost] [--port $HOST_PORT]` crée la page d’accueil de l’Ariane d’après la maquette « Wireframe accueil Ariane V5 ». Cette page devient la racine d’un nouveau site Wagtail, qui a ses propres réglages, menus et pied de page.

- Les pages liées depuis les menus et les onglets « Actualités » sont des copies de pages du site par défaut, sous-pages comprises : `actualites`, `agenda`, `espace-presse`, `blog`, `dinum`, `services-numeriques`, `accessibilite`, `mentions-legales`. Quand la page source n’existe pas, une page vide est créée à la place.
- Les images viennent de `numerique_gouv/management/commands/ariane_images/`. Après avoir modifié un de ces fichiers, `python manage.py create_ariane_home --update-images` remplace les images dont le fichier a changé, et ajoute celles qui manquent. Les pages, le site et les menus ne sont pas modifiés.
- Les onglets de la section « Actualités » listent les derniers contenus des copies de `actualites`, `agenda` (événements à venir) et `espace-presse`, sans leur résumé.
- La lettre d’information s’affiche au-dessus du pied de page. Son URL d’inscription vient des paramètres du site de Sites Conformes. Son titre, son texte (avec la liste) et l’illustration du téléphone viennent du réglage « Lettre d’information » (`NewsletterSettings`) ; l’illustration n’est affichée que si aucun réseau social n’est renseigné.
- Sur une page d’accueil déjà créée, `python manage.py create_ariane_home --update-section <section>` remplace une seule section, sans modifier le reste de la page. Les images existantes ne sont pas remplacées, seules celles qui manquent sont ajoutées : pour les mettre à jour, utilisez `--update-images`. Sections disponibles :
  - `hero` : l’en-tête, avec la ligne de texte et de logos. L’ancienne bande de réassurance du corps de la page est à supprimer à la main ;
  - `role` : la section « Le rôle de l’Ariane » (cartes avec listes à puces) ;
  - `news` : la section « Actualités ». Les pages `actualites`, `agenda` et `espace-presse` manquantes sont copiées. `--update-news` reste un alias de `--update-section news` ;
  - `newsletter` : les réglages de la lettre d’information du site. L’ancienne section « Abonnez-vous » du corps de la page est retirée.
- Si la page `accueil-ariane` existe déjà, la commande ajoute seulement les entrées manquantes du menu du haut (« Blog du numérique de l’État » et « Nous rejoindre »), sans modifier le reste.
- Le port vaut par défaut `HOST_PORT`, ou 80 si cette variable n’est pas définie. S’il ne correspond pas au port du serveur, les liens internes deviennent des URL absolues, affichées comme des liens externes.
- Pour consulter le site en local, ajoutez son nom d’hôte à `ALLOWED_HOSTS`, puis ouvrez `http://ariane.localhost:$HOST_PORT/`.

### Surcharges

Le répertoire `templates/` passe avant les templates du paquet (voir `TEMPLATES["DIRS"]` dans `config/settings.py`). Pour surcharger un template de Sites Conformes, on le recrée au même chemin dans `templates/`, par exemple `templates/sites_conformes_core/standalone.html`.

L’ordre des apps dans `INSTALLED_APPS` compte aussi : `numerique_gouv` est placée avant `sites_conformes.dashboard`, donc ses templates sont prioritaires. Modifiez cet ordre avec précaution.

### Structure du dépôt

- **config** : le projet Django (settings, URLs, WSGI)
- **numerique_gouv** : l’app propre au site (voir plus haut)
- **templates** : les pages d’erreur (`404.html`, `500.html`) et les surcharges de templates de Sites Conformes
- **scripts** : scripts shell utilisés par certaines commandes `just`, et fichiers de configuration associés
- **e2e** : tests end-to-end Playwright (voir [CONTRIBUTING.md](./CONTRIBUTING.md))

## Mise à jour de Sites Conformes

Le paquet `sites-conformes` est exempté du délai de publication `exclude-newer` (section `[tool.uv]` de `pyproject.toml`). Une nouvelle version est donc disponible dès sa publication.

Pour mettre à jour :

```sh
uv lock --upgrade-package sites-conformes
just update
```

Sur Scalingo, `just scalingo-postdeploy` (lancé par le `Procfile`) exécute `migrate_to_packaged_version` avant `migrate`. Cette commande adapte une base qui utilisait encore les copies locales des apps.

## Indexation des contenus

Les contenus des pages sont indexés pour la recherche par la commande `python manage.py update_index` (ou `just index`) (cf. [documentation de Wagtail](https://docs.wagtail.org/en/stable/topics/search/indexing.html)).

L’indexation est lancée automatiquement après chaque déploiement, par `just scalingo-postdeploy`. Elle est refaite automatiquement une fois par semaine (cf. `cron.json` et [documentation de Scalingo](https://doc.scalingo.com/platform/app/task-scheduling/scalingo-scheduler)).


## Droit d’utilisation du DSFR

Ce projet utilise le DSFR et est donc tenu par les conditions d’utilisations suivantes :

### ⚠️ Utilisation interdite en dehors des sites Internet de l’État

>Il est formellement interdit à tout autre acteur d’utiliser le Système de Design de l’État (les administrations territoriales ou tout autre acteur privé) pour des sites web ou des applications. Le Système de Design de l’État représente l’identité numérique de l’État. En cas d’usage à des fins trompeuses ou frauduleuses, l’État se réserve le droit d’entreprendre les actions nécessaires pour y mettre un terme.

Voir les [conditions générales d'utilisation](https://github.com/GouvernementFR/dsfr/blob/main/doc/legal/cgu.md).

### ⚠️ Prohibited Use Outside Government Websites

>This Design System is only meant to be used by official French public services' websites and apps. Its main purpose is to make it easy to identify governmental websites for citizens. See terms.
