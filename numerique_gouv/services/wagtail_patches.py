"""
Workarounds for Wagtail bugs, applied when the app is ready (see numerique_gouv/apps.py).
"""

from wagtail.admin.compare import StructBlockComparison
from wagtail.images.blocks import ImageBlockComparison


def patch_image_block_comparison():
    """
    Wagtail 7.4: ImageBlockComparison.htmlvalue() crashes ("'NoneType' object is not subscriptable") on an
    optional ImageBlock left empty, e.g. a card without image. It is called with the raw value of the parent
    block when the parent is unchanged, added or removed, so the revisions comparison view fails.
    An empty image is displayed as an empty struct instead.
    TODO: remove once Wagtail handles None there (check at each Wagtail upgrade).
    """
    original_htmlvalue = ImageBlockComparison.htmlvalue
    if getattr(original_htmlvalue, "_numerique_patched", False):
        return

    def htmlvalue(self, val):
        if val is None:
            return StructBlockComparison.htmlvalue(self, self.block._image_to_struct_value(None))
        return original_htmlvalue(self, val)

    htmlvalue._numerique_patched = True
    ImageBlockComparison.htmlvalue = htmlvalue
