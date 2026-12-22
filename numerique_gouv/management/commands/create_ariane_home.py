import os
import re
from pathlib import Path

import willow
from django.core.files.images import ImageFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from sites_conformes.core.models import CmsDsfrConfig
from sites_conformes.core.utils import get_default_site
from sites_conformes.menus.models import FooterBottomMenu, MainMenu, TopMenu
from wagtail.images import get_image_model
from wagtail.models import Page, Site
from wagtail.utils.file import hash_filelike

from numerique_gouv.models import NewsletterSettings, NumeriqueBlogIndexPage, NumeriqueEventsIndexPage, NumeriquePage

IMAGES_DIR = Path(__file__).resolve().parent / "ariane_images"
ROOT_SLUG = "accueil-ariane"
JOBS_URL = "https://www.welcometothejungle.com/fr/companies-v1/numerique.gouv"
NEWSLETTER_URL = "https://korli.fr/dinum"

# Sections that --update-section can replace on an existing home page (see the update_* methods)
SECTIONS = ["hero", "role", "news", "newsletter"]

# Menu target pages: (key, title, slug, slug of the page to copy from the default site or None)
# "Plan du site" is not listed: the footer template already links to the built-in sitemap view (/plan-du-site/)
MENU_PAGES = [
    ("ariane", "L’Ariane", "ariane", "dinum"),
    ("themes", "Thématiques", "thematiques", None),
    ("services", "Services", "services", "services-numeriques"),
    ("rules", "Règles & doctrines", "regles-et-doctrines", None),
    ("industry", "Industrie", "industrie", None),
    ("blog", "Blog du numérique de l’État", "blog", "blog"),
    ("accessibility", "Accessibilité", "accessibilite", "accessibilite"),
    ("legal", "Mentions légales", "mentions-legales", "mentions-legales"),
    ("privacy", "Données personnelles", "donnees-personnelles", None),
    ("cookies", "Gestion des cookies", "gestion-des-cookies", None),
]

# Pages listed in the tabs of the news section: (key, title, slug, slug of the page to copy, page class)
NEWS_PAGES = [
    ("news", "Actualités", "actualites", "actualites", NumeriqueBlogIndexPage),
    ("events", "Agenda", "agenda", "agenda", NumeriqueEventsIndexPage),
    ("press", "Espace presse", "espace-presse", "espace-presse", NumeriqueBlogIndexPage),
]

# Themes: (title, slug, description, available)
THEMES = [
    (
        "Intelligence artificielle",
        "intelligence-artificielle",
        "Le cadre pour concevoir et utiliser l’IA dans les administrations.",
        True,
    ),
    ("Cloud", "cloud", "Où et comment héberger les données et les services de l’État.", True),
    ("Données", "donnees", "Partager, ouvrir et protéger les données publiques.", True),
    (
        "Identité numérique",
        "identite-numerique",
        "Se connecter et prouver son identité en ligne, pour les usagers comme pour les agents.",
        True,
    ),
    (
        "Cyber et résilience",
        "cyber-et-resilience",
        "Protéger les systèmes d’information de l’État et assurer la continuité des services.",
        True,
    ),
    (
        "Communs numériques",
        "communs-numeriques",
        "Produire, partager et réutiliser des logiciels et des ressources ouvertes.",
        True,
    ),
    (
        "Quantique et post-quantique",
        "quantique-et-post-quantique",
        "Préparer l’État aux technologies quantiques et à la cryptographie qui y résiste.",
        False,
    ),
]

# Services: (title, description, URL, image key)
SERVICES = [
    ("La Suite", "Les outils de travail collaboratif des agents", "https://lasuite.numerique.gouv.fr/", "la-suite"),
    (
        "L’Assistant",
        "L’IA générative sécurisée pour les agents publics",
        "https://assistant.numerique.gouv.fr/",
        "assistant",
    ),
    ("FranceConnect", "L’identité numérique des usagers", "https://franceconnect.gouv.fr/", "franceconnect"),
    ("ProConnect", "L’identité numérique des professionnels", "https://proconnect.gouv.fr/", "proconnect"),
    ("data.gouv.fr", "La plateforme des données publiques", "https://www.data.gouv.fr/", "data-gouv"),
]

PARTNERS = [
    ("inria", "Inria"),
    ("cea", "CEA"),
    ("genci", "GENCI"),
    ("cnrs", "CNRS"),
    ("imt", "IMT"),
    ("dc-edic", "DC-EDIC"),
    ("polytechnique", "École polytechnique"),
    ("42", "École 42"),
]

