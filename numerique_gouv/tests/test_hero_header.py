import importlib
import json

from django.apps import apps
from django.utils import timezone
from wagtail.images import get_image_model
from wagtail.images.tests.utils import get_test_image_file

from numerique_gouv.blocks import NumeriqueStreamBlockAdapter
from numerique_gouv.models import (
    HubPages,
    NumeriqueBlogEntryPage,
    NumeriqueBlogIndexPage,
    NumeriqueEventPage,
    NumeriqueEventsIndexPage,
)
from numerique_gouv.tests.base import NumeriqueTestCase

legacy_header_migration = importlib.import_module("numerique_gouv.migrations.0101_legacy_header_to_hero")
wide_hero_migration = importlib.import_module("numerique_gouv.migrations.0102_entry_pages_wide_hero")
legacy_entry_header_migration = importlib.import_module("numerique_gouv.migrations.0104_entry_pages_legacy_header")


def old_hero(image=None, **kwargs):
    value = dict(kwargs)
    if image:
        value["header_image"] = {"image": image.id, "alt_text": "", "decorative": True}
    return [{"type": "old_hero", "value": value}]


def wide_hero(image, title, **kwargs):
    """A "vertical header" as created by the 0102 migration."""
    return wide_hero_migration.wide_hero_from_old_hero(old_hero(image, **kwargs), title)


def legacy_hero(image):
    """The former header of the entry pages, as created by the 0104 migration."""
    return legacy_entry_header_migration.legacy_header_from_wide_hero(wide_hero(image, "Titre"), "Titre")


