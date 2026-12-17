import json
import re
from datetime import timedelta
from html import unescape
from urllib.parse import parse_qs, urlsplit

from django.utils import timezone, translation
from sites_conformes.blog.models import Category, Person
from sites_conformes.core.models import Tag
from wagtail.images import get_image_model
from wagtail.images.tests.utils import get_test_image_file

from numerique_gouv.blocks import (
    CustomBlogRecentEntriesBlock,
    CustomEventsRecentEntriesBlocks,
    CustomFullWidthBackgroundBlock,
)
from numerique_gouv.models import (
    NumeriqueBlogEntryPage,
    NumeriqueBlogIndexPage,
    NumeriqueEventPage,
    NumeriqueEventsIndexPage,
    NumeriquePage,
)
from numerique_gouv.tests.base import NumeriqueTestCase


def text_block(text):
    return {"type": "text", "value": f"<p>{text}</p>"}


class CustomBlogRecentEntriesBlockTestCase(NumeriqueTestCase):
    def setUp(self):
        super().setUp()
        self.blog = self.add_page(self.home, NumeriqueBlogIndexPage, title="Actualités", slug="actualites")
        now = timezone.now()
        self.posts = []
        for i in range(4):
            post = self.add_page(
                self.blog,
                NumeriqueBlogEntryPage,
                title=f"Article {i}",
                slug=f"article-{i}",
                date=now - timedelta(days=i),
            )
            # Tag every other post
            if i % 2 == 0:
                post.page_tags.add(self.tag_ia)
                post.save()
            self.posts.append(post)

        self.block = CustomBlogRecentEntriesBlock()

    def get_value(self, **kwargs):
        return self.block.to_python({"blog": self.blog.id, **kwargs})

    def test_posts_are_ordered_by_date_desc_and_limited(self):
        value = self.get_value(entries_count=2)
        self.assertEqual(list(value.posts()), [self.posts[0], self.posts[1]])

    def test_posts_filtered_by_page_tag(self):
        value = self.get_value(entries_count=3, page_tag_filter=self.tag_ia.id)
        self.assertEqual(list(value.posts()), [self.posts[0], self.posts[2]])

    def test_category_tag_author_and_source_filters_are_ignored(self):
        # NumeriqueBlogEntryPage has no categories, tags nor authors
        category = Category.objects.create(name="Annonces", slug="annonces")
        tag = Tag.objects.create(name="cloud", slug="cloud")
        alice = Person.objects.create(name="Alice", role="Rédactrice", organization=self.dinum)

        value = self.get_value(
            entries_count=2,
            category_filter=category.id,
            tag_filter=tag.id,
            author_filter=alice.id,
            source_filter=self.dinum.id,
        )
        self.assertEqual(list(value.posts()), [self.posts[0], self.posts[1]])

    def test_admin_form_hides_category_tag_author_and_source_filters(self):
        # The admin only renders the blocks listed in form_layout
        hidden = ("category_filter", "tag_filter", "author_filter", "source_filter")
        expected = [name for name in self.block.child_blocks if name not in hidden]
        self.assertEqual(self.block.meta.form_layout.get_sorted_block_names(), expected)
        self.assertIn("page_tag_filter", self.block.meta.form_layout.get_sorted_block_names())

    def test_card_heading_follows_the_block_title(self):
        body = [
            {
                "type": "blog_recent_entries",
                "value": {"title": "Actualités", "heading_tag": "h3", "blog": self.blog.id},
            },
            {"type": "blog_recent_entries", "value": {"heading_tag": "h2", "blog": self.blog.id}},
        ]
        page = self.add_page(self.home, NumeriquePage, title="Titres", slug="titres", body=json.dumps(body))
        html = self.client.get(page.url).content.decode()

        # Below an h3 block title, the cards are h4; without block title, they take the block heading level
        self.assertEqual(html.count('<h4 class="fr-card__title">'), 3)
        self.assertEqual(html.count('<h2 class="fr-card__title">'), 3)

    def test_current_filters_include_page_tag(self):
        value = self.get_value(page_tag_filter=self.tag_ia.id)
        self.assertEqual(value.current_filters(), {"page_tag": "ia"})

    def test_current_filters_empty_without_filters(self):
        self.assertEqual(self.get_value().current_filters(), {})

    def test_author_and_source_filters_are_not_rendered(self):
        alice = Person.objects.create(name="Alice", role="Rédactrice", organization=self.dinum)
        self.posts[0].authors.add(alice)
        self.posts[0].save()

        body = [
            {
                "type": "blog_recent_entries",
                "value": {
                    "blog": self.blog.id,
                    "author_filter": alice.id,
                    "source_filter": self.dinum.id,
                    "show_filters": True,
                    "is_see_all_link_filtered": True,
                },
            }
        ]
        page = self.add_page(self.home, NumeriquePage, title="Filtres", slug="filtres", body=json.dumps(body))
        response = self.client.get(page.url)

        # No filter control, whatever the language
        for label in ("Filter by author", "Filter by source"):
            self.assertNotContains(response, label)
            with translation.override("fr"):
                self.assertNotContains(response, translation.gettext(label))

        # No link carries an author or source query key, whatever the parameter order
        for href in re.findall(r'href="([^"]*)"', response.content.decode()):
            query_keys = parse_qs(urlsplit(unescape(href)).query, keep_blank_values=True).keys()
            self.assertNotIn("author", query_keys, href)
            self.assertNotIn("source", query_keys, href)

    def assert_nested_author_and_source_filters_are_ignored(self, wrap):
        # Only the first post matches the filters: both posts must still be listed
        alice = Person.objects.create(name="Alice", role="Rédactrice", organization=self.dinum)
        self.posts[0].authors.add(alice)
        self.posts[0].save()

        for slug, filters in (("auteur", {"author_filter": alice.id}), ("source", {"source_filter": self.dinum.id})):
            with self.subTest(filter=slug):
                value = {"blog": self.blog.id, "entries_count": 2, **filters}
                entries = {"type": "blog_recent_entries", "value": value}
                body = [wrap(entries)]
                page = self.add_page(self.home, NumeriquePage, title=slug, slug=slug, body=json.dumps(body))
                response = self.client.get(page.url)

                self.assertContains(response, "Article 0")
                self.assertContains(response, "Article 1")

    def test_author_and_source_filters_are_ignored_in_tabs(self):
        def wrap(entries):
            tab = {"type": "tabs", "value": {"title": "Onglet", "content": [entries]}}
            return {"type": "tabs", "value": [tab]}

        self.assert_nested_author_and_source_filters_are_ignored(wrap)

    def test_author_and_source_filters_are_ignored_in_stylized_column(self):
        self.assert_nested_author_and_source_filters_are_ignored(
            lambda entries: {"type": "stylized_column", "value": {"content": [entries]}}
        )


