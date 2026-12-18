from django import forms
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _
from sites_conformes.core.blocks import (
    AdjustableColumnBlock,
    BackgroundColorChoiceBlock,
    BlogRecentEntriesBlock,
    ColumnBlock,
    EventsRecentEntriesBlock,
    FullWidthBackgroundBlock,
    FullWidthBlock,
    HorizontalCardBlock,
    ItemGridBlock,
    MultiColumnsBlock,
    MultiColumnsWithTitleBlock,
    RecentEntriesStructValue,
    VerticalCardBlock,
)
from sites_conformes.core.blocks.heros import HeroImageAndTextBlock
from sites_conformes.core.blocks.layout import TabBlock, TabsBlock
from sites_conformes.core.blocks.medias import CustomImageBlock
from sites_conformes.core.constants import HEADING_CHOICES, LIMITED_RICHTEXTFIELD_FEATURES
from wagtail import blocks
from wagtail.admin.telepath import register
from wagtail.blocks import BlockGroup
from wagtail.blocks.stream_block import StreamBlockAdapter
from wagtail.images.blocks import ImageChooserBlock
from wagtail.snippets.blocks import SnippetChooserBlock

from numerique_gouv.constants import HEADING_SIZE_CHOICES


class ThreeCardsBlock(blocks.StructBlock):
    # Bloc avec trois cartes, une principale à gauche et deux secondaires à droite
    main_image = ImageChooserBlock(required=True, label=_("Main card image"))
    main_title = blocks.TextBlock(required=True, label=_("Main card title"))
    main_text = blocks.RichTextBlock(required=True, label=_("Main card text"))
    main_page_link = blocks.PageChooserBlock(
        required=False, help_text=_("Link to a page"), label=_("Main card page link")
    )
    main_url_link = blocks.URLBlock(
        required=False, help_text=_("Link to an external URL"), label=_("Main card URL link")
    )

    top_right_image = ImageChooserBlock(required=False, label=_("Top right card image"))
    top_right_title = blocks.TextBlock(required=False, label=_("Top right card title"))
    top_right_text = blocks.RichTextBlock(required=True, label=_("Top right card text"))
    top_right_button_label = blocks.TextBlock(required=False, label=_("Top right card button label"))
    top_right_page_link = blocks.PageChooserBlock(
        required=False, help_text=_("Link to a page"), label=_("Top right card page link")
    )
    top_right_url_link = blocks.URLBlock(
        required=False, help_text=_("Link to an external URL"), label=_("Top right card URL link")
    )

    bottom_right_image = ImageChooserBlock(required=False, label=_("Bottom right card image"))
    bottom_right_title = blocks.TextBlock(required=False, label=_("Bottom right card title"))
    bottom_right_text = blocks.RichTextBlock(required=True, label=_("Bottom right card text"))
    bottom_right_button_label = blocks.TextBlock(required=False, label=_("Bottom right card button label"))
    bottom_right_page_link = blocks.PageChooserBlock(
        required=False, help_text=_("Link to a page"), label=_("Bottom right card page link")
    )
    bottom_right_url_link = blocks.URLBlock(
        required=False, help_text=_("Link to an external URL"), label=_("Bottom right card URL link")
    )

    class Meta:
        template = "numerique_gouv/blocks/three_cards.html"
        icon = "image"
        label = "Headline cards"


# Card descriptions also accept bulleted lists (displayed with check marks, see numerique_gouv.sass)
CARD_DESCRIPTION_FEATURES = [*LIMITED_RICHTEXTFIELD_FEATURES, "ul"]


class NumeriqueVerticalCardBlock(VerticalCardBlock):
    description = blocks.RichTextBlock(label=_("Content"), features=CARD_DESCRIPTION_FEATURES, required=False)


class NumeriqueHorizontalCardBlock(HorizontalCardBlock):
    description = blocks.RichTextBlock(label=_("Content"), features=CARD_DESCRIPTION_FEATURES, required=False)


