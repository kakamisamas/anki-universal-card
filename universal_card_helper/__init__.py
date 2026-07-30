"""One-time migration add-on for the supported legacy note types.

Importing this package outside Anki is intentionally safe so the shared schema can
be used by the APKG builder and unit tests.
"""


def _register_migration_menu():
    try:
        from aqt import mw
    except ImportError:
        return

    if mw is None:
        return

    from .migration import register_menu

    register_menu()


_register_migration_menu()