class CustomEventsRecentEntriesBlockTestCase(NumeriqueTestCase):
    def setUp(self):
        super().setUp()
        self.index = self.add_page(self.home, NumeriqueEventsIndexPage, title="Événements", slug="evenements")
        now = timezone.now()
        self.events = []
        # The latest published event takes place last
        for i in range(3):
            start = now + timedelta(days=10 - i)
            self.events.append(
                self.add_page(
                    self.index,
                    NumeriqueEventPage,
                    title=f"Événement {i}",
                    slug=f"evenement-{i}",
                    date=now - timedelta(days=i),
                    event_date_start=start,
                    event_date_end=start,
                )
            )
        self.block = CustomEventsRecentEntriesBlocks()

    def get_value(self, **kwargs):
        return self.block.to_python({"index_page": self.index.id, **kwargs})

    def test_events_are_ordered_by_start_date(self):
        value = self.get_value(entries_count=3)
        # The events index returns generic EventEntryPage instances: compare the ids
        self.assertEqual([e.id for e in value.posts()], [self.events[2].id, self.events[1].id, self.events[0].id])

    def test_admin_form_shows_every_child_block(self):
        # The admin only renders the blocks listed in form_layout
        self.assertCountEqual(self.block.meta.form_layout.get_sorted_block_names(), self.block.child_blocks.keys())

    def test_events_filtered_by_category(self):
        category = Category.objects.create(name="Webinaires", slug="webinaires")
        self.events[0].event_categories.add(category)
        self.events[0].save()

        value = self.get_value(entries_count=3, category_filter=category.id)
        self.assertEqual([e.id for e in value.posts()], [self.events[0].id])


