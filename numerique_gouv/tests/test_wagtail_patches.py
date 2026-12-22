import json

from django.urls import reverse
from sites_conformes.core.blocks.medias import CustomImageBlock
from wagtail.images.blocks import ImageBlockComparison
from wagtail.rich_text import RichText

from numerique_gouv.models import NumeriquePage
from numerique_gouv.tests.base import NumeriqueTestCase


class ImageBlockComparisonPatchTestCase(NumeriqueTestCase):
    def test_htmlvalue_of_empty_image(self):
        block = CustomImageBlock(required=False)
        comparison = ImageBlockComparison(block, True, True, None, None)
        # Must not raise
        self.assertIn("<dl>", comparison.htmlvalue(None))

    def test_revisions_compare_with_card_without_image(self):
        body = [
            {
                "type": "tabs",
                "value": [
                    {
                        "type": "tabs",
                        "value": {
                            "title": "Onglet",
                            "content": [{"type": "horizontal_card", "value": {"title": "Carte sans image"}}],
                        },
                    }
                ],
            },
            {"type": "paragraph", "value": "<p>Avant</p>"},
        ]
        page = self.add_page(self.home, NumeriquePage, title="Avant", slug="onglets", body=json.dumps(body))
        revision_a = page.save_revision()
        # Only the paragraph changes: the unchanged tabs block is displayed with htmlvalue()
        page.body[1].value = RichText("<p>Après</p>")
        revision_b = page.save_revision()

        self.client.force_login(self.admin)
        url = reverse("wagtailadmin_pages:revisions_compare", args=(page.id, revision_a.id, revision_b.id))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
