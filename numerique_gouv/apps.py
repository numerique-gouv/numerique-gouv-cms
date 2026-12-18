from django.apps import AppConfig


class NumeriqueGouvConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "numerique_gouv"

    def ready(self):
        from sites_conformes.blog.models import BlogIndexPage
        from sites_conformes.events.models import EventEntryPage, EventsIndexPage

        from numerique_gouv.blocks import LEGACY_ENTRY_HEADER, LEGACY_ENTRY_HEADER_BLOCKS, STREAMFIELD_NUMERIQUE_BLOCKS
        from numerique_gouv.models import NumeriqueBlogEntryPage
        from numerique_gouv.services.streamfield import extend_stream_field
        from numerique_gouv.services.wagtail_patches import patch_image_block_comparison

        patch_image_block_comparison()

        # Make the numerique.gouv.fr blocks available in the blog and events pages (body from Sites Conformes)
        for model in [BlogIndexPage, NumeriqueBlogEntryPage, EventsIndexPage, EventEntryPage]:
            extend_stream_field(model, "body", STREAMFIELD_NUMERIQUE_BLOCKS)

        # The former header of the entry pages, kept for the existing pages but not offered for new ones
        for model in [NumeriqueBlogEntryPage, EventEntryPage]:
            extend_stream_field(model, "hero", LEGACY_ENTRY_HEADER_BLOCKS, hidden_blocks=[LEGACY_ENTRY_HEADER])
