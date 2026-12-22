import xml.etree.ElementTree as ET
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.utils import timezone
from sites_conformes.core.constants import EXAMPLE_IMAGE_ERROR_PATH, EXAMPLE_IMAGE_ERROR_TITLE
from sites_conformes.core.management.commands.create_demo_pages import Command as CreateDemoPagesCommand
from sites_conformes.core.models import CmsDsfrConfig
from sites_conformes.core.utils import get_default_site
from sites_conformes.menus.models import FooterBottomMenu, MainMenu, TopMenu
from wagtail.images import get_image_model
from wagtail.models import Page, PageViewRestriction, Site
from wagtail.test.utils import WagtailPageTestCase
from wagtail.utils.file import hash_filelike

from numerique_gouv.management.commands.create_ariane_home import IMAGES_DIR
from numerique_gouv.models import (
    HubPages,
    NewsletterSettings,
    NumeriqueBlogEntryPage,
    NumeriqueBlogIndexPage,
    NumeriqueEventPage,
    NumeriqueEventsIndexPage,
    NumeriquePage,
    OffersEntryPage,
    PageTag,
    ProductsEntryPage,
    ProductsIndexPage,
)


class CreateE2EPagesTestCase(WagtailPageTestCase):
    def call_command(self):
        call_command("create_e2e_pages", stdout=StringIO())

    def test_creates_renderable_pages(self):
        self.call_command()

        self.assertEqual(NumeriqueBlogEntryPage.objects.live().count(), 4)
        self.assertEqual(OffersEntryPage.objects.live().count(), 11)
        self.assertEqual(ProductsEntryPage.objects.live().count(), 3)

        for slug in [
            "actualites",
            "offre-accompagnement",
            "services-numeriques",
            "hub-intelligence-artificielle",
            "rejoignez-nous",
            "numerique-etat",
            "colonnes",
        ]:
            with self.subTest(slug=slug):
                page = Page.objects.get(slug=slug).specific
                self.assertPageIsRenderable(page)

    def test_creates_the_content_used_on_numerique_gouv(self):
        self.call_command()

        self.assertTrue(CmsDsfrConfig.objects.get().search_bar)
        self.assertGreater(OffersEntryPage.objects.live().filter(type__slug="expertise").count(), 6)

        slider = NumeriquePage.objects.get(slug="rejoignez-nous").body[0].value["content"][0]
        self.assertEqual(slider.block_type, "slider")
        self.assertEqual(len(slider.value["blocks"]), 3)

        grid = NumeriquePage.objects.get(slug="numerique-etat").body[0].value
        self.assertEqual(len(grid["items"]), 10)
        self.assertEqual(grid["numbers_items_to_display"], 4)

        columns = NumeriquePage.objects.get(slug="colonnes").body[0].value["content"]
        self.assertEqual(
            [(child.block_type, child.value.get("width")) for child in columns if child.block_type != "text"],
            [("custom_ajustable_column", "8"), ("custom_ajustable_column", "4")],
        )

    def test_hub_lists_tagged_content(self):
        self.call_command()

        hub = HubPages.objects.get()
        self.assertEqual(len(hub.get_entries("blog")), 2)
        self.assertEqual(len(hub.get_entries("offers")), 2)
        self.assertEqual(len(hub.get_entries("products")), 1)

    def test_is_idempotent(self):
        self.call_command()
        page_count = Page.objects.count()

        self.call_command()

        self.assertEqual(Page.objects.count(), page_count)
        self.assertEqual(PageTag.objects.filter(slug="ia").count(), 1)

    def test_creates_a_user_for_the_password_reset_tests(self):
        self.call_command()
        self.call_command()

        user = get_user_model().objects.get(email="e2e-password-reset@example.com")
        self.assertTrue(user.is_active)
        self.assertTrue(user.has_usable_password())


class CreateDemoPagesTestCase(WagtailPageTestCase):
    def test_imports_images_from_the_installed_package(self):
        # Regression: before 4.5.0, upstream resolved image paths from BASE_DIR, which failed with
        # sites_conformes installed as a package
        image = CreateDemoPagesCommand().get_or_import_image(EXAMPLE_IMAGE_ERROR_PATH, EXAMPLE_IMAGE_ERROR_TITLE)

        self.assertTrue(get_image_model().objects.filter(pk=image.pk, title=EXAMPLE_IMAGE_ERROR_TITLE).exists())


