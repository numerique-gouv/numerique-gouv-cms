from sites_conformes.core.abstract import SitesConformesBasePage
from sites_conformes.core.blocks import STREAMFIELD_COMMON_BLOCKS
from sites_conformes.core.blocks.core import HERO_STREAMFIELD_BLOCKS
from wagtail.fields import StreamField

from numerique_gouv.blocks import LEGACY_ENTRY_HEADER, NUMERIQUE_HERO_BLOCKS, STREAMFIELD_NUMERIQUE_BLOCKS


class HeroHeaderMixin:
    """
    Use the `hero` StreamField instead of the legacy `header_*` model fields,
    which are no longer editable in the admin since sites_conformes moved them into the hero.
    """

    @property
    def has_legacy_header(self):
        """
        True if the hero is the former header of the entry pages (legacy_entry_header):
        they display it below the breadcrumb, in the content column, above the title.
        """
        hero = getattr(self, "hero", None)
        return bool(hero) and hero[0].block_type == LEGACY_ENTRY_HEADER

    @property
    def show_title(self):
        # The former header is a mere image: the page displays its title below it
        if self.has_legacy_header:
            return True
        return super().show_title

    @property
    def get_preview_image(self):
        return self.preview_image or self.cover


class NumeriqueBasePage(HeroHeaderMixin, SitesConformesBasePage):
    # The Sites Conformes headers, plus the numerique.gouv.fr ones
    hero = StreamField(HERO_STREAMFIELD_BLOCKS + NUMERIQUE_HERO_BLOCKS, blank=True, use_json_field=True, max_num=1)
    body = StreamField(
        STREAMFIELD_COMMON_BLOCKS + STREAMFIELD_NUMERIQUE_BLOCKS,
        blank=True,
        use_json_field=True,
    )