QUICK_ACCESS = [
    ("Se connecter à Résana", "https://resana.numerique.gouv.fr/"),
    ("Se connecter à Tchap", "https://www.tchap.gouv.fr/"),
    ("Envoyer un fichier avec France Transfert", "https://francetransfert.numerique.gouv.fr/"),
    ("Ouvrir Grist", "https://grist.numerique.gouv.fr/"),
]


def page_link(page: Page) -> dict:
    return {"link_type": "page", "page": page.id}


def url_link(url: str) -> dict:
    return {"link_type": "external_url", "external_url": url}


def button(text: str, link: dict, secondary: bool = False) -> dict:
    button_type = "fr-btn fr-btn--secondary" if secondary else "fr-btn"
    return {"type": "button", "value": {**link, "text": text, "button_type": button_type}}


def buttons_list(*buttons: dict) -> dict:
    return {"type": "buttons_list", "value": {"position": "", "buttons": list(buttons)}}


def text(html: str) -> dict:
    return {"type": "text", "value": html}


def section(content: list, bg_color: str = "", top_margin: int = 5, bottom_margin: int = 5) -> dict:
    """A full width section, with an optional background color (the grey "alt" sections of the mockup)."""
    return {
        "type": "fullwidthbackground",
        "value": {
            "bg_color_class": bg_color,
            "top_margin": top_margin,
            "bottom_margin": bottom_margin,
            "content": content,
        },
    }


def column(content: list, width: str = "") -> dict:
    return {"type": "column", "value": {"width": width, "content": content}}


def multicolumns(columns: list, vertical_align: str = "") -> dict:
    return {
        "type": "multicolumns",
        "value": {
            "title": "",
            "heading_tag": "h2",
            "bg_color_class": "",
            "top_margin": 0,
            "bottom_margin": 0,
            "vertical_align": vertical_align,
            "columns": columns,
        },
    }


def item_grid(items: list, column_width: str, block_type: str = "custom_item_grid") -> dict:
    value = {"column_width": column_width, "horizontal_align": "left", "vertical_align": "", "items": items}
    if block_type == "custom_item_grid":
        value["numbers_items_to_display"] = 99
    return {"type": block_type, "value": value}


def image_value(image, alt: str = "") -> dict:
    return {"image": image.id, "decorative": not alt, "alt_text": alt}


def badges(label: str) -> list:
    return [{"type": "badges", "value": [{"type": "badge", "value": {"text": label, "color": "", "hide_icon": True}}]}]


def bullet_list(items: list) -> str:
    return "<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>"