class NumeriqueBlocksRenderingTestCase(NumeriqueTestCase):
    def setUp(self):
        super().setUp()
        self.blog = self.add_page(self.home, NumeriqueBlogIndexPage, title="Actualités", slug="actualites")
        self.post = self.add_page(self.blog, NumeriqueBlogEntryPage, title="Article mis en avant", slug="article")
        logo = get_image_model().objects.create(title="Logo", file=get_test_image_file())

        body = [
            {"type": "spacer", "value": {"marginTop": "1.5"}},
            {
                "type": "stylized_column",
                "value": {
                    "bg_color_class": "",
                    "border": True,
                    "center_content": True,
                    "content": [{"type": "text", "value": "<p>Contenu de la colonne stylisée</p>"}],
                },
            },
            {
                "type": "slider",
                "value": {
                    "title": "Titre du carrousel",
                    "title_heading_tag": "h2",
                    "title_heading_size": "h2",
                    "blocks": [{"type": "text", "value": "<p>Diapositive</p>"}],
                },
            },
            {
                "type": "blog_recent_entries",
                "value": {"title": "Dernières actualités", "blog": self.blog.id, "entries_count": 3},
            },
            {
                "type": "logo_wall",
                "value": {
                    "max_height": "3rem",
                    "logos": [
                        {
                            "image": {"image": logo.id, "alt_text": "Partenaire avec lien", "decorative": False},
                            "link": "https://example.com/",
                        },
                        {
                            "image": {"image": logo.id, "alt_text": "Partenaire sans lien", "decorative": False},
                            "link": "",
                        },
                    ],
                },
            },
        ]
        self.page = self.add_page(
            self.home, NumeriquePage, title="Page avec blocs", slug="page-avec-blocs", body=json.dumps(body)
        )

    def test_page_is_renderable(self):
        self.assertPageIsRenderable(self.page)

    def test_spacer_block(self):
        response = self.client.get(self.page.url)
        self.assertContains(response, "margin-top: 1.5rem;")

    def test_stylized_column_block(self):
        response = self.client.get(self.page.url)
        self.assertContains(response, "Contenu de la colonne stylisée")
        self.assertContains(response, "border: 1px solid var(--border-default-grey);")

    def test_slider_block(self):
        response = self.client.get(self.page.url)
        self.assertContains(response, "Titre du carrousel")
        self.assertContains(response, "Diapositive")

    def test_logo_wall_block(self):
        response = self.client.get(self.page.url)
        self.assertContains(response, 'style="--ng-logo-max-height: 3rem"')
        self.assertContains(response, 'alt="Partenaire avec lien"')
        self.assertContains(response, 'alt="Partenaire sans lien"')
        self.assertContains(response, '<a href="https://example.com/" target="_blank" rel="noopener noreferrer">')

    def test_blog_recent_entries_block(self):
        response = self.client.get(self.page.url)
        self.assertContains(response, "Dernières actualités")
        self.assertContains(response, "Article mis en avant")


class CustomFullWidthBackgroundBlockTestCase(NumeriqueTestCase):
    def render(self, content):
        block = CustomFullWidthBackgroundBlock()
        return block.render(block.to_python({"content": content}))

    def column(self, width, text):
        return {"type": "custom_ajustable_column", "value": {"width": width, "content": [text_block(text)]}}

    def test_consecutive_adjustable_columns_are_rendered_side_by_side(self):
        html = self.render(
            [text_block("Before"), self.column("8", "Left"), self.column("4", "Right"), text_block("After")]
        )
        # No raw StructBlock rendering ("width" / "content" labels)
        self.assertNotIn("<dt>", html)
        self.assertEqual(html.count("fr-grid-row fr-grid-row--gutters"), 1)
        row = html[html.index("fr-grid-row") :]
        self.assertLess(row.index("fr-col-lg-8"), row.index("Left"))
        self.assertLess(row.index("Left"), row.index("fr-col-lg-4"))
        self.assertLess(row.index("fr-col-lg-4"), row.index("Right"))
        self.assertLess(html.index("Before"), html.index("fr-grid-row"))
        self.assertLess(html.index("Right"), html.index("After"))

    def test_columns_separated_by_another_block_are_in_separate_rows(self):
        html = self.render([self.column("6", "A"), text_block("Between"), self.column("6", "B")])
        self.assertEqual(html.count("fr-grid-row fr-grid-row--gutters"), 2)