class HighlightCards(blocks.StructBlock):
    main_card = NumeriqueHorizontalCardBlock(required=True, label=_("Main card"), group=_("DSFR components"))
    secondary_card = NumeriqueVerticalCardBlock(required=True, label=_("Secondary card"), group=_("DSFR components"))
    tertiary_card = NumeriqueVerticalCardBlock(required=True, label=_("Tertiary card"), group=_("DSFR components"))

    class Meta:
        template = "numerique_gouv/blocks/highlight_cards.html"
        icon = "image"
        label = "highlight cards"


class VerticalHighlightCards(blocks.StructBlock):
    main_card = NumeriqueVerticalCardBlock(required=True, label=_("Main card"), group=_("DSFR components"))
    secondary_card = NumeriqueVerticalCardBlock(required=True, label=_("Secondary card"), group=_("DSFR components"))
    tertiary_card = NumeriqueVerticalCardBlock(required=True, label=_("Tertiary card"), group=_("DSFR components"))

    class Meta:
        template = "numerique_gouv/blocks/vertical_highlight_cards.html"
        icon = "image"
        label = "highlight cards"


class NumericDirectionCardBlock(blocks.StructBlock):
    image = ImageChooserBlock(required=True, label=_("Image"))
    alt = blocks.CharBlock(required=True, label=_("Alt text"))
    text = blocks.RichTextBlock(required=True, label=_("Text"))
    main_link = blocks.PageChooserBlock(required=True, label=_("Main link"))
    secondary_link = blocks.URLBlock(required=False, help_text=_("Link to an external URL"), label=_("Secondary link"))

    class Meta:
        template = "numerique_gouv/blocks/numeric_direction_card.html"
        icon = "tablet-alt"
        label = "Numeric direction card"


class CustomTitleBlock(blocks.StructBlock):
    title = blocks.CharBlock(required=False, label=_("Title"))
    heading_tag = blocks.ChoiceBlock(
        required=False,
        label=_("Heading level"),
        choices=HEADING_CHOICES,
        default="h3",
        help_text=_("Adapt to the page layout. Defaults to heading 3."),
    )
    heading_size = blocks.ChoiceBlock(
        required=False,
        label=_("Heading size level"),
        choices=HEADING_SIZE_CHOICES,
        default="h3",
        help_text=_("Defaults to heading 3."),
    )
    title_color_class = BackgroundColorChoiceBlock(
        label=_("Title color"),
        required=False,
        help_text=_("Uses the French Design System colors"),
    )

    class Meta:
        template = "numerique_gouv/blocks/title.html"
        icon = "title"
        label = "Title"


class CustomRecentEntriesStructValue(RecentEntriesStructValue):
    def posts(self):
        index_page = self.get("index_page")
        is_blog = not index_page

        if is_blog:
            index_page = self.get("blog")
            if not index_page:
                # The chosen calendar or blog no longer exists (or is not of the expected type)
                return []
            # NumeriqueBlogIndexPage.posts is not ordered: show the latest posts first
            posts = index_page.posts.order_by("-date")
        else:
            # Keep the events index ordering (upcoming events, by start date)
            posts = index_page.posts

        # NumeriqueBlogEntryPage has no categories, tags nor authors: these filters only apply to events
        if not is_blog:
            category_filter = self.get("category_filter")
            if category_filter:
                posts = posts.filter(event_categories=category_filter)

            tag_filter = self.get("tag_filter")
            if tag_filter:
                posts = posts.filter(tags=tag_filter)

            author_filter = self.get("author_filter")
            if author_filter:
                posts = posts.filter(authors=author_filter)

            source_filter = self.get("source_filter")
            if source_filter:
                posts = posts.filter(authors__organization=source_filter)

        page_tag_filter = self.get("page_tag_filter")
        if page_tag_filter:
            posts = posts.filter(page_tags=page_tag_filter)

        entries_count = self.get("entries_count")
        return posts[:entries_count]

    def current_filters(self) -> dict:
        filters = super().current_filters()

        page_tag_filter = self.get("page_tag_filter")
        if page_tag_filter:
            filters["page_tag"] = page_tag_filter.slug

        return filters