class HeroHeaderTestCase(NumeriqueTestCase):
    def setUp(self):
        super().setUp()
        Image = get_image_model()
        self.hero_image = Image.objects.create(title="Hero", file=get_test_image_file(filename="hero.png"))
        self.legacy_image = Image.objects.create(title="Legacy", file=get_test_image_file(filename="legacy.png"))
        self.blog_index = self.add_page(self.home, NumeriqueBlogIndexPage, title="Actualités", slug="actualites")

    def add_post(self, **kwargs):
        return self.add_page(self.blog_index, NumeriqueBlogEntryPage, title="Article", slug="article", **kwargs)

    def assertTitleInHero(self, response, in_hero):
        """The page has a single <h1>, inside the hero banner or below the breadcrumb."""
        html = response.content.decode()
        self.assertEqual(html.count("<h1"), 1)
        self.assertEqual(html.index("<h1") < html.index("fr-breadcrumb"), in_hero)

    def add_event(self, **kwargs):
        events_index = self.add_page(self.home, NumeriqueEventsIndexPage, title="Événements", slug="evenements")
        return self.add_page(
            events_index,
            NumeriqueEventPage,
            title="Événement",
            event_date_start=timezone.now(),
            event_date_end=timezone.now(),
            **kwargs,
        )

    def assertLegacyHeaderAboveTheTitle(self, response, image):
        """The former header image is below the breadcrumb, right above the page <h1>."""
        html = response.content.decode()
        image_url = image.get_rendition("width-450").url
        self.assertNotContains(response, "cmsfr-hero")
        self.assertTitleInHero(response, in_hero=False)
        self.assertLess(html.index("fr-breadcrumb"), html.index(image_url))
        self.assertLess(html.index(image_url), html.index("<h1"))

    def test_blog_entry_displays_the_old_hero_banner(self):
        post = self.add_post(hero=old_hero(self.hero_image))

        response = self.client.get(post.url)

        self.assertEqual(post.cover.id, self.hero_image.id)
        self.assertContains(response, "cmsfr-hero")
        self.assertContains(response, self.hero_image.get_rendition("fill-1200x350").url)

    def test_blog_entry_ignores_the_legacy_header_image(self):
        post = self.add_post(hero=old_hero(self.hero_image), header_image=self.legacy_image)

        response = self.client.get(post.url)

        self.assertContains(response, self.hero_image.get_rendition("fill-1200x350").url)
        self.assertNotContains(response, "legacy")

    def test_blog_entry_title_follows_the_old_hero_checkbox(self):
        post = self.add_post(hero=old_hero(self.hero_image, header_with_title=False))
        self.assertTitleInHero(self.client.get(post.url), in_hero=False)

        post.hero = old_hero(self.hero_image, header_with_title=True)
        post.save()
        self.assertTitleInHero(self.client.get(post.url), in_hero=True)

    def test_blog_entry_without_hero_shows_the_title(self):
        post = self.add_post()

        response = self.client.get(post.url)

        self.assertNotContains(response, "cmsfr-hero")
        self.assertTitleInHero(response, in_hero=False)

    def test_blog_entry_renders_other_hero_types_at_the_top(self):
        post = self.add_post(
            hero=[
                {
                    "type": "hero_text_image",
                    "value": {
                        "text_content": {"title": "Titre du hero"},
                        "image": {"image": self.hero_image.id, "alt_text": "", "decorative": True},
                    },
                }
            ]
        )

        response = self.client.get(post.url)

        html = response.content.decode()
        self.assertContains(response, "cmsfr-hero-media")
        self.assertLess(html.index("cmsfr-hero-media"), html.index("fr-breadcrumb"))

    def test_blog_entry_displays_the_legacy_header_above_the_title(self):
        post = self.add_post(hero=legacy_hero(self.hero_image))

        self.assertTrue(post.has_legacy_header)
        self.assertTrue(post.show_title)
        self.assertEqual(post.cover.id, self.hero_image.id)
        self.assertLegacyHeaderAboveTheTitle(self.client.get(post.url), self.hero_image)

    def test_blog_entry_with_the_legacy_header_can_be_saved(self):
        post = self.add_post(hero=legacy_hero(self.hero_image))
        post.title = "Article modifié"

        post.full_clean()
        post.save_revision().publish()

        post.refresh_from_db()
        self.assertTrue(post.has_legacy_header)

    def test_blog_entry_renders_the_vertical_header_like_sites_conformes(self):
        post = self.add_post(hero=wide_hero(self.hero_image, "Article"))

        response = self.client.get(post.url)

        html = response.content.decode()
        self.assertFalse(post.has_legacy_header)
        self.assertLess(html.index("fr-content-media--sm"), html.index("fr-breadcrumb"))
        self.assertTitleInHero(response, in_hero=True)

    def test_event_entry_displays_the_old_hero_banner(self):
        event = self.add_event(hero=old_hero(self.hero_image, header_with_title=True))

        response = self.client.get(event.url)

        self.assertContains(response, self.hero_image.get_rendition("fill-1200x350").url)
        self.assertTitleInHero(response, in_hero=True)

    def test_event_entry_displays_the_legacy_header_above_the_title(self):
        event = self.add_event(hero=legacy_hero(self.hero_image))

        self.assertEqual(event.cover.id, self.hero_image.id)
        self.assertLegacyHeaderAboveTheTitle(self.client.get(event.url), self.hero_image)

    def test_legacy_header_is_not_offered_in_the_admin_menu(self):
        for model in [NumeriqueBlogEntryPage, NumeriqueEventPage]:
            with self.subTest(model=model.__name__):
                stream_block = model._meta.get_field("hero").stream_block
                _name, _groups, _states, meta = NumeriqueStreamBlockAdapter().js_args(stream_block)
                self.assertIn("legacy_entry_header", stream_block.child_blocks)
                self.assertEqual(meta["hiddenBlocks"], ["legacy_entry_header"])
                # The block stays out of the migrations
                _name, _path, args, _kwargs = model._meta.get_field("hero").deconstruct()
                self.assertNotIn("legacy_entry_header", [name for name, _block in args[0]])

    def test_preview_image_falls_back_on_the_hero_image(self):
        post = self.add_post(hero=old_hero(self.hero_image), header_image=self.legacy_image)

        self.assertEqual(post.get_preview_image.id, self.hero_image.id)

    def test_hub_page_heading_and_cards_use_the_hero(self):
        post = self.add_post(hero=old_hero(self.hero_image))
        post.page_tags.add(self.tag_ia)
        post.save()
        hub = self.add_page(
            self.home,
            HubPages,
            title="Hub",
            slug="hub",
            display_actualites=True,
            content_source="page_tag",
            page_tag=self.tag_ia,
            hero=old_hero(self.legacy_image, header_with_title=True, header_color_class="grey"),
        )

        response = self.client.get(hub.url)

        self.assertContains(response, self.legacy_image.get_rendition("fill-1200x350").url)
        self.assertContains(response, self.hero_image.file.url)
        self.assertTitleInHero(response, in_hero=True)


