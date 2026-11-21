"""Application Session with write ownership tracking for legacy bulk APIs."""

from collections.abc import Iterable
from contextlib import contextmanager

from flask_sqlalchemy.session import Session


WRITE_TRACKING_KEY = "vittal_transaction_has_writes"


class TrackedSession(Session):
    """Keep native bulk behavior while recording work outside flush/ORM events.

    Configure this class through Flask-SQLAlchemy's supported session_options.
    Only the three public bulk methods are extended; no library internals are
    replaced. The existing root transaction end listener clears the marker.
    """

    def _tracked_bulk_items(self, items: Iterable):
        # Observe lazily: do not copy objects/mappings, consume generators early,
        # or lose return_defaults updates to the caller's original mappings.
        # Mark before delegation consumes each item, including partial batches.
        # Nonempty no-op batches are conservatively treated as write attempts.
        for item in items:
            self.info[WRITE_TRACKING_KEY] = True
            yield item

    @contextmanager
    def _bulk_tracking(self):
        try:
            yield
        finally:
            # Invalid input may fail before SQLAlchemy even starts a transaction.
            # Failed/active roots retain their marker until explicit recovery;
            # internal subtransaction endings must not clear pending bulk work.
            if not self.in_transaction():
                self.info.pop(WRITE_TRACKING_KEY, None)

    def bulk_save_objects(
        self, objects, return_defaults=False, update_changed_only=True, preserve_order=True,
    ):
        with self._bulk_tracking():
            return super().bulk_save_objects(
                self._tracked_bulk_items(objects), return_defaults=return_defaults,
                update_changed_only=update_changed_only, preserve_order=preserve_order,
            )

    def bulk_insert_mappings(self, mapper, mappings, return_defaults=False, render_nulls=False):
        with self._bulk_tracking():
            return super().bulk_insert_mappings(
                mapper, self._tracked_bulk_items(mappings),
                return_defaults=return_defaults, render_nulls=render_nulls,
            )

    def bulk_update_mappings(self, mapper, mappings):
        with self._bulk_tracking():
            return super().bulk_update_mappings(mapper, self._tracked_bulk_items(mappings))