class CustomBlogRecentEntriesBlock(BlogRecentEntriesBlock):
    blog = blocks.PageChooserBlock(label=_("Blog"), page_type="numerique_gouv.NumeriqueBlogIndexPage")
    entries_count = blocks.IntegerBlock(
        label=_("Number of entries"), required=False, min_value=1, max_value=12, default=3
    )
    page_tag_filter = SnippetChooserBlock("numerique_gouv.PageTag", label=_("Filter by tag"), required=False)
    hide_description = blocks.BooleanBlock(label=_("Hide the card summaries"), required=False, default=False)

    class Meta:
        icon = "placeholder"
        template = "numerique_gouv/blocks/custom_blog_recent_entries.html"
        value_class = CustomRecentEntriesStructValue
        # Only the blocks listed here are displayed in the admin: the inherited layout misses page_tag_filter.
        # The order must match the current one (page_tag_filter last), or the StreamField definition changes.
        # category_filter, tag_filter, author_filter and source_filter are hidden:
        # NumeriqueBlogEntryPage has no categories, tags nor authors.
        form_layout = BlockGroup(
            children=[
                "title",
                "heading_tag",
                "blog",
                "entries_count",
                "show_filters",
                BlockGroup(children=["see_all_button_text", "is_see_all_link_filtered"], heading=_("Block buttons")),
                "page_tag_filter",
                "hide_description",
            ],
        )


class CustomEventsRecentEntriesBlocks(EventsRecentEntriesBlock):
    # The stock calendar type, which also accepts NumeriqueEventsIndexPage (a subclass):
    # blocks nested in columns used to point to stock calendars
    index_page = blocks.PageChooserBlock(label=_("Event calendar"), page_type="sites_conformes_events.EventsIndexPage")
    hide_description = blocks.BooleanBlock(label=_("Hide the card summaries"), required=False, default=False)

    class Meta:
        template = "numerique_gouv/blocks/events_recent_entries.html"
        icon = "date"
        label = "Events recent entries"
        value_class = CustomRecentEntriesStructValue
        # The inherited layout lists the displayed blocks: hide_description is added to it
        form_layout = BlockGroup(
            children=[
                "title",
                "heading_tag",
                "index_page",
                "entries_count",
                "category_filter",
                "tag_filter",
                "author_filter",
                "source_filter",
                "show_filters",
                BlockGroup(children=["see_all_button_text", "is_see_all_link_filtered"], heading=_("Block button")),
                "hide_description",
            ],
        )


class LogoBlock(blocks.StructBlock):
    # The alt text is usually the name of the organization
    image = CustomImageBlock(label=_("Image"))
    link = blocks.URLBlock(label=_("Link"), required=False)

    class Meta:
        icon = "image"
        label = _("Logo")


LOGO_MAX_HEIGHT_CHOICES = [
    ("3rem", _("Small")),
    ("4.5rem", _("Medium")),
    ("6rem", _("Large")),
]


class LogoWallBlock(blocks.StructBlock):
    """
    Logos of partners or operators, displayed in centered rows. Each logo keeps its intrinsic size
    (the width and height of its SVG), scaled down only beyond the maximum height.
    """

    max_height = blocks.ChoiceBlock(label=_("Maximum height"), choices=LOGO_MAX_HEIGHT_CHOICES, default="4.5rem")
    logos = blocks.ListBlock(LogoBlock(), label=_("Logos"))

    class Meta:
        template = "numerique_gouv/blocks/logo_wall.html"
        icon = "image"
        label = _("Logo wall")