class Command(BaseCommand):
    help = """
    Creates the "Ariane" home page from the "Wireframe accueil Ariane V5" mockup, as the root of a new Wagtail site.
    The site gets its own settings, menus and footer. The local pages linked from its menus are copies
    of the pages of the default site (when they exist) or empty pages, so that the default site is left untouched.
    If the root page already exists, only the missing entries of the top menu are added.
    With --update-images, only the images are imported again (see import_images), nothing else is changed.
    With --update-section, only one section of the existing home page is updated (see the update_* methods),
    existing images being kept as is (only the missing ones are imported); --update-news is kept as an alias
    of --update-section news.
    """

    def add_arguments(self, parser):
        parser.add_argument("--hostname", default="ariane.localhost", help="Hostname of the new site")
        parser.add_argument(
            "--port",
            type=int,
            # Locally, the port of the development server, so that the links of the new site are relative
            default=int(os.getenv("HOST_PORT", "80")),
            help="Port of the new site (default: HOST_PORT, or 80)",
        )
        parser.add_argument(
            "--update-images",
            action="store_true",
            help="Only import the images again, replacing those whose file changed, without touching the pages",
        )
        parser.add_argument(
            "--update-section",
            choices=SECTIONS,
            help="Only update this section of the existing home page: hero (header with the logos), "
            "role, news (also copies the missing news, events and press pages) or newsletter (site settings)",
        )
        parser.add_argument(
            "--update-news",
            action="store_true",
            help="Alias of --update-section news",
        )

    def handle(self, *args, **options):
        # Files stored by the current run, deleted if its transaction is rolled back
        self.uploaded_files = []
        if options["update_images"]:
            self.import_images()
            return

        root_node = Page.get_first_root_node()
        # The pages to copy come from the default site, looked up before the new site is created
        self.source_root = get_default_site().root_page

        section = "news" if options["update_news"] else options["update_section"]
        if section:
            self.run_atomic(self.update_section, root_node, section)
            return

        existing_root = root_node.get_children().filter(slug=ROOT_SLUG).first()
        if existing_root:
            self.stdout.write(f"The {ROOT_SLUG} page already exists with id {existing_root.id}")
            self.complete_top_menu(existing_root)
            return

        self.run_atomic(self.create_site, root_node, options)

    def run_atomic(self, func, *args):
        """
        Runs `func` in a transaction. Files are not transactional: on rollback, the files it uploaded
        are deleted (replaced files are kept, as they are only deleted once the change is committed).
        """
        self.uploaded_files = []
        try:
            with transaction.atomic():
                func(*args)
        except BaseException:
            for storage, name in self.uploaded_files:
                storage.delete(name)
            raise
        finally:
            self.uploaded_files = []

    def create_site(self, root_node: Page, options: dict):
        self.root = self.create_page(root_node, NumeriquePage, ROOT_SLUG, title="Accueil Ariane")
        self.site = Site.objects.create(
            hostname=options["hostname"],
            port=options["port"],
            root_page=self.root,
            site_name="Ariane",
            is_default_site=False,
        )
        self.stdout.write(self.style.SUCCESS(f"Site {self.site.hostname}:{self.site.port} created"))

        self.images = self.import_images()
        self.create_menu_pages()
        self.configure_site()
        self.configure_newsletter()
        self.create_menus()
        self.fill_home_page()

    # Pages

    def create_page(self, parent: Page, page_class, slug: str, **fields) -> Page:
        page = parent.add_child(instance=page_class(slug=slug, **fields))
        page.save_revision().publish()
        self.stdout.write(self.style.SUCCESS(f"Page {slug} created with id {page.id}"))
        return page

    def copy_or_create(
        self,
        parent: Page,
        title: str,
        slug: str,
        source_slug: str | None,
        page_class=NumeriquePage,
        required_class=None,
    ):
        """
        Copies the page of the default site whose slug is `source_slug` (with its subpages) under `parent`,
        or creates an empty page if there is none.
        With `required_class`, a source page of another type is not copied (e.g. the page chosen in a tab
        must be a blog or an event calendar).
        """
        if source_slug:
            source = Page.objects.descendant_of(self.source_root).filter(slug=source_slug).first()
            if source and source.get_view_restrictions().exists():
                # The copy would not inherit the restrictions of the source ancestors: restricted content
                # would become public on the new site
                self.stdout.write(self.style.WARNING(f"The {source_slug} page is restricted: it is not copied"))
                source = None
            if source and required_class and not issubclass(source.specific_class or Page, required_class):
                self.stdout.write(
                    self.style.WARNING(f"The {source_slug} page is not a {required_class.__name__}: it is not copied")
                )
                source = None
            # A page whose model is no longer installed cannot be copied
            if source and source.specific_class:
                copy = source.specific.copy(
                    recursive=True,
                    to=parent,
                    update_attrs={"slug": slug},
                    copy_revisions=False,
                    keep_live=True,
                    log_action=None,
                )
                self.remove_restricted_copies(source, copy)
                self.stdout.write(self.style.SUCCESS(f"Page {source_slug} copied to {slug} with id {copy.id}"))
                return copy
            self.stdout.write(self.style.WARNING(f"No page {source_slug} to copy: an empty {slug} page is created"))

        return self.create_page(parent, page_class, slug, title=title)

    def remove_restricted_copies(self, source: Page, copy: Page):
        """
        Deletes the copies of the restricted descendants of `source` (with their subpages): Wagtail only
        copies the restrictions of the top page, so they would become public on the new site.
        Copies are matched on their URL path, sibling slugs being unique.
        """
        restricted = (
            Page.objects.descendant_of(source).filter(view_restrictions__isnull=False).distinct().order_by("path")
        )
        for page in restricted:
            relative_path = page.url_path[len(source.url_path) :]
            page_copy = Page.objects.filter(url_path=copy.url_path + relative_path).first()
            # Already deleted with a restricted ancestor otherwise
            if page_copy:
                page_copy.delete()
                self.stdout.write(self.style.WARNING(f"The {page.slug} subpage is restricted: it is not copied"))
        copy.refresh_from_db()

    def create_menu_pages(self):
        self.pages = {
            key: self.copy_or_create(self.root, title, slug, source_slug)
            for key, title, slug, source_slug in MENU_PAGES
        }
        self.pages |= {
            key: self.copy_or_create(
                self.root, title, slug, source_slug, page_class=page_class, required_class=page_class
            )
            for key, title, slug, source_slug, page_class in NEWS_PAGES
        }
        self.theme_pages = [
            self.copy_or_create(self.pages["themes"], title, slug, None) for title, slug, _description, _ in THEMES
        ]

    # Images

    def import_images(self, replace_changed: bool = True) -> dict:
        """
        Imports the images extracted from the mockup, keyed by file name without extension.
        Images are shared between sites: an image with the same title is reused.
        With `replace_changed`, its file is replaced if it changed since the last import;
        otherwise it is kept as is, and only the missing images are created.
        """
        image_model = get_image_model()
        images = {}
        for path in sorted(IMAGES_DIR.iterdir()):
            title = f"Ariane – {path.stem}"
            image = image_model.objects.filter(title=title).first()
            if image and not replace_changed:
                images[path.stem] = image
                continue
            with path.open("rb") as file:
                file_hash = hash_filelike(file)
                if image and image.get_file_hash() == file_hash:
                    images[path.stem] = image
                    continue

                file.seek(0)
                width, height = willow.Image.open(file).get_size()
                file.seek(0)
                if image:
                    self.replace_image_file(image, file, path, width, height, file_hash)
                    self.stdout.write(self.style.SUCCESS(f"Image {title} updated"))
                else:
                    image = image_model.objects.create(
                        title=title,
                        file=ImageFile(file, name=path.name),
                        width=width,
                        height=height,
                        file_hash=file_hash,
                    )
                    self.uploaded_files.append((image.file.storage, image.file.name))
            images[path.stem] = image
        return images

    def replace_image_file(self, image, file, path: Path, width: int, height: int, file_hash: str):
        """
        Replaces the file of an existing image, keeping its id. The new file gets its own name, so that it
        never overwrites the old one, which is deleted only once the change is committed.
        """
        storage = image.file.storage
        old_name = image.file.name
        old_values = (image.width, image.height, image.file_hash, image.file_size)
        image.file = ImageFile(file, name=f"{path.stem}-{file_hash[:8]}{path.suffix}")
        image.width, image.height, image.file_hash, image.file_size = width, height, file_hash, None
        try:
            image.save()
        except Exception:
            # The upload happens before the database update: delete the staged file, keep the old one
            if image.file.name and image.file.name != old_name:
                storage.delete(image.file.name)
            image.file.name = old_name
            image.width, image.height, image.file_hash, image.file_size = old_values
            raise
        self.uploaded_files.append((storage, image.file.name))
        image.renditions.all().delete()
        transaction.on_commit(lambda: storage.delete(old_name))

    # Site settings and menus

    def configure_site(self):
        config = CmsDsfrConfig.for_site(self.site)
        config.site_title = "Ariane"
        config.site_tagline = "Autorité de référence de l’intelligence artificielle et du numérique de l’État"
        config.header_brand = "République française"
        config.header_brand_html = "République<br />française"
        config.footer_brand = "République française"
        config.footer_brand_html = "République<br />française"
        config.search_bar = True
        config.save()

    def configure_newsletter(self):
        """
        The newsletter block is displayed above the footer of every page of the site:
        its registration URL comes from the Sites Conformes settings, its text and illustration from ours.
        """
        benefits = [
            "Les nouvelles doctrines et règles à appliquer",
            "Les produits lancés ou mis à jour",
            "Les événements et rendez-vous à venir",
            "Une sélection d’actualités du numérique de l’État",
        ]
        config = CmsDsfrConfig.for_site(self.site)
        config.newsletter_url = NEWSLETTER_URL
        # Fallback text, used if the rich text below is emptied
        config.newsletter_description = "Une fois par mois, l’essentiel du numérique de l’État dans votre boîte."
        config.save()

        newsletter = NewsletterSettings.for_site(self.site)
        newsletter.title = "Abonnez-vous à la lettre de l’Ariane"
        newsletter.text = (
            f"<p>Une fois par mois, l’essentiel du numérique de l’État dans votre boîte :</p>{bullet_list(benefits)}"
        )
        newsletter.image = self.images["newsletter-phone"]
        newsletter.save()
        self.stdout.write(self.style.SUCCESS("Newsletter configured"))

    def menu_link(self, text: str, link: dict) -> dict:
        return {"type": "link", "value": {**link, "text": text}}

    def top_menu_items(self, blog: Page) -> list:
        return [
            self.menu_link("Blog du numérique de l’État", page_link(blog)),
            self.menu_link("Nous rejoindre", url_link(JOBS_URL)),
        ]

    def complete_top_menu(self, root: Page):
        """
        Adds the top menu entries that are missing from the site of an existing root page,
        matched on their text, without touching the other entries.
        """
        site = Site.objects.filter(root_page=root).first()
        if not site:
            self.stdout.write(self.style.WARNING(f"No site is rooted on the {ROOT_SLUG} page: top menu not updated"))
            return

        blog = root.get_children().filter(slug="blog").first()
        if not blog:
            title, slug, source_slug = next((t, s, src) for key, t, s, src in MENU_PAGES if key == "blog")
            blog = self.copy_or_create(root, title, slug, source_slug)

        top_menu, _created = TopMenu.objects.get_or_create(site=site, locale=root.locale)
        items = list(top_menu.items.raw_data)
        existing_texts = {item["value"].get("text") for item in items}
        missing = [item for item in self.top_menu_items(blog) if item["value"]["text"] not in existing_texts]
        if not missing:
            self.stdout.write("The top menu already has its entries: nothing to do")
            return

        top_menu.items = items + missing
        top_menu.save()
        self.stdout.write(self.style.SUCCESS(f"{len(missing)} entries added to the top menu"))

    def create_menus(self):
        locale = self.root.locale
        TopMenu.objects.create(site=self.site, locale=locale, items=self.top_menu_items(self.pages["blog"]))

        themes_submenu = {
            "type": "submenu",
            "value": {
                "label": "Thématiques",
                "links": [
                    self.menu_link(title, page_link(page))
                    for (title, *_), page in zip(THEMES, self.theme_pages, strict=True)
                ],
            },
        }
        MainMenu.objects.create(
            site=self.site,
            locale=locale,
            items=[
                self.menu_link("L’Ariane", page_link(self.pages["ariane"])),
                themes_submenu,
                self.menu_link("Services", page_link(self.pages["services"])),
                self.menu_link("Règles & doctrines", page_link(self.pages["rules"])),
                self.menu_link("Industrie", page_link(self.pages["industry"])),
                self.menu_link("Actualités", page_link(self.pages["news"])),
            ],
        )

        FooterBottomMenu.objects.create(
            site=self.site,
            locale=locale,
            items=[
                self.menu_link("Accessibilité : partiellement conforme", page_link(self.pages["accessibility"])),
                self.menu_link("Mentions légales", page_link(self.pages["legal"])),
                self.menu_link("Données personnelles", page_link(self.pages["privacy"])),
                self.menu_link("Gestion des cookies", page_link(self.pages["cookies"])),
            ],
        )
        self.stdout.write(self.style.SUCCESS("Menus created"))

    # Home page

    def update_section(self, root_node: Page, section: str):
        """
        Updates one section of an existing home page, the rest of the page being kept.
        The sections of the body are found by the title of their first text block.
        """
        # Locks the page until the end of the transaction, so that concurrent runs do not publish stale content
        root = root_node.get_children().filter(slug=ROOT_SLUG).select_for_update().first()
        if not root:
            self.stdout.write(self.style.WARNING(f"No {ROOT_SLUG} page: {section} section not updated"))
            return
        if root.has_unpublished_changes:
            # Publishing the update would publish the pending draft too, or discard it
            self.stdout.write(
                self.style.WARNING(
                    f"The {ROOT_SLUG} page has unpublished changes: publish or discard them, "
                    f"then run the command again. {section.capitalize()} section not updated"
                )
            )
            return

        self.root = root.specific
        self.site = Site.objects.filter(root_page=self.root).first()
        if section == "newsletter" and not self.site:
            self.stdout.write(
                self.style.WARNING(f"No site is rooted on the {ROOT_SLUG} page: newsletter section not updated")
            )
            return
        # Existing images are kept: only --update-images replaces them
        self.images = self.import_images(replace_changed=False)
        children = self.root.get_children()
        self.pages = {key: children.filter(slug=slug).first() for key, _title, slug, _source in MENU_PAGES}
        getattr(self, f"update_{section}")()
        self.root.save_revision().publish()
        self.stdout.write(self.style.SUCCESS(f"{section.capitalize()} section of the {ROOT_SLUG} page updated"))

    def menu_page(self, key: str) -> Page:
        """A page of the menus, created (or copied) if it is missing from an existing site."""
        if not self.pages.get(key):
            title, slug, source_slug = next((t, s, src) for k, t, s, src in MENU_PAGES if k == key)
            self.pages[key] = self.copy_or_create(self.root, title, slug, source_slug)
        return self.pages[key]  # type: ignore

    def find_body_sections(self, body: list, title: str) -> list:
        """
        Indexes of the full width sections whose first text block has the given title as its heading
        (there is no stable identifier of the sections: their block ids differ from page to page).
        """
        indexes = []
        for index, block in enumerate(body):
            if block["type"] != "fullwidthbackground":
                continue
            texts = [child["value"] for child in block["value"].get("content", []) if child["type"] == "text"]
            heading = re.search(r"<h2[^>]*>(.*?)</h2>", texts[0], re.DOTALL) if texts else None
            if heading and heading.group(1).strip() == title:
                indexes.append(index)
        return indexes

    def replace_body_section(self, title: str, new_section: dict | None):
        """
        Replaces the section of the body found by its title, or removes it if `new_section` is None.
        A missing section is added at the end of the body (or nothing is done when removing it).
        """
        body = list(self.root.body.raw_data)
        indexes = self.find_body_sections(body, title)
        if len(indexes) > 1:
            raise CommandError(f"{len(indexes)} sections are titled “{title}”: the page is left unchanged")
        index = indexes[0] if indexes else None
        if index is None:
            if new_section is None:
                return
            self.stdout.write(self.style.WARNING(f"No “{title}” section: it is added at the end of the page"))
            body.append(new_section)
        elif new_section is None:
            del body[index]
        else:
            body[index] = new_section
        self.root.body = body

    def update_hero(self):
        self.menu_page("ariane")
        # The former reassurance band of the body, now part of the header, is to be removed by hand
        self.root.hero = [self.hero()]

    def update_role(self):
        self.replace_body_section("Le rôle de l’Ariane", self.role_section())

    def update_news(self):
        children = self.root.get_children()
        for key, title, slug, source_slug, page_class in NEWS_PAGES:
            page = children.filter(slug=slug).first()
            if page and not issubclass(page.specific_class or Page, page_class):
                # The tabs could not list it
                page_type = page.specific_class.__name__ if page.specific_class else "Page"
                raise CommandError(
                    f"The {slug} page is a {page_type}, not a {page_class.__name__}: "
                    "rename or move it, then run the command again"
                )
            self.pages[key] = page or self.copy_or_create(
                self.root, title, slug, source_slug, page_class=page_class, required_class=page_class
            )
        self.replace_body_section("Actualités", self.news_section())

    def update_newsletter(self):
        # The site exists: checked by update_section
        self.configure_newsletter()
        # The newsletter is now displayed by the site settings, above the footer
        self.replace_body_section("Abonnez-vous à la lettre de l’Ariane", None)

    def fill_home_page(self):
        self.root.hero = [self.hero()]
        self.root.body = [
            self.role_section(),
            self.news_section(),
            self.themes_section(),
            self.services_section(),
            self.partners_section(),
            self.digital_state_section(),
            self.faq_section(),
        ]
        self.root.save_revision().publish()
        self.stdout.write(self.style.SUCCESS(f"Content of the {ROOT_SLUG} page created"))

    def hero(self) -> dict:
        logos = [
            {"image": image_value(self.images[f"logo-{key}"], alt=name), "link": ""}
            for key, name in [
                ("la-suite", "La Suite"),
                ("proconnect", "ProConnect"),
                ("franceconnect", "FranceConnect"),
                ("data-gouv", "data.gouv.fr"),
            ]
        ]
        return {
            "type": "hero_text_image_logos",
            "value": {
                "text_content": {
                    "hero_title": "Le socle commun du numérique de l’État.",
                    "hero_subtitle": "<p>L’Ariane conçoit et opère des produits numériques sûrs, souverains et "
                    "maîtrisés pour aider les équipes administratives à accélérer dans la bonne direction.</p>",
                    "position": "left",
                },
                "buttons": [button("Découvrir l’Ariane", page_link(self.pages["ariane"]))["value"]],
                "image": image_value(self.images["hero-radar"]),
                "image_format": "fr-responsive-img--1x1",
                "image_size": "",
                "layout": {"background_color": "blue-france", "top_margin": 5, "bottom_margin": 5},
                # The row below the separator line of the mockup
                "logos_text": "<p>Conçus et opérés par l’Ariane, ces produits sont utilisés par plus de "
                "500 000 agents et 46 millions d’usagers.</p>",
                "logos": logos,
            },
        }

    def role_section(self) -> dict:
        # (title, description, items, illustration from the mockup)
        roles = [
            (
                "Piloter",
                "Fixer la stratégie et les doctrines du numérique de l’État",
                ["Doctrine cloud", "Doctrine IA", "Contrôle des grands projets", "Cohérence budgétaire"],
                "role-piloter",
            ),
            (
                "Expertiser",
                "Définir les architectures de référence et les standards",
                ["Architecture de référence IA", "Valorisation des données de l’État", "Technologies à fort enjeu"],
                "role-expertiser",
            ),
            (
                "Construire",
                "Mettre à disposition et opérer les infrastructures et produits partagés",
                ["La Suite", "FranceConnect", "data.gouv.fr"],
                "role-construire",
            ),
        ]
        # Not clickable for now (no target page yet): no link
        cards = [
            {
                "type": "card",
                "value": {
                    "title": title,
                    "heading_tag": "h3",
                    "description": f"<p>{description}</p>{bullet_list(items)}",
                    # 16:9 illustration on a light blue background
                    "image": image_value(self.images[illustration]),
                    "image_ratio": "fr-ratio-16x9",
                },
            }
            for title, description, items, illustration in roles
        ]
        return section(
            [
                text(
                    "<h2>Le rôle de l’Ariane</h2><p>Trois fonctions, une ambition : doter l’État, d’ici dix ans, "
                    "d’un socle numérique unifié, sûr et maîtrisé.</p>"
                ),
                item_grid(cards, column_width="4"),
            ],
            bg_color="grey",
        )

    def recent_entries(self, block_type: str, page_field: str, page: Page) -> dict:
        return {
            "type": block_type,
            "value": {
                "title": "",
                "heading_tag": "h3",
                page_field: page.id,
                "entries_count": 3,
                "show_filters": False,
                # As in the mockup: title, tag, date and image only
                "hide_description": True,
            },
        }

    def news_section(self) -> dict:
        tabs = [
            ("Actualités", self.recent_entries("blog_recent_entries", "blog", self.pages["news"])),
            ("Événements", self.recent_entries("events_recent_entries", "index_page", self.pages["events"])),
            ("Presse", self.recent_entries("blog_recent_entries", "blog", self.pages["press"])),
        ]
        return section(
            [
                text("<h2>Actualités</h2><p>Les annonces, les rendez-vous et les communiqués de l’Ariane.</p>"),
                {
                    "type": "tabs",
                    "value": [
                        {"type": "tabs", "value": {"title": title, "content": [block]}} for title, block in tabs
                    ],
                },
            ]
        )

    def themes_section(self) -> dict:
        tiles = []
        for (title, slug, description, available), page in zip(THEMES, self.theme_pages, strict=True):
            tile = {
                "title": title,
                "heading_tag": "h3",
                "description": f"<p>{description}</p>",
                # Pictogram of the mockup, named after the theme slug
                "image": image_value(self.images[f"theme-{slug}"]),
            }
            if available:
                tile |= {"link": page_link(page), "detail_text": "Mise à jour le 01/07/2027"}
            else:
                tile["top_detail_badges_tags"] = badges("Bientôt disponible")
            tiles.append({"type": "tile", "value": tile})

        return section(
            [
                text(
                    "<h2>Les thématiques que nous portons</h2><p>Pour chaque sujet, retrouvez les règles à appliquer, "
                    "les services disponibles et les interlocuteurs de l’Ariane.</p>"
                ),
                item_grid(tiles, column_width="3"),
            ],
            bg_color="grey",
        )

    def services_section(self) -> dict:
        """
        The header, the first three services as one large card and two stacked ones
        ("vertical highlight cards"), then the other services.
        """
        cards = [
            {
                "title": title,
                "heading_tag": "h3",
                "description": f"<p>{description}</p>",
                "image": image_value(self.images[f"service-{image_key}"]),
                "image_ratio": "fr-ratio-16x9",
                "call_to_action": [
                    {
                        "type": "buttons",
                        "value": [button(f"Découvrir {title}", url_link(url), secondary=True)],
                    }
                ],
            }
            for title, description, url, image_key in SERVICES
        ]
        header = multicolumns(
            [
                column(
                    [
                        text(
                            "<h2>Des services prêts à l’emploi</h2><p>Conçus et opérés par l’Ariane, utilisés "
                            "chaque jour par les agents et les usagers.</p>"
                        )
                    ],
                    width="9",
                ),
                column(
                    [
                        {
                            "type": "image",
                            "value": {
                                "image": image_value(
                                    self.images["numerique-gouv-logo"], alt="Services labellisés numerique.gouv"
                                ),
                                "width": "",
                                "image_ratio": "original",
                            },
                        }
                    ],
                    width="3",
                ),
            ],
            vertical_align="middle",
        )
        main_card, secondary_card, tertiary_card, *other_cards = cards
        return section(
            [
                header,
                {
                    "type": "vertical_highlight_cards",
                    "value": {
                        "main_card": main_card,
                        "secondary_card": secondary_card,
                        "tertiary_card": tertiary_card,
                    },
                },
                item_grid([{"type": "card", "value": card} for card in other_cards], column_width="6"),
            ]
        )

    def partners_section(self) -> dict:
        # Logos of various proportions, displayed with a common height
        logo_wall = {
            "type": "logo_wall",
            "value": {
                "max_height": "4.5rem",
                "logos": [
                    {"image": image_value(self.images[f"partner-{key}"], alt=name), "link": ""}
                    for key, name in PARTNERS
                ],
            },
        }
        return section(
            [
                text(
                    "<h2>Nos partenaires</h2><p>L’Ariane s’appuie sur la recherche, l’enseignement supérieur et ses "
                    "partenaires européens pour construire un numérique de l’État souverain.</p>"
                ),
                logo_wall,
                text(
                    "<p>Vous êtes un organisme de recherche, une école ou un acteur européen et souhaitez travailler "
                    "avec l’Ariane ?</p>"
                ),
                buttons_list(button("Devenir partenaire", page_link(self.pages["ariane"]))),
            ]
        )

    def digital_state_section(self) -> dict:
        return section(
            [
                multicolumns(
                    [
                        column(
                            [
                                text(
                                    "<h2>Le numérique de l’État</h2><p>Ministères, directions du numérique, "
                                    "opérateurs : tout comprendre sur les acteurs du numérique de l’État.</p>"
                                ),
                                buttons_list(
                                    button("Voir l’organisation", page_link(self.pages["ariane"]), secondary=True),
                                    button(
                                        "Lire le blog du numérique de l’État",
                                        page_link(self.pages["blog"]),
                                        secondary=True,
                                    ),
                                ),
                            ],
                            width="6",
                        ),
                        column(
                            [
                                {
                                    "type": "image",
                                    "value": {
                                        "image": image_value(self.images["numerique-gouv-logo"]),
                                        "width": "",
                                        "image_ratio": "original",
                                    },
                                }
                            ],
                            width="6",
                        ),
                    ],
                    vertical_align="middle",
                )
            ],
            bg_color="grey",
        )

    def faq_section(self) -> dict:
        def answer(html: str, link_text: str, url: str) -> str:
            return f'{html}<p><a href="{url}">{link_text}</a></p>'

        questions = [
            (
                "Qu’est-ce que l’Ariane, et qu’est-ce qui change par rapport à la DINUM ?",
                "<p>Depuis le 1er janvier 2027, l’Ariane est l’autorité de référence de l’intelligence artificielle "
                "et du numérique de l’État, placée sous l’autorité du Premier ministre. Elle reprend les missions de "
                "la DINUM, dont celles d’Etalab.</p>"
                f'<p><a linktype="page" id="{self.pages["ariane"].id}">Découvrir l’Ariane</a></p>',
            ),
            (
                "Qu’est-ce que le RGAA, et à qui s’applique-t-il ?",
                answer(
                    "<p>Le référentiel général d’amélioration de l’accessibilité fixe les règles pour rendre "
                    "un service numérique utilisable par tous. Il s’applique aux services numériques publics "
                    "et à certaines entreprises.</p>",
                    "Comprendre le RGAA",
                    "https://accessibilite.numerique.gouv.fr/",
                ),
            ),
            (
                "France Transfert est-il gratuit, et ouvert aux particuliers ?",
                answer(
                    "<p>France Transfert est gratuit. Il sert aux échanges avec l’administration : un agent "
                    "public doit être l’expéditeur ou le destinataire.</p>",
                    "Découvrir France Transfert",
                    "https://francetransfert.numerique.gouv.fr/",
                ),
            ),
            (
                "Comment accéder à Tchap et aux outils de La Suite ?",
                answer(
                    "<p>Les agents publics se connectent avec leur adresse professionnelle, via ProConnect.</p>",
                    "Découvrir La Suite",
                    "https://lasuite.numerique.gouv.fr/",
                ),
            ),
        ]
        quick_access = {
            "type": "tags_list",
            "value": [
                {"type": "tag", "value": {"label": label, "is_small": False, "color": "", "link": url_link(url)}}
                for label, url in QUICK_ACCESS
            ],
        }
        return section(
            [
                text(
                    "<h2>Questions fréquentes</h2><p>Les réponses aux questions les plus recherchées sur les services "
                    "numériques de l’État.</p>"
                ),
                # Direct accesses above the questions, as in the mockup
                text("<h3>Accès directs</h3>"),
                quick_access,
                {
                    "type": "accordions",
                    "value": [
                        {"type": "accordion", "value": {"title": question, "content": content}}
                        for question, content in questions
                    ],
                },
            ]
        )