class LegacyHeaderMigrationTestCase(NumeriqueTestCase):
    def setUp(self):
        super().setUp()
        self.image = get_image_model().objects.create(title="Image", file=get_test_image_file())
        self.blog_index = self.add_page(self.home, NumeriqueBlogIndexPage, title="Actualités", slug="actualites")

    def migrate(self):
        legacy_header_migration.migrate_legacy_header_to_hero(apps, None)

    def test_legacy_header_is_copied_into_the_hero(self):
        post = self.add_page(
            self.blog_index,
            NumeriqueBlogEntryPage,
            title="Article",
            header_image=self.image,
            header_with_title=True,
            header_color_class="grey",
        )

        self.migrate()

        post.refresh_from_db()
        self.assertEqual(post.hero[0].block_type, "old_hero")
        self.assertEqual(post.cover.id, self.image.id)
        self.assertTrue(post.hero[0].value["header_with_title"])
        self.assertEqual(post.hero[0].value["header_color_class"], "grey")

    def test_unpublished_draft_is_migrated_too(self):
        post = self.add_page(self.blog_index, NumeriqueBlogEntryPage, title="Article", live=False)
        post.header_image = self.image
        post.save_revision()

        self.migrate()

        post.refresh_from_db()
        hero = json.loads(post.latest_revision.content["hero"])
        self.assertEqual(hero[0]["type"], "old_hero")
        self.assertEqual(hero[0]["value"]["header_image"]["image"], self.image.id)

    def test_existing_hero_is_left_unchanged(self):
        other_image = get_image_model().objects.create(title="Autre", file=get_test_image_file())
        post = self.add_page(
            self.blog_index,
            NumeriqueBlogEntryPage,
            title="Article",
            header_image=self.image,
            hero=old_hero(other_image),
        )

        self.migrate()

        post.refresh_from_db()
        self.assertEqual(post.cover.id, other_image.id)

    def test_page_without_legacy_header_is_left_unchanged(self):
        post = self.add_page(self.blog_index, NumeriqueBlogEntryPage, title="Article")

        self.migrate()

        post.refresh_from_db()
        self.assertEqual(len(post.hero), 0)


class WideHeroMigrationTestCase(NumeriqueTestCase):
    def setUp(self):
        super().setUp()
        self.image = get_image_model().objects.create(title="Image", file=get_test_image_file())
        self.blog_index = self.add_page(self.home, NumeriqueBlogIndexPage, title="Actualités", slug="actualites")

    def migrate(self):
        wide_hero_migration.migrate_entry_pages_to_wide_hero(apps, None)

    def assertWideHero(self, page, title, subtitle=""):
        page.refresh_from_db()
        self.assertEqual(len(page.hero), 1)
        block = page.hero[0]
        self.assertEqual(block.block_type, "hero_text_wide_image")
        self.assertEqual(block.value["text_content"]["hero_title"], title)
        self.assertEqual(block.value["text_content"]["hero_subtitle"].source, subtitle)
        self.assertEqual(block.value["text_content"]["position"], "bottom")
        self.assertEqual(block.value["image"]["image_width"], "fr-content-media--sm")
        self.assertEqual(block.value["image"]["image_ratio"], "")
        self.assertEqual(block.value["layout"]["top_margin"], 0)
        self.assertEqual(block.value["layout"]["bottom_margin"], 0)
        self.assertEqual(page.cover.id, self.image.id)

    def test_blog_entry_old_hero_becomes_a_vertical_header(self):
        post = self.add_page(self.blog_index, NumeriqueBlogEntryPage, title="Article", hero=old_hero(self.image))

        self.migrate()

        self.assertWideHero(post, "Article")

    def test_event_entry_old_hero_becomes_a_vertical_header(self):
        events_index = self.add_page(self.home, NumeriqueEventsIndexPage, title="Événements", slug="evenements")
        event = self.add_page(
            events_index,
            NumeriqueEventPage,
            title="Événement",
            event_date_start=timezone.now(),
            event_date_end=timezone.now(),
            hero=old_hero(self.image, header_cta_text="<p>Mardi 17 novembre</p>"),
        )

        self.migrate()

        self.assertWideHero(event, "Événement", subtitle="<p>Mardi 17 novembre</p>")

    def test_unpublished_draft_is_migrated_too(self):
        post = self.add_page(self.blog_index, NumeriqueBlogEntryPage, title="Article", hero=old_hero(self.image))
        post.title = "Nouveau titre"
        post.save_revision()

        self.migrate()

        post.refresh_from_db()
        hero = json.loads(post.latest_revision.content["hero"])
        self.assertEqual(hero[0]["type"], "hero_text_wide_image")
        self.assertEqual(hero[0]["value"]["text_content"]["hero_title"], "Nouveau titre")
        self.assertEqual(hero[0]["value"]["image"]["image"]["image"], self.image.id)

    def test_other_heroes_are_left_unchanged(self):
        without_hero = self.add_page(self.blog_index, NumeriqueBlogEntryPage, title="Sans hero", slug="sans-hero")
        without_image = self.add_page(
            self.blog_index,
            NumeriqueBlogEntryPage,
            title="Sans image",
            slug="sans-image",
            hero=old_hero(header_color_class="grey"),
        )
        hub = self.add_page(
            self.home,
            HubPages,
            title="Hub",
            slug="hub",
            content_source="page_tag",
            page_tag=self.tag_ia,
            hero=old_hero(self.image),
        )

        self.migrate()

        without_hero.refresh_from_db()
        without_image.refresh_from_db()
        hub.refresh_from_db()
        self.assertEqual(len(without_hero.hero), 0)
        self.assertEqual(without_image.hero[0].block_type, "old_hero")
        self.assertEqual(hub.hero[0].block_type, "old_hero")