class HeroImageTextLogosBlock(HeroImageAndTextBlock):
    """
    Header with text, buttons and an image, followed (on the same background) by a separator line
    and a row with a short text and logos, e.g. the products operated by the organization.
    """

    logos_text = blocks.RichTextBlock(
        label=_("Text next to the logos"), features=["bold", "italic", "link"], required=False
    )
    logos = blocks.ListBlock(LogoBlock(), label=_("Logos"), min_num=0, default=[])

    class Meta:
        icon = "minus"
        template = "numerique_gouv/heros/hero_image_text_logos.html"
        form_classname = "struct-block cmsfr-hero-image-text-block"


NUMERIQUE_HERO_BLOCKS = [
    ("hero_text_image_logos", HeroImageTextLogosBlock(label=_("Header with an image, text and logos"))),
]


class CustomColumnBlock(ColumnBlock):
    card = NumeriqueVerticalCardBlock(label=_("Vertical card"), group=_("DSFR components"))
    title = CustomTitleBlock(label=_("Title"), group=_("Numerique components"))
    html = blocks.RawHTMLBlock(
        required=False,
        help_text=_("Warning: Use HTML block with caution. Malicious code can compromise the security of the site."),
        group=_("Expert syntax"),
    )
    numeric_direction_card = NumericDirectionCardBlock(
        required=False, label=_("Numeric direction card"), group=_("Numerique components")
    )
    horizontal_card = NumeriqueHorizontalCardBlock(label=_("Horizontal card"), group=_("DSFR components"))
    item_grid = ItemGridBlock(label=_("Item grid"), group=_("Page structure"))
    # Overrides the stock block, which cannot list NumeriqueBlogEntryPage posts
    blog_recent_entries = CustomBlogRecentEntriesBlock(label=_("Blog recent entries"), group=_("Website structure"))
    # Overrides the stock block, so that events are displayed with the same cards as the blog posts
    events_recent_entries = CustomEventsRecentEntriesBlocks(
        label=_("Event calendar recent entries"), group=_("Website structure")
    )
    logo_wall = LogoWallBlock(label=_("Logo wall"), group=_("Numerique components"))


class CustomTabBlock(TabBlock):
    content = CustomColumnBlock(label=_("Content"))


class CustomTabsBlock(TabsBlock):
    tabs = CustomTabBlock(label=_("Tab"), min_num=1, max_num=15)


class CustomAdjustableColumnBlock(AdjustableColumnBlock):
    content = CustomColumnBlock(label=_("Column content"))

    class Meta:
        icon = "order-down"
        # Used when the column is rendered on its own (e.g. in a full width background);
        # the multi columns template renders the column content itself
        template = "numerique_gouv/blocks/adjustable_column.html"


class StylizedColumn(blocks.StructBlock):
    bg_color_class = BackgroundColorChoiceBlock(
        label=_("Background color"),
        required=False,
        help_text=_("Uses the French Design System colors"),
    )
    border = blocks.BooleanBlock(required=False, label=_("Border"))
    center_content = blocks.BooleanBlock(required=False, label=_("Center content"))
    content = CustomColumnBlock(label=_("Content"))

    class Meta:
        template = "numerique_gouv/blocks/stylized_column.html"
        icon = "dots-horizontal"
        label = "Stylized column"


class CustomMultiColumnsBlock(MultiColumnsBlock):
    card = NumeriqueVerticalCardBlock(label=_("Vertical card"), group=_("DSFR components"))
    html = blocks.RawHTMLBlock(
        required=False,
        help_text=_("Warning: Use HTML block with caution. Malicious code can compromise the security of the site."),
        group=_("Expert syntax"),
    )
    numeric_direction_card = NumericDirectionCardBlock(
        required=False, label=_("Numeric direction card"), group=_("Numerique components")
    )
    column = CustomAdjustableColumnBlock(
        required=False, label=_("Custom adjustable column"), group=_("Page structure")
    )
    horizontal_card = NumeriqueHorizontalCardBlock(label=_("Horizontal card"), group=_("DSFR components"))
    stylized_column = StylizedColumn(label=_("Stylized column"), group=_("Numerique components"))
    blog_recent_entries = CustomBlogRecentEntriesBlock(label=_("Blog recent entries"), group=_("Website structure"))


