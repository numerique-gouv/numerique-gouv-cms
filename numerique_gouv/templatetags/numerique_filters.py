from decimal import Decimal
from urllib.parse import urlparse

from django import template
from sites_conformes.core.templatetags.wagtail_dsfr_tags import FILTERS, build_toggle_url_query_string

from numerique_gouv.models import NumeriqueBlogEntryPage

register = template.Library()


@register.filter
def replace(value, args=",|."):
    # Convertir Decimal en str si nécessaire
    if isinstance(value, Decimal):
        value = str(value)
    old_char, new_char = args.split("|")
    return value.replace(old_char, new_char)


@register.filter
def is_numerique_blog_entry_page(value):
    return isinstance(value, NumeriqueBlogEntryPage)


@register.filter
def is_external_link(url, request=None) -> bool:
    """
    Whether the link points to another host than the current one (protocol-relative URLs included).
    Without a request, any link with a host is considered external.
    """
    netloc = urlparse(str(url or "")).netloc.lower()
    if not netloc:
        return False
    if not request:
        return True
    return netloc != request.get_host().lower()


@register.filter
def first_item_id(items):
    if items and len(items) > 0:
        return str(items[0].id).replace("-", "")
    return None


# Filters specific to numerique_gouv pages, on top of the ones handled by sites_conformes
NUMERIQUE_FILTERS = FILTERS + [
    ("page_tag", "slug"),
    ("organization", "slug"),
    ("target_audience", "slug"),
]


@register.simple_tag(takes_context=True)
def numerique_toggle_url_filter(context, *_, **kwargs):
    """
    Same as sites_conformes' `toggle_url_filter`, with the numerique_gouv-specific filters.
    """
    return build_toggle_url_query_string(context, NUMERIQUE_FILTERS, **kwargs)