class LegacyEntryHeaderMigrationTestCase(NumeriqueTestCase):
    def setUp(self):
        super().setUp()
        self.image = get_image_model().objects.create(title="Image", file=get_test_image_file())
        self.blog_index = self.add_page(self.home, NumeriqueBlogIndexPage, title="Actualités", slug="actualites")

    def migrate(self):
        legacy_entry_header_migration.migrate_entry_pages_to_legacy_header(apps, None)

    def assertLegacyHeader(self, page):
        page.refresh_from_db()
        self.assertEqual([block.block_type for block in page.hero], ["legacy_entry_header"])
        self.assertEqual(page.cover.id, self.image.id)

    def test_blog_entry_vertical_header_becomes_the_legacy_header(self):
        post = self.add_page(
            self.blog_index, NumeriqueBlogEntryPage, title="Article", hero=wide_hero(self.image, "Article")
        )

        self.migrate()

        self.assertLegacyHeader(post)

    def test_event_entry_vertical_header_becomes_the_legacy_header(self):
        events_index = self.add_page(self.home, NumeriqueEventsIndexPage, title="Événements", slug="evenements")
        event = self.add_page(
            events_index,
            NumeriqueEventPage,
            title="Événement",
            event_date_start=timezone.now(),
            event_date_end=timezone.now(),
            hero=wide_hero(self.image, "Événement", header_cta_text="<p>Mardi 17 novembre</p>"),
        )

        self.migrate()

        self.assertLegacyHeader(event)

    def test_unpublished_draft_is_migrated_too(self):
        post = self.add_page(
            self.blog_index, NumeriqueBlogEntryPage, title="Article", hero=wide_hero(self.image, "Article")
        )
        post.hero = wide_hero(self.image, "Nouveau titre")
        post.title = "Nouveau titre"
        post.save_revision()

        self.migrate()

        post.refresh_from_db()
        hero = json.loads(post.latest_revision.content["hero"])
        self.assertEqual(hero[0]["type"], "legacy_entry_header")
        self.assertEqual(hero[0]["value"]["image"]["image"], self.image.id)
        self.assertEqual(post.latest_revision.as_object().hero[0].block_type, "legacy_entry_header")

    def test_other_heroes_are_left_unchanged(self):
        # A vertical header added by an editor keeps the Sites Conformes defaults (3 for the margins)
        edited = wide_hero(self.image, "Retitré")
        edited[0]["value"]["layout"]["top_margin"] = 3
        other_title = self.add_page(
            self.blog_index,
            NumeriqueBlogEntryPage,
            title="Autre titre",
            slug="autre-titre",
            hero=wide_hero(self.image, "Ancien titre"),
        )
        by_an_editor = self.add_page(
            self.blog_index, NumeriqueBlogEntryPage, title="Retitré", slug="retitre", hero=edited
        )
        with_old_hero = self.add_page(
            self.blog_index, NumeriqueBlogEntryPage, title="Ancien", slug="ancien", hero=old_hero(self.image)
        )
        hub = self.add_page(
            self.home,
            HubPages,
            title="Hub",
            slug="hub",
            content_source="page_tag",
            page_tag=self.tag_ia,
            hero=wide_hero(self.image, "Hub"),
        )

        self.migrate()

        for page, block_type in [
            (other_title, "hero_text_wide_image"),
            (by_an_editor, "hero_text_wide_image"),
            (with_old_hero, "old_hero"),
            (hub, "hero_text_wide_image"),
        ]:
            with self.subTest(page=page.title):
                page.refresh_from_db()
                self.assertEqual(page.hero[0].block_type, block_type)