class CustomMultiColumnsWithTitleBlock(MultiColumnsWithTitleBlock):
    columns = CustomMultiColumnsBlock(label=_("Columns"), group=_("Page structure"))

    class Meta:
        icon = "dots-horizontal"


class SpacerBlock(blocks.StructBlock):
    marginTop = blocks.DecimalBlock(required=False, label=_("Margin"), help_text=_("In rem"))

    class Meta:
        template = "numerique_gouv/blocks/spacer.html"
        icon = "dots-horizontal"
        label = "Spacer"


class CustomItemGridBlock(ItemGridBlock):
    numbers_items_to_display = blocks.IntegerBlock(label=_("Numbers items to display"), default=99, min_value=1)
    items = CustomColumnBlock(label=_("Items"))

    class Meta:
        # Adds a "Voir plus" button when there are more items than numbers_items_to_display
        template = "numerique_gouv/blocks/item_grid.html"


class Slider(blocks.StructBlock):
    title = blocks.CharBlock(required=False, label=_("Title"))
    title_heading_tag = blocks.ChoiceBlock(
        required=False,
        label=_("Title heading level"),
        choices=HEADING_CHOICES,
        default="h2",
        help_text=_("Adapt to the page layout. Defaults to heading 2."),
    )
    title_heading_size = blocks.ChoiceBlock(
        required=False,
        label=_("Title heading size level"),
        choices=HEADING_SIZE_CHOICES,
        default="h2",
        help_text=_("Defaults to heading 2."),
    )
    blocks = CustomColumnBlock(label=_("Slider blocks"))

    class Meta:
        template = "numerique_gouv/blocks/slider.html"
        icon = "image"
        label = "Slider"


class CustomFullWidthBlock(FullWidthBlock):
    card = NumeriqueHorizontalCardBlock(label=_("Horizontal card"), group=_("DSFR components"))
    html = blocks.RawHTMLBlock(
        required=False,
        help_text=_("Warning: Use HTML block with caution. Malicious code can compromise the security of the site."),
        group=_("Expert syntax"),
    )
    numeric_direction_card = NumericDirectionCardBlock(
        required=False, label=_("Numeric direction card"), group=_("Numerique components")
    )
    custom_ajustable_column = CustomAdjustableColumnBlock(
        required=False, label=_("Custom adjustable column"), group=_("Page structure")
    )
    horizontal_card = NumeriqueHorizontalCardBlock(label=_("Horizontal card"), group=_("DSFR components"))
    multicolumns = CustomMultiColumnsWithTitleBlock(
        required=False, label=_("Multi columns"), group=_("Page structure")
    )
    stylized_column = StylizedColumn(label=_("Stylized column"), group=_("Numerique components"))
    spacer = SpacerBlock(label=_("Spacer"), group=_("Page structure"))
    custom_item_grid = CustomItemGridBlock(label=_("Item grid"), group=_("Page structure"))
    blog_recent_entries = CustomBlogRecentEntriesBlock(label=_("Blog recent entries"), group=_("Website structure"))
    slider = Slider(label=_("Slider"), group=_("Numerique components"))
    logo_wall = LogoWallBlock(label=_("Logo wall"), group=_("Numerique components"))
    tabs = CustomTabsBlock(label=_("Tabs"), group=_("DSFR components"))
    vertical_highlight_cards = VerticalHighlightCards(
        label=_("Vertical Highlight cards"), group=_("Numerique components")
    )


