import json

from django.db import connection, migrations

# 0102 turned the former header image of the blog and event entry pages into a Sites Conformes
# "vertical header", whose rendering the entry pages then had to change. These headers now become
# the dedicated legacy_entry_header block (see numerique_gouv/blocks.py), and the Sites Conformes
# headers keep their own rendering.
MODELS = ["NumeriqueBlogEntryPage", "NumeriqueEventPage"]
LEGACY_ENTRY_HEADER = "legacy_entry_header"


def legacy_header_from_wide_hero(hero, title):
    """Return the hero converted to the former header, or None if it is not a vertical header made by 0102."""
    if len(hero) != 1 or hero[0].get("type") != "hero_text_wide_image":
        return None

    value = hero[0].get("value") or {}
    text_content = value.get("text_content") or {}
    layout = value.get("layout") or {}
    image = value.get("image") or {}
    image_value = image.get("image")
    # The Sites Conformes defaults differ (3 for the margins, an example button), so that a vertical header
    # added by an editor is left unchanged
    made_by_0102 = (
        text_content.get("hero_title") == title
        and text_content.get("position") == "bottom"
        and layout.get("top_margin") == 0
        and layout.get("bottom_margin") == 0
        and not value.get("buttons")
        and image.get("image_positioning") == "bottom"
        and image.get("image_width") == "fr-content-media--sm"
    )
    if not made_by_0102 or not image_value or (isinstance(image_value, dict) and not image_value.get("image")):
        return None

    return [{"type": LEGACY_ENTRY_HEADER, "value": {"image": image_value}, "id": hero[0].get("id")}]


def load_hero(value):
    if isinstance(value, str):
        return json.loads(value) if value else []
    return list(value or [])


def migrate_entry_pages_to_legacy_header(apps, schema_editor):
    Revision = apps.get_model("wagtailcore", "Revision")

    for model_name in MODELS:
        model = apps.get_model("numerique_gouv", model_name)
        # Raw SQL: the historical models do not know the legacy_entry_header block and would drop it
        hero_model = model._meta.get_field("hero").model
        table, pk_column = hero_model._meta.db_table, hero_model._meta.pk.column

        pages = model.objects.values_list("pk", "title", "has_unpublished_changes", "latest_revision_id")
        for page_id, title, has_unpublished_changes, latest_revision_id in pages:
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT hero FROM {table} WHERE {pk_column} = %s", [page_id])
                hero = legacy_header_from_wide_hero(load_hero(cursor.fetchone()[0]), title)
                if hero:
                    cursor.execute(
                        f"UPDATE {table} SET hero = %s::jsonb WHERE {pk_column} = %s", [json.dumps(hero), page_id]
                    )

            # Unpublished drafts would otherwise bring back the vertical header when published
            if has_unpublished_changes and latest_revision_id:
                revision = Revision.objects.get(pk=latest_revision_id)
                revision_hero = legacy_header_from_wide_hero(
                    load_hero(revision.content.get("hero")), revision.content.get("title", title)
                )
                if revision_hero:
                    revision.content["hero"] = json.dumps(revision_hero)
                    revision.save(update_fields=["content"])


class Migration(migrations.Migration):
    dependencies = [
        ("numerique_gouv", "0103_swap_blog_entry_page"),
        ("sites_conformes_events", "0040_alter_evententrypage_body_alter_evententrypage_hero_and_more"),
    ]

    operations = [
        migrations.RunPython(migrate_entry_pages_to_legacy_header, migrations.RunPython.noop, elidable=True),
    ]