class CreateArianeHomeTestCase(WagtailPageTestCase):
    def setUp(self):
        # Pages of the default site that the command copies
        self.home = get_default_site().root_page
        self.legal = self.add_page(self.home, NumeriquePage, "mentions-legales", "Mentions légales")
        products = self.add_page(self.home, ProductsIndexPage, "services-numeriques", "Services numériques")
        self.add_page(products, ProductsEntryPage, "proconnect", "ProConnect")
        self.news = self.add_page(self.home, NumeriqueBlogIndexPage, "actualites", "Actualités")
        self.add_page(self.news, NumeriqueBlogEntryPage, "article-1", "Article 1")
        self.add_page(self.news, NumeriqueBlogEntryPage, "article-2", "Article 2")
        self.agenda = self.add_page(self.home, NumeriqueEventsIndexPage, "agenda", "Agenda")
        next_week = timezone.now() + timedelta(days=7)
        self.add_page(
            self.agenda,
            NumeriqueEventPage,
            "evenement-1",
            "Événement à venir",
            event_date_start=next_week,
            event_date_end=next_week,
        )
        self.press = self.add_page(self.home, NumeriqueBlogIndexPage, "espace-presse", "Espace presse")
        self.add_page(self.press, NumeriqueBlogEntryPage, "communique-1", "Communiqué de presse")

    def add_page(self, parent, page_class, slug, title, **fields):
        page = parent.add_child(instance=page_class(slug=slug, title=title, **fields))
        page.save_revision().publish()
        return page

    def call_command(self):
        call_command("create_ariane_home", port=80, stdout=StringIO())

    def get_root(self):
        return NumeriquePage.objects.get(slug="accueil-ariane")

    def test_creates_a_site_rooted_on_the_new_page(self):
        self.call_command()

        root = self.get_root()
        self.assertEqual(root.depth, 2)
        site = Site.objects.get(hostname="ariane.localhost")
        self.assertEqual(site.root_page_id, root.id)
        self.assertFalse(site.is_default_site)
        self.assertEqual(CmsDsfrConfig.for_site(site).site_title, "Ariane")

    def test_creates_renderable_pages_with_valid_content(self):
        self.call_command()

        root = self.get_root()
        for page in [root, *root.get_descendants().specific()]:
            with self.subTest(slug=page.slug):
                self.assertRendersOnTheNewSite(page)

        # The content must be accepted by the admin as is
        root.hero.stream_block.clean(root.hero)
        root.body.stream_block.clean(root.body)

        # Header: text, image and buttons, then the text and the four logos of the mockup
        hero = root.hero[0]
        self.assertEqual(hero.block_type, "hero_text_image_logos")
        self.assertIn("500 000 agents", str(hero.value["logos_text"]))
        self.assertEqual(
            [logo["image"].title for logo in hero.value["logos"]],
            [f"Ariane – logo-{name}" for name in ["la-suite", "proconnect", "franceconnect", "data-gouv"]],
        )

        # "Le rôle de l'Ariane": three cards with the illustrations of the mockup and a bulleted list
        role_grid = root.body[0].value["content"][1].value
        self.assertEqual([item.block_type for item in role_grid["items"]], ["card"] * 3)
        piloter = role_grid["items"][0].value
        self.assertEqual(piloter["image"].title, "Ariane – role-piloter")
        self.assertIn("<li>Doctrine cloud</li>", str(piloter["description"]))

        # "Les thématiques que nous portons": each tile has the pictogram of its theme
        themes_grid = root.body[2].value["content"][1].value
        self.assertEqual(
            [tile.value["image"].title for tile in themes_grid["items"]][:2],
            ["Ariane – theme-intelligence-artificielle", "Ariane – theme-cloud"],
        )

        # "Questions fréquentes": the direct accesses are a list of tags
        quick_access = root.body[6].value["content"][2]
        self.assertEqual(quick_access.block_type, "tags_list")
        self.assertEqual(len(quick_access.value), 4)
        self.assertEqual(root.body[6].value["content"][3].block_type, "accordions")
        # Nested in a section, the tags are rendered (see templates/sites_conformes_core/blocks/tags_list.html)
        html = quick_access.render()
        self.assertIn("Se connecter à Résana", html)
        self.assertNotIn("bg_color_class", html)

        self.assertEqual(
            [block.block_type for block in root.body],
            ["fullwidthbackground"] * 7,
        )

        # "Des services prêts à l'emploi": a large card and two stacked ones, then the other services
        services = root.body[3].value["content"]
        self.assertEqual(services[1].block_type, "vertical_highlight_cards")
        highlight = services[1].value
        self.assertEqual(
            [highlight[key]["title"] for key in ["main_card", "secondary_card", "tertiary_card"]],
            ["La Suite", "L’Assistant", "FranceConnect"],
        )
        self.assertEqual(len(services[2].value["items"]), 2)

        # "Nos partenaires": the logos share a common height in a logo wall
        logo_wall = root.body[4].value["content"][1]
        self.assertEqual(logo_wall.block_type, "logo_wall")
        self.assertEqual(logo_wall.value["logos"][0]["image"].title, "Ariane – partner-inria")
        self.assertEqual(logo_wall.value["logos"][0]["image"].contextual_alt_text, "Inria")

    @override_settings(ALLOWED_HOSTS=["ariane.localhost"])
    def assertRendersOnTheNewSite(self, page):
        # assertPageIsRenderable ignores the hostname of the page URL, so it would query the default site
        _site_id, root_url, path = page.get_url_parts()
        self.assertEqual(root_url, "http://ariane.localhost")
        response = self.client.get(path, HTTP_HOST="ariane.localhost")
        if isinstance(page, ProductsEntryPage):
            # Product pages redirect to their index page
            self.assertRedirects(response, page.get_parent().url, fetch_redirect_response=False)
            return
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page"].id, page.id)

    def test_copies_the_existing_pages_and_creates_the_missing_ones(self):
        self.call_command()

        root = self.get_root()
        news = NumeriqueBlogIndexPage.objects.child_of(root).get(slug="actualites")
        self.assertEqual(news.get_children().live().count(), 2)
        agenda = NumeriqueEventsIndexPage.objects.child_of(root).get(slug="agenda")
        self.assertEqual(agenda.get_children().live().count(), 1)
        press = NumeriqueBlogIndexPage.objects.child_of(root).get(slug="espace-presse")
        self.assertEqual(press.get_children().live().count(), 1)
        services = ProductsIndexPage.objects.child_of(root).get(slug="services")
        self.assertEqual(services.get_children().count(), 1)
        legal = NumeriquePage.objects.child_of(root).get(slug="mentions-legales")
        self.assertNotEqual(legal.id, self.legal.id)

        # The originals are left untouched
        self.assertEqual(self.news.get_children().count(), 2)
        self.assertEqual(Page.objects.get(id=self.legal.id).get_parent().id, self.home.id)

        # No page to copy: an empty page is created
        self.assertTrue(NumeriquePage.objects.child_of(root).filter(slug="industrie").exists())
        themes = root.get_children().get(slug="thematiques")
        self.assertEqual(themes.get_children().count(), 7)

    @override_settings(ALLOWED_HOSTS=["ariane.localhost"])
    def get_home_html(self):
        return self.client.get("/", HTTP_HOST="ariane.localhost").content.decode()

    def test_news_tabs_list_the_copied_pages(self):
        self.call_command()

        root = self.get_root()
        tabs = root.body[1].value["content"][1].value
        self.assertEqual(
            [(tab.value["title"], tab.value["content"][0].block_type) for tab in tabs],
            [
                ("Actualités", "blog_recent_entries"),
                ("Événements", "events_recent_entries"),
                ("Presse", "blog_recent_entries"),
            ],
        )
        self.assertEqual(tabs[1].value["content"][0].value["index_page"].get_parent().id, root.id)
        self.assertEqual(tabs[2].value["content"][0].value["blog"].get_parent().id, root.id)

        html = self.get_home_html()
        for title in ["Article 1", "Événement à venir", "Communiqué de presse"]:
            self.assertIn(title, html)
        self.assertNotIn("JJ/MM/AAAA", html)
        # As in the mockup, the news cards have no summary
        self.assertTrue(all(tab.value["content"][0].value["hide_description"] for tab in tabs))
        news_html = html.split("<h2>Actualités</h2>")[1].split("Les thématiques que nous portons")[0]
        self.assertIn("Article 1", news_html)
        self.assertNotIn("fr-card__desc", news_html)

    def test_update_news_replaces_the_news_section_of_an_existing_home(self):
        self.call_command()
        root = self.get_root()
        # A home page created before the events and press tabs were wired to real pages
        for slug in ["agenda", "espace-presse"]:
            root.get_children().get(slug=slug).delete()
        body = list(root.body.raw_data)
        old_tabs = body[1]["value"]["content"][1]["value"]
        body[1]["value"]["content"][1]["value"] = old_tabs[:1]
        root.body = body
        root.save_revision().publish()
        block_types = [block["type"] for block in root.body.raw_data]
        hero = list(root.hero.raw_data)

        call_command("create_ariane_home", update_news=True, stdout=StringIO())

        root = self.get_root()
        self.assertEqual([block["type"] for block in root.body.raw_data], block_types)
        self.assertEqual(list(root.hero.raw_data), hero)
        self.assertEqual(len(root.body[1].value["content"][1].value), 3)
        self.assertTrue(NumeriqueEventsIndexPage.objects.child_of(root).filter(slug="agenda").exists())
        self.assertTrue(NumeriqueBlogIndexPage.objects.child_of(root).filter(slug="espace-presse").exists())
        root.body.stream_block.clean(root.body)
        html = self.get_home_html()
        self.assertIn("Événement à venir", html)
        self.assertIn("Communiqué de presse", html)

        # Run again, with the generic option: the pages are not copied twice
        page_count = Page.objects.count()
        call_command("create_ariane_home", update_section="news", stdout=StringIO())
        self.assertEqual(Page.objects.count(), page_count)

    def test_update_section_without_home_page(self):
        for section in ["hero", "role", "news", "newsletter"]:
            with self.subTest(section=section):
                stdout = StringIO()
                page_count = Page.objects.count()

                call_command("create_ariane_home", update_section=section, stdout=stdout)

                self.assertIn("No accueil-ariane page", stdout.getvalue())
                self.assertEqual(Page.objects.count(), page_count)

    def make_previous_version(self):
        """
        Turns the created home page into the previous version of the mockup: header without logos,
        role tiles and newsletter section in the body, no newsletter settings.
        """
        self.call_command()
        root = self.get_root()
        hero = dict(root.hero.raw_data[0])
        hero["type"] = "hero_text_image"
        hero["value"] = {k: v for k, v in hero["value"].items() if k not in ["logos_text", "logos"]}
        role = {
            "type": "fullwidthbackground",
            "value": {"content": [{"type": "text", "value": "<h2>Le rôle de l’Ariane</h2>"}]},
        }
        newsletter = {
            "type": "fullwidthbackground",
            "value": {"content": [{"type": "text", "value": "<h2>Abonnez-vous à la lettre de l’Ariane</h2>"}]},
        }
        body = list(root.body.raw_data)
        root.hero = [hero]
        root.body = [role, *body[1:], newsletter]
        root.save_revision().publish()
        NewsletterSettings.objects.all().delete()
        return root

    def test_update_hero_only_replaces_the_header(self):
        root = self.make_previous_version()
        body = list(root.body.raw_data)

        call_command("create_ariane_home", update_section="hero", stdout=StringIO())

        root = self.get_root()
        self.assertEqual(root.hero[0].block_type, "hero_text_image_logos")
        self.assertEqual(list(root.body.raw_data), body)
        root.hero.stream_block.clean(root.hero)
        html = self.get_home_html()
        self.assertIn("ng-hero-logos", html)
        # Not wrapped in a container: the background takes the full width
        self.assertNotIn("cmsfr-block-hero_text_image_logos", html)

    def test_update_role_replaces_the_role_section_only(self):
        root = self.make_previous_version()
        block_types = [block["type"] for block in root.body.raw_data]
        hero = list(root.hero.raw_data)

        call_command("create_ariane_home", update_section="role", stdout=StringIO())

        root = self.get_root()
        self.assertEqual([block["type"] for block in root.body.raw_data], block_types)
        self.assertEqual(list(root.hero.raw_data), hero)
        role_grid = root.body[0].value["content"][1].value
        self.assertEqual([item.block_type for item in role_grid["items"]], ["card"] * 3)
        root.body.stream_block.clean(root.body)
        self.assertIn("<li>Doctrine cloud</li>", self.get_home_html())

    def test_update_section_does_not_replace_existing_images(self):
        self.call_command()
        image_model = get_image_model()
        image = image_model.objects.get(title="Ariane – role-piloter")
        # An image whose file differs from the one of the mockup
        image.file = ContentFile(b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>', name="old.svg")
        image.width, image.height, image.file_hash = 1, 1, "old-hash"
        image.save()
        file_name = image.file.name
        image_count = image_model.objects.count()

        call_command("create_ariane_home", update_section="role", stdout=StringIO())

        image.refresh_from_db()
        self.assertEqual((image.file.name, image.file_hash, image.width, image.height), (file_name, "old-hash", 1, 1))
        self.assertEqual(image_model.objects.count(), image_count)
        piloter = self.get_root().body[0].value["content"][1].value["items"][0].value
        self.assertEqual(piloter["image"].id, image.id)

    def test_update_newsletter_configures_the_site_and_removes_the_body_section(self):
        root = self.make_previous_version()
        body_count = len(root.body.raw_data)

        call_command("create_ariane_home", update_section="newsletter", stdout=StringIO())

        root = self.get_root()
        self.assertEqual(len(root.body.raw_data), body_count - 1)
        self.assertNotIn("Abonnez-vous", str(root.body.raw_data))
        site = Site.objects.get(hostname="ariane.localhost")
        newsletter = NewsletterSettings.for_site(site)
        self.assertEqual(newsletter.image.title, "Ariane – newsletter-phone")
        self.assertTrue(newsletter.show_newsletter_block())
        html = self.get_home_html()
        self.assertIn("Abonnez-vous à la lettre de l’Ariane", html)
        self.assertIn("<li>Les produits lancés ou mis à jour</li>", html)
        self.assertIn("ng-follow--illustrated", html)

    def test_update_section_stops_when_several_sections_have_the_heading(self):
        root = self.make_previous_version()
        body = list(root.body.raw_data)
        root.body = [*body, body[0]]
        root.save_revision().publish()
        body = list(root.body.raw_data)

        with self.assertRaises(CommandError):
            call_command("create_ariane_home", update_section="role", stdout=StringIO())

        self.assertEqual(list(self.get_root().body.raw_data), body)

    def test_update_section_matches_the_exact_heading(self):
        root = self.make_previous_version()
        # A section whose heading only contains the title is not replaced
        other = {
            "type": "fullwidthbackground",
            "value": {"content": [{"type": "text", "value": "<h2>Le rôle de l’Ariane en Europe</h2>"}]},
        }
        root.body = [other, *root.body.raw_data]
        root.save_revision().publish()

        call_command("create_ariane_home", update_section="role", stdout=StringIO())

        root = self.get_root()
        self.assertEqual(root.body.raw_data[0]["value"]["content"][0]["value"], other["value"]["content"][0]["value"])
        self.assertEqual(root.body[1].value["content"][1].block_type, "custom_item_grid")

    def test_update_newsletter_without_site_changes_nothing(self):
        root = self.make_previous_version()
        Site.objects.filter(root_page=root).delete()
        revision_id = root.latest_revision_id
        stdout = StringIO()

        call_command("create_ariane_home", update_section="newsletter", stdout=stdout)

        self.assertIn("No site is rooted", stdout.getvalue())
        self.assertNotIn("section of the", stdout.getvalue())
        root = self.get_root()
        self.assertEqual(root.latest_revision_id, revision_id)
        self.assertIn("Abonnez-vous", str(root.body.raw_data))

    def test_update_section_keeps_a_pending_draft(self):
        root = self.make_previous_version()
        root.title = "Brouillon"
        draft = root.save_revision()
        stdout = StringIO()

        call_command("create_ariane_home", update_section="role", stdout=stdout)

        self.assertIn("unpublished changes", stdout.getvalue())
        root = self.get_root()
        self.assertEqual(root.latest_revision_id, draft.id)
        self.assertTrue(root.has_unpublished_changes)

    def test_news_source_of_another_type_is_not_copied(self):
        self.agenda.delete()
        self.add_page(self.home, NumeriquePage, "agenda", "Agenda")

        self.call_command()

        self.assertTrue(NumeriqueEventsIndexPage.objects.child_of(self.get_root()).filter(slug="agenda").exists())

    def test_update_news_stops_on_an_incompatible_page(self):
        self.call_command()
        root = self.get_root()
        root.get_children().get(slug="agenda").delete()
        self.add_page(root, NumeriquePage, "agenda", "Agenda")
        body = list(root.body.raw_data)

        with self.assertRaisesMessage(CommandError, "not a NumeriqueEventsIndexPage"):
            call_command("create_ariane_home", update_section="news", stdout=StringIO())

        self.assertEqual(list(self.get_root().body.raw_data), body)

    def test_restricted_source_pages_are_not_copied(self):
        # The restriction is inherited from an ancestor outside the copied branch
        PageViewRestriction.objects.create(page=self.home, restriction_type=PageViewRestriction.LOGIN)

        self.call_command()

        legal = NumeriquePage.objects.child_of(self.get_root()).get(slug="mentions-legales")
        self.assertEqual(legal.get_children().count(), 0)
        self.assertFalse(legal.get_view_restrictions().exists())
        news = NumeriqueBlogIndexPage.objects.child_of(self.get_root()).get(slug="actualites")
        self.assertEqual(news.get_children().count(), 0)

    def test_restricted_subpages_of_copied_pages_are_not_copied(self):
        article = Page.objects.child_of(self.news).get(slug="article-1")
        restricted = self.add_page(article, NumeriqueBlogEntryPage, "sous-article", "Sous-article")
        PageViewRestriction.objects.create(page=article, restriction_type=PageViewRestriction.LOGIN)
        PageViewRestriction.objects.create(page=restricted, restriction_type=PageViewRestriction.LOGIN)
        stdout = StringIO()

        call_command("create_ariane_home", port=80, stdout=stdout)

        news = NumeriqueBlogIndexPage.objects.child_of(self.get_root()).get(slug="actualites")
        self.assertEqual(list(news.get_children().values_list("slug", flat=True)), ["article-2"])
        self.assertEqual(news.numchild, 1)
        self.assertIn("The article-1 subpage is restricted", stdout.getvalue())
        # The source pages are kept
        self.assertTrue(Page.objects.filter(id=restricted.id).exists())

    def test_uploaded_images_are_deleted_on_rollback(self):
        root = self.make_previous_version()
        body = list(root.body.raw_data)
        root.body = [*body, body[0]]
        root.save_revision().publish()
        image_model = get_image_model()
        image = image_model.objects.get(title="Ariane – role-piloter")
        storage, file_name = image.file.storage, image.file.name
        image.delete()
        # The file of the deleted image may be kept by the storage: remove it so that the check is meaningful
        if storage.exists(file_name):
            storage.delete(file_name)
        names_before = set(storage.listdir("original_images")[1])

        with self.assertRaises(CommandError):
            call_command("create_ariane_home", update_section="role", stdout=StringIO())

        self.assertFalse(image_model.objects.filter(title="Ariane – role-piloter").exists())
        self.assertEqual(set(storage.listdir("original_images")[1]), names_before)

    def test_menus_belong_to_the_new_site_only(self):
        self.call_command()

        site = Site.objects.get(hostname="ariane.localhost")
        for menu_class in [TopMenu, MainMenu, FooterBottomMenu]:
            with self.subTest(menu=menu_class.__name__):
                self.assertEqual(list(menu_class.objects.values_list("site", flat=True)), [site.id])

        main_menu = MainMenu.objects.get(site=site)
        self.assertEqual(
            [item.block_type for item in main_menu.items], ["link", "submenu", "link", "link", "link", "link"]
        )
        # Every page link points into the new site
        root = self.get_root()
        for menu in [TopMenu.objects.get(), main_menu, FooterBottomMenu.objects.get()]:
            for page_id in self.linked_page_ids(menu.items.raw_data):
                self.assertTrue(Page.objects.descendant_of(root).filter(id=page_id).exists())

    def linked_page_ids(self, items):
        for item in items:
            value = item["value"]
            if value.get("page"):
                yield value["page"]
            yield from self.linked_page_ids(value.get("links", []))

    def test_animated_illustrations_are_self_contained_svg(self):
        for name in ["hero-radar", "role-piloter", "role-expertiser", "role-construire"]:
            with self.subTest(name=name):
                svg = (IMAGES_DIR / f"{name}.svg").read_text()
                ET.fromstring(svg)
                # The animations are embedded, and disabled for users who limit motion
                self.assertIn("@keyframes", svg)
                self.assertIn("prefers-reduced-motion", svg)

    def test_role_illustrations_use_blue_strokes_with_a_red_accent(self):
        for name in ["role-piloter", "role-expertiser", "role-construire"]:
            with self.subTest(name=name):
                svg = (IMAGES_DIR / f"{name}.svg").read_text()
                self.assertNotIn("#161616", svg)
                self.assertIn("#000091", svg)
                self.assertIn("#e1000f", svg)

    def test_replaces_an_image_whose_file_changed(self):
        image = get_image_model().objects.create(
            title="Ariane – role-piloter",
            file=ContentFile(b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>', name="old.svg"),
            width=1,
            height=1,
        )

        self.call_command()

        image.refresh_from_db()
        with (IMAGES_DIR / "role-piloter.svg").open("rb") as file:
            self.assertEqual(image.file_hash, hash_filelike(file))
        self.assertEqual((image.width, image.height), (272, 153))
        self.assertEqual(get_image_model().objects.filter(title="Ariane – role-piloter").count(), 1)

    def test_update_images_only_replaces_the_changed_images(self):
        image = get_image_model().objects.create(
            title="Ariane – role-piloter",
            file=ContentFile(b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>', name="old.svg"),
            width=1,
            height=1,
        )
        page_count = Page.objects.count()

        call_command("create_ariane_home", update_images=True, stdout=StringIO())

        image.refresh_from_db()
        with (IMAGES_DIR / "role-piloter.svg").open("rb") as file:
            self.assertEqual(image.file_hash, hash_filelike(file))
        # No page, site or menu is created
        self.assertEqual(Page.objects.count(), page_count)
        self.assertFalse(Site.objects.filter(hostname="ariane.localhost").exists())
        self.assertFalse(TopMenu.objects.exists())

    def test_completes_the_top_menu_of_an_existing_site(self):
        self.call_command()
        site = Site.objects.get(hostname="ariane.localhost")
        top_menu = TopMenu.objects.get(site=site)
        other_link = {"type": "link", "value": {"text": "Autre lien", "external_url": "https://example.com"}}
        # Only one of the expected entries is left, after another entry
        top_menu.items = [other_link, top_menu.items.raw_data[1]]
        top_menu.save()

        self.call_command()

        top_menu.refresh_from_db()
        texts = [item["value"]["text"] for item in top_menu.items.raw_data]
        self.assertEqual(texts, ["Autre lien", "Nous rejoindre", "Blog du numérique de l’État"])
        blog = Page.objects.descendant_of(self.get_root()).get(slug="blog")
        self.assertEqual(top_menu.items.raw_data[2]["value"]["page"], blog.id)

    def test_creates_the_missing_top_menu_of_an_existing_site(self):
        self.call_command()
        TopMenu.objects.all().delete()

        self.call_command()

        site = Site.objects.get(hostname="ariane.localhost")
        texts = [item["value"]["text"] for item in TopMenu.objects.get(site=site).items.raw_data]
        self.assertEqual(texts, ["Blog du numérique de l’État", "Nous rejoindre"])

    def test_is_idempotent(self):
        self.call_command()
        page_count = Page.objects.count()
        image_count = get_image_model().objects.count()
        top_menu_items = list(TopMenu.objects.get().items.raw_data)

        self.call_command()

        self.assertEqual(Page.objects.count(), page_count)
        self.assertEqual(get_image_model().objects.count(), image_count)
        self.assertEqual(Site.objects.filter(hostname="ariane.localhost").count(), 1)
        self.assertEqual(list(TopMenu.objects.get().items.raw_data), top_menu_items)