class CustomFullWidthBackgroundBlock(FullWidthBackgroundBlock):
    content = CustomFullWidthBlock(label=_("Content"))

    class Meta:
        # Puts consecutive adjustable columns side by side in a single grid row
        template = "numerique_gouv/blocks/full_width_background.html"

    def get_context(self, value, parent_context=None):
        context = super().get_context(value, parent_context=parent_context)
        # Groups the content into segments: runs of adjustable columns, and runs of other blocks
        segments = []
        for child in value["content"]:
            kind = "columns" if child.block_type == "custom_ajustable_column" else "blocks"
            if segments and kind in segments[-1]:
                segments[-1][kind].append(child)
            else:
                segments.append({kind: [child]})
        context["segments"] = segments
        return context


STREAMFIELD_NUMERIQUE_BLOCKS = [
    ("three_cards", ThreeCardsBlock(label=_("Headline cards"), group=_("Numerique components"))),
    ("multicolumns", CustomMultiColumnsWithTitleBlock(label=_("Multi columns"), group=_("Page structure"))),
    (
        "numeric_direction_card",
        NumericDirectionCardBlock(label=_("Numeric direction card"), group=_("Numerique components")),
    ),
    (
        "fullwidthbackground",
        CustomFullWidthBackgroundBlock(label=_("Full width background"), group=_("Page structure")),
    ),
    (
        "blog_recent_entries",
        CustomBlogRecentEntriesBlock(label=_("Blog recent entries"), group=_("Website structure")),
    ),
    ("spacer", SpacerBlock(label=_("Spacer"), group=_("Page structure"))),
    ("stylized_column", StylizedColumn(label=_("Stylized column"), group=_("Numerique components"))),
    ("highlight_cards", HighlightCards(label=_("Highlight cards"), group=_("Numerique components"))),
    (
        "vertical_highlight_cards",
        VerticalHighlightCards(label=_("Vertical Highlight cards"), group=_("Numerique components")),
    ),
    (
        "events_recent_entries",
        CustomEventsRecentEntriesBlocks(label=_("custom Events recent entries"), group=_("Website structure")),
    ),
    ("item_grid", CustomItemGridBlock(label=_("Item grid"), group=_("Page structure"))),
    ("slider", Slider(label=_("Slider"), group=_("Numerique components"))),
    ("logo_wall", LogoWallBlock(label=_("Logo wall"), group=_("Numerique components"))),
    ("tabs", CustomTabsBlock(label=_("Tabs"), group=_("DSFR components"))),
]


class LegacyEntryHeaderBlock(blocks.StructBlock):
    """
    Former header of the blog and event entry pages: their header image, displayed above the title.
    Kept for the existing pages only: hidden from the admin "+" menu (see numerique_gouv/apps.py).
    """

    image = CustomImageBlock(label=_("Image"))

    class Meta:
        icon = "image"
        template = "numerique_gouv/blocks/legacy_entry_header.html"


LEGACY_ENTRY_HEADER = "legacy_entry_header"
LEGACY_ENTRY_HEADER_BLOCKS = [(LEGACY_ENTRY_HEADER, LegacyEntryHeaderBlock(label=_("Former numerique.gouv header")))]


class NumeriqueStreamBlock(blocks.StreamBlock):
    """
    StreamBlock whose `hidden_blocks` are not offered in the admin "+" menu.
    Existing blocks of these types are still displayed and editable.
    """

    class Meta:
        hidden_blocks = ()


class NumeriqueStreamBlockAdapter(StreamBlockAdapter):
    js_constructor = "numerique_gouv.blocks.StreamBlock"

    def js_args(self, block):
        name, grouped_child_blocks, initial_child_states, meta = super().js_args(block)
        meta["hiddenBlocks"] = list(block.meta.hidden_blocks)
        return [name, grouped_child_blocks, initial_child_states, meta]

    @cached_property
    def media(self):
        return super().media + forms.Media(js=["numerique_gouv/js/stream-block.js"])


register(NumeriqueStreamBlockAdapter(), NumeriqueStreamBlock)
