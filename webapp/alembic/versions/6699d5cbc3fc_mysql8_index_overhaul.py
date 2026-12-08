"""mysql8_index_overhaul

Reworks the indexes of the autokmdb_* tables now that production runs MySQL 8.

autokmdb_news had 15 secondary indexes. Five of them (idx_articles_by_day_*) existed only on
production, so the cleanup in 4907e74c1344 never saw them, and several were duplicates or prefixes
of others: processing_step, rewritten by every processing step, was in 8 of them. They are replaced
by one covering index per query family of auto_kmdb/db.py:

  idx_news_status_listing        positive/negative/processing listings of get_articles, step queues
  idx_news_mixed_listing         the 'mixed' listing; its filter has to be written as
                                 (skip_reason = 0 OR skip_reason IS NULL) to range over article_date
  idx_news_date_covering         get_articles_by_day, get_article_counts and the 'all' listing
  idx_news_newspaper_covering    the same with a newspaper filter, and the article count per newspaper
  idx_news_skip_reason_cre_time  get_retries_from, which looked up every step-5 row at each start

The listing indexes end with source and group_id: the page and count queries of get_articles group
by COALESCE(group_id, -id) and sort by source and article_date, and with these they read only the
index instead of looking up every matching row.

idx_news_sorting (source, article_date) is not used by any query. It is made invisible (MySQL 8)
instead of dropped, as nothing replaces it: if something outside this app needs it,
    ALTER TABLE autokmdb_news ALTER INDEX idx_news_sorting VISIBLE
brings it back at once. Drop it in a later revision once nothing has missed it.

The entity tables (persons, institutions, places, others, files) keep only (autokmdb_news_id):
idx_*_id and idx_*_annotation_update duplicate the PRIMARY KEY, idx_*_article_join is the same as
(autokmdb_news_id) because InnoDB appends the primary key to every secondary index, and
idx_*_covering holds name(255)-style prefixes, so MySQL can never use it as a covering index. It was
larger than the table data and was rewritten by every entity insert and annotation.
autokmdb_news_groups loses two duplicates of its PRIMARY and UNIQUE keys.

Measured on MySQL 8.0.46 with 500k synthetic articles (production has ~2.25M), every query
returning the same rows as before:
  - positive/negative/mixed listings over all dates: page 3-6x, count 7-12x faster
  - 'all' listing over half a year: 1.3 s -> 0.3 s (page), 1.0 s -> 0.1 s (count)
  - get_article_counts with a newspaper filter: 400 ms -> 20 ms
  - get_retries_from: 12 s -> 5 ms
  - autokmdb_persons: indexes 265 MB -> 19 MB, inserts ~35% faster

MySQL 8 builds the indexes online (ALGORITHM=INPLACE, LOCK=NONE): reads and writes go on during the
ALTER, which needs an exclusive metadata lock only for a moment at its start and end, so it can run
while the app is up. While it waits for that lock, new queries of the table wait behind it, so the
wait is limited to 30 seconds (the default is a year): if a long transaction holds the table, the
revision fails with "Lock wait timeout exceeded" and can simply be run again. Each table is changed
by a single ALTER TABLE, so autokmdb_news is read once to build all its new indexes (about 12 s for
500k rows on the test copy). On MySQL 5.5 the same statements run without the online clause, and
idx_news_sorting stays visible.

Every step checks the existing indexes first, so the revision also runs on a fresh database and on
one that drifted before alembic.

Revision ID: 6699d5cbc3fc
Revises: a3c1f7d92b10
Create Date: 2026-12-08

"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text


revision: str = "6699d5cbc3fc"
down_revision: Union[str, Sequence[str], None] = "a3c1f7d92b10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (index, columns as in CREATE INDEX)
NEWS_NEW = [
    ("idx_news_status_listing",
     "processing_step, annotation_label, article_date, newspaper_id, source, group_id"),
    ("idx_news_mixed_listing",
     "classification_label, processing_step, annotation_label, skip_reason, article_date, "
     "newspaper_id, source, group_id"),
    ("idx_news_date_covering",
     "article_date, newspaper_id, processing_step, annotation_label, classification_label, "
     "skip_reason, negative_reason, source, group_id"),
    ("idx_news_newspaper_covering",
     "newspaper_id, article_date, processing_step, annotation_label, classification_label, "
     "skip_reason, negative_reason, source, group_id"),
    ("idx_news_skip_reason_cre_time", "skip_reason, cre_time"),
]

# The indexes dropped, with their definitions on production, for the downgrade.
OLD = {
    "autokmdb_news": [
        ("idx_articles_by_day_general",
         "article_date, newspaper_id, processing_step, annotation_label, classification_label, skip_reason"),
        ("idx_articles_by_day_positive", "processing_step, annotation_label, article_date, newspaper_id"),
        ("idx_articles_by_day_negative", "processing_step, annotation_label, article_date, newspaper_id"),
        ("idx_articles_by_day_todo",
         "classification_label, processing_step, annotation_label, skip_reason, article_date, newspaper_id"),
        ("idx_articles_by_day_dates", "article_date, newspaper_id"),
        ("idx_autokmdb_news_processing_annotation", "processing_step, annotation_label, negative_reason"),
        ("idx_autokmdb_news_newspaper_date", "newspaper_id, article_date"),
        ("idx_news_status_date", "classification_label, processing_step, annotation_label, article_date"),
        ("idx_news_heatmap",
         "article_date, processing_step, annotation_label, classification_label, negative_reason, skip_reason"),
        ("idx_news_positive_negative", "classification_label, processing_step, annotation_label, newspaper_id"),
    ],
    "autokmdb_persons": [
        ("idx_autokmdb_persons_id", "id"),
        ("idx_persons_covering",
         "autokmdb_news_id, id, name(255), person_id, person_name(255), classification_score, "
         "classification_label, annotation_label, found_name(255), found_position"),
        ("idx_autokmdb_persons_annotation_update", "id, annotation_label"),
    ],
    "autokmdb_institutions": [
        ("idx_autokmdb_institutions_id", "id"),
        ("idx_institutions_covering",
         "autokmdb_news_id, id, name(255), institution_id, institution_name(255), classification_score, "
         "classification_label, annotation_label, found_name(255), found_position"),
        ("idx_autokmdb_institutions_annotation_update", "id, annotation_label"),
    ],
    "autokmdb_places": [
        ("idx_autokmdb_places_id", "id"),
        ("idx_places_covering",
         "autokmdb_news_id, id, name(255), place_id, place_name(255), classification_score, "
         "classification_label, annotation_label, found_name(255), found_position"),
        ("idx_autokmdb_places_annotation_update", "id, annotation_label"),
    ],
    "autokmdb_others": [
        ("idx_others_article_join", "autokmdb_news_id, id"),
        ("idx_others_covering",
         "autokmdb_news_id, id, name(255), other_id, classification_score, classification_label, annotation_label"),
    ],
    "autokmdb_files": [
        ("idx_files_article_join", "autokmdb_news_id, id"),
        ("idx_files_covering",
         "autokmdb_news_id, id, name(255), files_id, classification_score, classification_label, annotation_label"),
    ],
    "autokmdb_news_groups": [
        ("idx_news_groups_news", "autokmdb_news_id"),
        ("idx_news_groups_group", "group_id"),
    ],
}

UNUSED = ("autokmdb_news", "idx_news_sorting")

# Seconds an ALTER waits for its metadata lock, while blocking the new queries of the table.
LOCK_WAIT_TIMEOUT = 30


def _existing_indexes(table: str) -> set[str]:
    # information_schema instead of the SQLAlchemy inspector, which may not list invisible indexes.
    rows = op.get_bind().execute(
        text("""SELECT DISTINCT index_name FROM information_schema.statistics
                WHERE table_schema = DATABASE() AND table_name = :table"""),
        {"table": table},
    )
    return {row[0] for row in rows}


def _supports_invisible_indexes() -> bool:
    dialect = op.get_bind().dialect
    return not dialect.is_mariadb and dialect.server_version_info >= (8, 0)


def _alter(table: str, clauses: list[str]) -> None:
    if not clauses:
        return
    online = ""
    if op.get_bind().dialect.server_version_info >= (5, 6):
        # Fail instead of falling back to locking the table.
        online = ", ALGORITHM=INPLACE, LOCK=NONE"
    op.execute(f"ALTER TABLE {table} {', '.join(clauses)}{online}")


def upgrade() -> None:
    op.execute(f"SET SESSION lock_wait_timeout = {LOCK_WAIT_TIMEOUT}")
    for table, old_indexes in OLD.items():
        existing = _existing_indexes(table)
        clauses = []
        if table == "autokmdb_news":
            # Added in the same statement as the drops, so the table is never without them.
            clauses += [f"ADD INDEX {name} ({columns})" for name, columns in NEWS_NEW
                        if name not in existing]
            if UNUSED[1] in existing and _supports_invisible_indexes():
                clauses.append(f"ALTER INDEX {UNUSED[1]} INVISIBLE")
        clauses += [f"DROP INDEX {name}" for name, _ in old_indexes if name in existing]
        _alter(table, clauses)


def downgrade() -> None:
    op.execute(f"SET SESSION lock_wait_timeout = {LOCK_WAIT_TIMEOUT}")
    for table, old_indexes in OLD.items():
        existing = _existing_indexes(table)
        clauses = [f"ADD INDEX {name} ({columns})" for name, columns in old_indexes
                   if name not in existing]
        if table == "autokmdb_news":
            clauses += [f"DROP INDEX {name}" for name, _ in NEWS_NEW if name in existing]
            if UNUSED[1] in existing and _supports_invisible_indexes():
                clauses.append(f"ALTER INDEX {UNUSED[1]} VISIBLE")
        _alter(table, clauses)
